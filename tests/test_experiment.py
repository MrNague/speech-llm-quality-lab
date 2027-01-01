import json
import uuid

import pytest

from quality_lab.generation import experiment
from quality_lab.generation.llm import LLMError, Reply
from test_answers import GOOD, PASSAGES, FakeLLM, FakeSearch, check, write_lines

ASR = str(uuid.uuid4())
SEARCHES = {m: FakeSearch() for m in ("bm25", "dense", "hybrid")}


@pytest.fixture
def lab(tmp_path, monkeypatch):
    monkeypatch.setattr(experiment, "get_runtime_root", lambda: tmp_path)
    monkeypatch.setattr(experiment, "get_runs_dir", lambda: tmp_path / "runs")
    monkeypatch.setattr(experiment, "commit_id", lambda: "abc")
    config = {"schema_version": "1.0", "external_enabled": True, "budget_eur": 5,
              "model": "claude-opus-5-6", "effort": "low", "max_tokens": 1000,
              "timeout_s": 10, "passages_per_question": 2}
    (tmp_path / "config.json").write_text(json.dumps(config))
    write_lines(tmp_path / "passages.jsonl", PASSAGES)
    write_lines(tmp_path / "questions.jsonl", [
        {"case_id": f"Q{i}", "split": "test" if i == 3 else "dev", "query_reference": "Quel prix ?",
         "gold_passage_ids": ["P1"], "expected_action": "answer"} for i in (1, 2, 3)])

    def record(*takes, split="dev"):
        folder = tmp_path / "runs" / ASR
        folder.mkdir(parents=True, exist_ok=True)
        write_lines(folder / "inputs.jsonl", [{"case_id": f"{q}-{v}", "group_id": q, "speaker_id": v,
                                               "split": split} for q, v, _ in takes])
        write_lines(folder / "predictions.jsonl", [
            {"case_id": f"{q}-{v}", "status": "success" if text is not None else "skipped", "raw_output": text}
            for q, v, text in takes])

    def run(llm=None, **options):
        code = experiment.run_experiment(tmp_path / "config.json", tmp_path / "questions.jsonl",
                                         tmp_path / "passages.jsonl", llm=llm or FakeLLM(),
                                         searches=SEARCHES, **options)
        folders = [f for f in (tmp_path / "runs").iterdir() if f.name != ASR]
        if not folders:
            return code, None, []
        path = folders[0] / "predictions.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
        return code, json.loads((folders[0] / "run.json").read_text()), [json.loads(x) for x in lines]
    run.record, run.root = record, tmp_path
    return run


TWO_VOICES = [(q, v, "Quel prix") for q in ("Q1", "Q2") for v in ("voix1", "voix2")]


def test_every_condition_is_answered_once(lab):
    lab.record(*TWO_VOICES)
    code, run, predictions = lab(asr_run=ASR)
    assert code == 0 and run["status"] == "completed" and run["planned"] == 18
    assert len({experiment.key_of(p) for p in predictions}) == len(predictions) == 18
    check("run", run)
    for p in predictions:
        check("predictions", p)
    assert {p["case_id"] for p in predictions} == {"Q1", "Q2"}  # Q3 is a test question


def test_a_stopped_run_continues_without_asking_twice(lab, capsys):
    lab.record(*TWO_VOICES)
    limit = LLMError("quota_exhausted", fatal=True)
    code, run, predictions = lab(FakeLLM(*[GOOD] * 5, limit), asr_run=ASR)
    assert code == 2 and run["status"] == "partial" and len(predictions) == 5
    assert run["run_id"] in json.loads(capsys.readouterr().out)["next"]
    second = FakeLLM()
    code, after, rest = lab(second, resume=run["run_id"])
    assert code == 0 and second.calls == 13 and rest[:5] == predictions and len(rest) == 18
    assert after["started_at"] == run["started_at"] and after["status"] == "completed"
    third = FakeLLM()
    assert lab(third, resume=run["run_id"])[0] == 0 and third.calls == 0


def test_only_calls_without_a_reply_are_repeated(lab):
    lab.record(("Q1", "voix1", "Quel prix"), ("Q2", "voix1", "Quel prix"))
    code, run, predictions = lab(FakeLLM(Reply("{", 1, 1), LLMError("connection_error")), asr_run=ASR)
    assert code == 2 and run["status"] == "partial"
    again = FakeLLM()
    code, _, predictions = lab(again, resume=run["run_id"])
    assert code == 0 and again.calls == 1
    assert [p["status"] for p in predictions].count("invalid_output") == 1


@pytest.mark.parametrize("name", ["config.json", "questions.jsonl", "plan"])
def test_changed_settings_stop_the_resume(lab, name):
    lab.record(*TWO_VOICES)
    _, run, _ = lab(FakeLLM(LLMError("quota_exhausted", fatal=True)), asr_run=ASR)
    path = lab.root / "runs" / run["run_id"] / "plan.jsonl" if name == "plan" else lab.root / name
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace('"low"', '"high"').replace("Quel prix", "Quel tarif"), encoding="utf-8")
    llm = FakeLLM()
    assert lab(llm, resume=run["run_id"])[0] == 2 and llm.calls == 0


def test_the_test_questions_need_every_recording(lab):
    lab.record(("Q3", "voix1", "Quel prix"), split="test")
    assert lab(asr_run=ASR, split="test")[:2] == (2, None)
    lab.record(("Q3", "voix1", "Quel prix"), ("Q3", "voix2", "Quel prix"), split="test")
    assert lab(asr_run=ASR, split="dev")[:2] == (2, None)
    assert lab(asr_run=ASR, split="test")[0] == 0
    second = FakeLLM()
    assert lab(second, asr_run=ASR, split="test")[0] == 2 and second.calls == 0


def test_a_crashed_transcription_is_refused(lab):
    lab.record(("Q1", "voix1", "Quel prix"), ("Q2", "voix1", None))
    assert lab(asr_run=ASR)[:2] == (2, None)


def test_changed_code_stops_the_resume(lab, monkeypatch):
    lab.record(*TWO_VOICES)
    _, run, _ = lab(FakeLLM(LLMError("quota_exhausted", fatal=True)), asr_run=ASR)
    monkeypatch.setattr(experiment, "source_hash", lambda: "other")
    assert lab(resume=run["run_id"])[0] == 2


def test_a_run_killed_after_the_last_answer_is_closed(lab):
    lab.record(*TWO_VOICES)
    _, run, _ = lab(asr_run=ASR)
    path = lab.root / "runs" / run["run_id"] / "run.json"
    path.write_text(json.dumps({**run, "status": "running", "finished_at": None}))
    code, after, _ = lab(resume=run["run_id"])
    assert code == 0 and after["status"] == "completed" and after["finished_at"]


def test_a_question_without_all_voices_is_left_out(lab):
    lab.record(*TWO_VOICES[:3])
    _, run, predictions = lab(asr_run=ASR)
    assert {p["case_id"] for p in predictions} == {"Q1"} and run["config"]["questions_left_out"] == 1


def test_the_loss_counts_questions_and_not_voices(lab):
    lab.record(("Q1", "voix1", "Quel prix"), ("Q1", "voix2", " "),
               ("Q2", "voix1", "Quel prix"), ("Q2", "voix2", "Quel prix"))
    _, run, predictions = lab(asr_run=ASR)
    assert sum(p["error_code"] == "asr_failed" for p in predictions) == 3
    for p in predictions:
        check("predictions", p)
    report = json.loads((lab.root / "runs" / run["run_id"] / "report.json").read_text(encoding="utf-8"))
    assert report["questions"] == 2
    assert report["methods"]["bm25"]["expected_action"] == {
        "questions": 2, "typed_percent": 100, "spoken_percent": 75, "loss_points": 25}
