import json
import math
from array import array

import pytest

from quality_lab.data import recordings as rec
from quality_lab.data.validation import validate_manifest

QUESTIONS = [
    {"case_id": "Q-001", "query_reference": "Combien ça coûte ?", "behavior_group": "numbers", "split": "dev"},
    {"case_id": "Q-004", "query_reference": "Est-ce possible ?", "behavior_group": "plain", "split": "test"},
]


def tone(seconds=4, level=8000, pitch=220):
    return array("h", (int(level * math.sin(i * pitch / 2546)) for i in range(int(seconds * rec.RATE)))).tobytes()


class Sound:
    def __init__(self, *takes):
        self.takes, self.played = list(takes), 0

    def capture(self, ask):
        return self.takes.pop(0)

    def play(self, pcm):
        self.played += 1


def answers(*values):
    values = list(values)
    return lambda text: values.pop(0)


def record_all(folder, speaker, pitch):
    rec.record(folder, QUESTIONS, speaker, Sound(tone(pitch=pitch), tone(pitch=pitch + 50)),
               answers("oui", "", "", "", ""), lambda text: None)


@pytest.mark.parametrize("pcm, word", [
    (b"", "court"), (tone(2), "court"), (tone(20), "long"), (tone(4, 100), "silencieux"),
    (array("h", [32767] * 64000).tobytes(), "saturé")],
    ids=["empty", "short", "long", "quiet", "loud"])
def test_bad_takes_are_refused(pcm, word):
    assert word in rec.problem(pcm)
    assert rec.problem(tone()) is None


def test_no_consent_no_recording(tmp_path):
    rec.record(tmp_path, QUESTIONS, "voix1", Sound(), answers("non"), lambda text: None)
    assert not list(tmp_path.iterdir())


def test_recording_can_stop_and_resume(tmp_path):
    rec.record(tmp_path, QUESTIONS, "voix1", Sound(tone()), answers("oui", "", "", "q"), lambda text: None)
    assert [p.name for p in (tmp_path / "audio").iterdir()] == ["Q-001-voix1.wav"]
    rec.record(tmp_path, QUESTIONS, "voix1", Sound(tone()), answers("", ""), lambda text: None)
    assert len(list((tmp_path / "audio").iterdir())) == 2


def test_redo_keeps_the_old_take(tmp_path):
    record_all(tmp_path, "voix1", 220)
    old = (tmp_path / "audio/Q-001-voix1.wav").read_bytes()
    rec.record(tmp_path, QUESTIONS, "voix1", Sound(tone(5)), answers("", ""), lambda text: None, redo="Q-001")
    assert [p.read_bytes() for p in (tmp_path / "archive").iterdir()] == [old]
    with pytest.raises(ValueError):
        rec.record(tmp_path, QUESTIONS, "voix1", Sound(), answers(), redo="Q-999")


def test_stopping_during_redo_keeps_the_take(tmp_path):
    record_all(tmp_path, "voix1", 220)
    rec.record(tmp_path, QUESTIONS, "voix1", Sound(tone(5)), answers("", "q"), lambda text: None, redo="Q-001")
    assert (tmp_path / "audio/Q-001-voix1.wav").exists() and not (tmp_path / "archive").exists()


def test_review_builds_a_valid_manifest(tmp_path):
    record_all(tmp_path, "voix1", 220)
    record_all(tmp_path, "voix2", 440)
    sound = Sound()
    rec.review(tmp_path, QUESTIONS, "voix2", sound, answers("", "c", "", "Est-ce que c'est possible ?"),
               lambda text: None)
    rec.review(tmp_path, QUESTIONS, "voix1", Sound(), answers("e", "", "x"), lambda text: None)
    assert sound.played == 2
    rows = [json.loads(s) for s in (tmp_path / "audio_manifest.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(r["case_id"], r["group_id"], r["split"]) for r in rows] == [
        ("Q-001-voix1", "Q-001", "dev"), ("Q-004-voix1", "Q-004", "test"), ("Q-001-voix2", "Q-001", "dev")]
    assert rows[1]["reference_text"] == "Est-ce que c'est possible ?"
    assert all(r["publication_allowed"] is False for r in rows)
    result = validate_manifest(tmp_path)
    assert result["valid"], result["errors"]


def test_a_new_take_needs_a_new_review(tmp_path):
    record_all(tmp_path, "voix1", 220)
    record_all(tmp_path, "voix2", 440)
    rec.review(tmp_path, QUESTIONS, "voix2", Sound(), answers("", ""), lambda text: None)
    rec.record(tmp_path, QUESTIONS, "voix1", Sound(tone(5)), answers("", ""), lambda text: None, redo="Q-001")
    rec.review(tmp_path, QUESTIONS, "voix2", Sound(), answers("q"), lambda text: None)
    rows = (tmp_path / "audio_manifest.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(r)["case_id"] for r in rows] == ["Q-004-voix1"]


@pytest.mark.parametrize("name", ["", "../x", "Voix 1", "a"])
def test_names_are_safe_file_names(name):
    with pytest.raises(ValueError):
        rec.check_name(name)


def test_a_run_uses_one_split(tmp_path, monkeypatch):
    from quality_lab.runner import pilot
    record_all(tmp_path, "voix1", 220)
    record_all(tmp_path, "voix2", 440)
    rec.review(tmp_path, QUESTIONS, "voix2", Sound(), answers("", ""), lambda text: None)
    seen = []

    class Stop(Exception):
        pass

    def first_row(pairs):
        seen.append(pairs[0][0])
        raise Stop
    monkeypatch.setattr(pilot, "corpus_metrics", first_row)
    config = {"data_root": str(tmp_path), "manifest": "audio_manifest.jsonl", "split": "test",
              "external_enabled": False, "budget_eur": 0}
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    with pytest.raises(Stop):
        pilot.run_pilot(path)
    assert seen == ["Est-ce possible ?"]


def test_only_the_other_voice_can_review(tmp_path):
    record_all(tmp_path, "voix1", 220)
    with pytest.raises(ValueError):
        rec.review(tmp_path, QUESTIONS, "voix11", Sound(), answers("", ""), lambda text: None)
    sound = Sound()
    rec.review(tmp_path, QUESTIONS, "voix1", sound, answers(), lambda text: None)
    assert sound.played == 0


def test_a_review_can_stop_and_be_corrected(tmp_path):
    record_all(tmp_path, "voix1", 220)
    record_all(tmp_path, "voix2", 440)
    rec.review(tmp_path, QUESTIONS, "voix2", Sound(), answers("c", "q"), lambda text: None)
    assert not (tmp_path / "reviews.json").exists()
    rec.review(tmp_path, QUESTIONS, "voix2", Sound(), answers("", ""), lambda text: None)
    rec.review(tmp_path, QUESTIONS, "voix2", Sound(), answers("c", "euh combien"), lambda text: None, redo="Q-001")
    rows = [json.loads(s) for s in (tmp_path / "audio_manifest.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [r["reference_text"] for r in rows] == ["euh combien", "Est-ce possible ?"]


def test_lost_sound_is_explained():
    assert "perdu" in rec.problem(None)
