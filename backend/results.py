"""Read the results from disk. Nothing is ever written here.

Every record gets a `fictional` field: true for the samples of data/samples.
"""
import csv
import json
import logging
from pathlib import Path

from quality_lab.data.validation import safe_path, validate_manifest
from quality_lab.storage import paths

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data/samples"
QUESTIONS = ROOT / "data/questions.jsonl"
PASSAGES = ROOT / "knowledge/passages.jsonl"
FIXTURE_AUDIO = ROOT / "tests/fixtures/generated"
LOCAL_AUDIO = ROOT / "data/local"  # private recordings, never in Git
LESMIS = ROOT / "data/labels/lesmis_validation.csv"


log = logging.getLogger("uvicorn.error")


def read(path, fictional):
    """Return the records of a .jsonl file, or nothing if it does not exist yet."""
    if not path.is_file():
        return []
    # Not splitlines(): it also cuts at rare characters that are allowed inside a text.
    lines = path.read_text(encoding="utf-8-sig").split("\n")
    return [{**json.loads(line), "fictional": fictional} for line in lines if line.strip()]


def run_folders():
    """Return the folder of each real run that has a run.json file."""
    folders = {}
    for folder in sorted(paths.get_runs_dir().iterdir()):
        try:
            target = paths.get_run_dir(folder.name)
        except ValueError:
            continue  # not a run: its name is not a UUID, or it is a link
        if (target / "run.json").is_file():
            folders[folder.name] = target
    return folders


def runs():
    """Samples first, then real runs, newest first."""
    real = []
    for run_id, folder in run_folders().items():
        try:
            run = json.loads((folder / "run.json").read_text(encoding="utf-8-sig"))
            real.append({**run, "run_id": run_id, "started_at": str(run["started_at"]), "fictional": False})
        except (OSError, ValueError, KeyError, TypeError):
            log.warning("Run ignored, run.json is not valid: %s", run_id)
    real.sort(key=lambda run: run["started_at"], reverse=True)
    return [{**run, "kind": kind(run["run_id"])} for run in read(SAMPLES / "runs.jsonl", True) + real]


def kind(run_id):
    """What a run contains: transcripts, answers, experiment (typed and spoken), damaged, or None: nothing yet."""
    try:
        branches = {record["branch"] for record in run_records(run_id, "predictions")}
    except (OSError, ValueError, KeyError, TypeError):
        log.warning("Predictions ignored, file is not valid: %s", run_id)
        return "damaged"
    if not branches:  # a transcription that failed before its first result keeps its list of recordings
        folder = run_folders().get(run_id)
        return "transcripts" if folder and (folder / "inputs.jsonl").is_file() else None
    if "asr" in branches:
        return "transcripts"
    return "experiment" if "asr_transcript" in branches else "answers"


def report(run_id):
    """The comparison that the experiment writes when it is complete, or None."""
    folder = run_folders().get(run_id)
    path = folder / "report.json" if folder else None
    return json.loads(path.read_text(encoding="utf-8-sig")) if path and path.is_file() else None


def run_records(run_id, name):
    """Return the `predictions` or `metrics` of one run, or None if the run is unknown."""
    if any(run["run_id"] == run_id for run in read(SAMPLES / "runs.jsonl", True)):
        records = read(SAMPLES / f"{name}.jsonl", True)
        return [record for record in records if record["run_id"] == run_id]
    folder = run_folders().get(run_id)
    return None if folder is None else read(folder / f"{name}.jsonl", False)


def cases():
    return read(SAMPLES / "llm_cases.jsonl", True) + read(QUESTIONS, False)


def passages():
    return read(SAMPLES / "knowledge.jsonl", True) + read(PASSAGES, False)


def recordings():
    """Return (folder, record) for each known recording."""
    found = [(FIXTURE_AUDIO, r) for r in read(FIXTURE_AUDIO / "audio_manifest.jsonl", True)]
    private = []
    for manifest in sorted(LOCAL_AUDIO.glob("*/audio_manifest.jsonl")):
        try:
            private += [(manifest.parent, {**r, "case_id": r["case_id"]}) for r in read(manifest, False)]
        except (OSError, ValueError, KeyError, TypeError):
            log.warning("Recordings ignored, manifest is not valid: %s", manifest)
    converted = {record["case_id"] for _, record in private}
    found += [(ROOT / "data", record) for record in lesmis() if record["case_id"] not in converted]
    return found + private


def lesmis():
    """The 20 original recordings of Les Misérables, used until scripts/prepare_lesmis.py has converted them."""
    try:
        with LESMIS.open(encoding="utf-8-sig", newline="") as file:
            return [{"case_id": Path(row["audio_path"]).stem, "audio_path": row["audio_path"],
                     "reference_text": row["validated_text"], "duration_s": float(row["duration_sec"].replace(",", ".")),
                     "review_status": row["review_status"] or "pending",
                     "source": "Les Misérables, original file, not converted yet",
                     "fictional": False} for row in csv.DictReader(file, delimiter=";")]
    except (OSError, ValueError, KeyError, TypeError, AttributeError, csv.Error):
        log.warning("Recordings ignored, labels are not valid: %s", LESMIS)
        return []


def validation():
    """The result of `quality_lab validate` for each folder of private recordings."""
    return [{"dataset": path.parent.name, **validate_manifest(path.parent)}
            for path in sorted(LOCAL_AUDIO.glob("*/audio_manifest.jsonl"))]


def audio_file(case_id):
    """Return the path of one recording, or None if it is unknown or missing."""
    for folder, record in recordings():
        if record["case_id"] == case_id:
            try:
                path = safe_path(folder, record.get("audio_path"))
            except ValueError:
                return None  # the manifest points outside its folder
            return path if path.is_file() else None
    return None
