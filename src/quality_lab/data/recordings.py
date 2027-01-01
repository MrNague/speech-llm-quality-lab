"""Record the 30 questions with two voices, then check each take.

Everything stays in data/local/questions, which Git ignores:
audio/<question>-<voice>.wav, speakers.json (consent), reviews.json and audio_manifest.jsonl.
The messages are in French because the speakers read them.
"""
from array import array
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import wave

from ..runner.io import atomic_json

FOLDER = Path("data/local/questions")
RATE = 16000
SHORTEST_S, LONGEST_S = 3, 20
QUIET = 500  # highest level of a take that is almost silent, out of 32767
CONSENT = ("Ta voix est enregistrée pour une étude sur la compréhension des questions parlées. "
           "Les fichiers audio restent sur cet ordinateur et ne sont pas publiés. "
           "Le texte de ce que tu dis, sans ta voix ni ton nom, est envoyé à un service d'IA en ligne. "
           "Tu peux demander leur suppression à tout moment.")


class Quit(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def read_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def load_questions(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def check_name(name):
    if not re.fullmatch(r"[a-z0-9]{2,20}", name):
        raise ValueError("Nom court attendu, par exemple voix1 : lettres minuscules et chiffres")
    return name


def take_path(folder, case_id, speaker):
    return folder / "audio" / f"{case_id}-{speaker}.wav"


def problem(pcm):
    """Say why a take cannot be used, or return None."""
    if pcm is None:
        return "du son a été perdu : ferme les autres programmes"
    samples = array("h", pcm)
    seconds = len(samples) / RATE
    if seconds < SHORTEST_S:
        return f"trop court ({seconds:.1f} s, minimum {SHORTEST_S} s)"
    if seconds >= LONGEST_S:
        return f"trop long (maximum {LONGEST_S} s)"
    if max(max(samples), -min(samples)) < QUIET:
        return "presque silencieux : vérifie le micro"
    if sum(abs(s) >= 32767 for s in samples) > 10:
        return "son saturé : éloigne-toi du micro"
    return None


def wav_bytes(pcm):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        wav.writeframes(pcm)
    return buffer.getvalue()


def read_take(path):
    with wave.open(str(path), "rb") as wav:
        return wav.readframes(wav.getnframes())


def choose(ask, text, choices):
    while True:
        answer = ask(text).strip().lower()
        if answer == "q":
            raise Quit
        if answer in choices:
            return answer


def record(folder, questions, speaker, sound, ask=input, say=print, redo=None):
    """Ask for each missing take. Stopping is always possible: a kept take is already saved."""
    check_name(speaker)
    if redo and redo not in {q["case_id"] for q in questions}:
        raise ValueError(f"Question inconnue : {redo}")
    speakers = read_json(folder / "speakers.json", {})
    if speaker not in speakers:
        say(CONSENT)
        if ask("Es-tu d'accord ? Écris oui : ").strip().lower() != "oui":
            say("Rien n'a été enregistré.")
            return
        speakers[speaker] = {"consented_at": now(), "statement": CONSENT}
        atomic_json(folder / "speakers.json", speakers)
    todo = [q for q in questions if (q["case_id"] == redo if redo else
                                     not take_path(folder, q["case_id"], speaker).exists())]
    try:
        for number, question in enumerate(todo, 1):
            say(f"\n[{number}/{len(todo)}] {question['case_id']}\n\n    {question['query_reference']}\n")
            save_take(take_path(folder, question["case_id"], speaker), one_take(sound, ask, say))
    except Quit:
        pass
    done = sum(take_path(folder, q["case_id"], speaker).exists() for q in questions)
    say(f"\n{speaker} : {done} prises sur {len(questions)}.")


def one_take(sound, ask, say):
    while True:
        choose(ask, "Entrée pour commencer (q pour arrêter) : ", {""})
        pcm = sound.capture(ask)
        reason = problem(pcm)
        if reason:
            say(f"À refaire, {reason}.")
            continue
        sound.play(pcm)
        answer = choose(ask, "Entrée = garder, e = réécouter, r = refaire, q = arrêter : ", {"", "e", "r"})
        while answer == "e":
            sound.play(pcm)
            answer = choose(ask, "Entrée = garder, e = réécouter, r = refaire, q = arrêter : ", {"", "e", "r"})
        if answer == "":
            return pcm


def save_take(path, pcm):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():  # a replaced take is kept in archive/
        archive = path.parents[1] / "archive"
        archive.mkdir(exist_ok=True)
        path.rename(archive / f"{path.stem}-{datetime.now():%Y%m%d-%H%M%S-%f}.wav")
    temporary = path.with_suffix(".part")
    temporary.write_bytes(wav_bytes(pcm))
    temporary.rename(path)


def takes(folder, questions):
    """Yield (question, speaker, path, sha256) for every take of a speaker who agreed."""
    for speaker in sorted(read_json(folder / "speakers.json", {})):
        for question in questions:
            path = take_path(folder, question["case_id"], speaker)
            if path.exists():
                yield question, speaker, path, hashlib.sha256(path.read_bytes()).hexdigest()


def latest_reviews(folder):
    """The last review of each audio content. A new take needs a new review."""
    return {r["audio_sha256"]: r for r in read_json(folder / "reviews.json", [])}


def review(folder, questions, reviewer, sound, ask=input, say=print, redo=None):
    """Listen to the takes of the other voice and write what was really said."""
    if check_name(reviewer) not in read_json(folder / "speakers.json", {}):
        raise ValueError("La relecture se fait par l'une des deux voix : utilise le nom choisi pour record")
    if redo and redo not in {q["case_id"] for q in questions}:
        raise ValueError(f"Question inconnue : {redo}")
    known = latest_reviews(folder)
    todo = [t for t in takes(folder, questions) if t[1] != reviewer and
            (t[0]["case_id"] == redo if redo else t[3] not in known)]
    try:
        for number, (question, speaker, path, digest) in enumerate(todo, 1):
            expected = question["query_reference"]
            say(f"\n[{number}/{len(todo)}] {question['case_id']}, {speaker}\n\n    {expected}\n")
            answer = "e"
            while answer == "e":
                sound.play(read_take(path))
                answer = choose(ask, "Entrée = exactement ce texte, c = corriger le texte, "
                                     "x = inutilisable, e = réécouter, q = arrêter : ",
                                {"", "c", "x", "e"})
            heard = expected
            if answer == "c":
                heard = ""
                while not heard:
                    heard = ask("Mots réellement prononcés (q pour arrêter) : ").strip()
                if heard.lower() == "q":
                    raise Quit
            events = read_json(folder / "reviews.json", [])
            events.append({"case_id": question["case_id"], "speaker_id": speaker,
                           "reviewer_id": reviewer, "reviewed_at": now(), "audio_sha256": digest,
                           "reference_text": heard,
                           "review_status": "unclear" if answer == "x" else "approved"})
            atomic_json(folder / "reviews.json", events)
    except Quit:
        pass
    write_manifest(folder, questions, say)


def write_manifest(folder, questions, say=print):
    from ..runner.pilot import atomic_jsonl
    reviews, rows, redo = latest_reviews(folder), [], []
    for question, speaker, path, digest in takes(folder, questions):
        found = reviews.get(digest)
        if not found:
            continue
        if found["review_status"] != "approved":
            redo.append(f"{question['case_id']} ({speaker})")
            continue
        rows.append({
            "schema_version": "1.0", "case_id": f"{question['case_id']}-{speaker}",
            # Both voices read the same question: they are one group, not two samples.
            "group_id": question["case_id"], "speaker_id": speaker,
            "audio_path": f"audio/{path.name}", "audio_sha256": digest,
            "duration_s": len(read_take(path)) / 2 / RATE, "sample_rate_hz": RATE,
            "reference_text": found["reference_text"], "primary_category": question["behavior_group"],
            "tags": ["question"], "split": question["split"], "review_status": "approved",
            "source": "Question read aloud by a consenting speaker; reviews in reviews.json",
            "publication_allowed": False})
    atomic_jsonl(folder / "audio_manifest.jsonl", rows)
    say(f"\n{len(rows)} prises validées sur {2 * len(questions)} prévues.")
    if redo:
        say("À réenregistrer : " + ", ".join(redo))


class Microphone:
    """Default microphone and speakers. Needs the package sounddevice."""

    def __init__(self):
        import sounddevice
        self.sd = sounddevice

    def capture(self, ask):
        chunks, lost = [], []
        limit = LONGEST_S * RATE * 2

        def keep(data, frames, time, status):
            if status.input_overflow:
                lost.append(True)
            if sum(map(len, chunks)) < limit:
                chunks.append(bytes(data))
        with self.sd.RawInputStream(samplerate=RATE, channels=1, dtype="int16", callback=keep):
            ask("  Parle maintenant, puis appuie sur Entrée. ")
        if lost:
            return None
        return b"".join(chunks)

    def play(self, pcm):
        with self.sd.RawOutputStream(samplerate=RATE, channels=1, dtype="int16") as stream:
            stream.write(pcm)


def run(command, name, questions_path, redo=None):
    questions = load_questions(questions_path)
    try:
        sound = Microphone()
    except ImportError:
        print("Il manque le son. Installe : python -m pip install sounddevice==0.5.3", file=sys.stderr)
        return 2
    except OSError as reason:  # on Windows, often a project folder with a very long path
        print(f"Le son ne se charge pas. Essaie dans un dossier au chemin court.\n{reason}", file=sys.stderr)
        return 2
    try:
        if command == "record":
            record(FOLDER, questions, name, sound, redo=redo)
        else:
            review(FOLDER, questions, name, sound, redo=redo)
    except ValueError as reason:
        print(reason, file=sys.stderr)
        return 2
    except sound.sd.PortAudioError as reason:
        print(f"Le micro ou les haut-parleurs ne répondent pas : {reason}", file=sys.stderr)
        return 2
    return 0
