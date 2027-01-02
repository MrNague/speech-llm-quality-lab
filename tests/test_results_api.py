import json

import pytest
from fastapi.testclient import TestClient

from backend import results
from backend.main import app
from quality_lab.runner.io import replace_file

RUN_ID = "8f14e45f-ceea-467f-a0e6-1b2c3d4e5f60"
client = TestClient(app, base_url="http://127.0.0.1:8000")


@pytest.fixture(autouse=True)
def storage(tmp_path, monkeypatch):
    """Never read the real runs or recordings of the user."""
    monkeypatch.setattr("quality_lab.storage.paths.get_runtime_root", lambda: tmp_path)
    monkeypatch.setattr(results, "LOCAL_AUDIO", tmp_path / "local")
    (tmp_path / "runs").mkdir()
    return tmp_path


def write(path, *records):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")


def add_run(storage, run_id=RUN_ID, started_at="2027-01-01T10:00:00Z"):
    folder = storage / "runs" / run_id
    write(folder / "run.json", {"run_id": run_id, "status": "running", "started_at": started_at})
    return folder


def get(path, status=200):
    response = client.get(path)
    assert response.status_code == status, response.text
    return response.json()


def test_samples_are_marked_as_fictional():
    assert [r["run_id"] for r in get("/api/runs")] == ["sample-rag-run", "sample-asr-run"]
    for path in ("/api/runs", "/api/runs/sample-rag-run/predictions", "/api/runs/sample-rag-run/metrics"):
        assert all(record["fictional"] is True for record in get(path))


def test_real_data_is_not_marked_as_fictional(storage):
    add_run(storage)
    assert get(f"/api/runs/{RUN_ID}")["fictional"] is False
    assert get("/api/cases/Q-001")["fictional"] is False
    assert get("/api/passages/F1344-004")["fictional"] is False
    assert get("/api/cases/sample-Q-014")["fictional"] is True


def test_real_runs_are_listed_newest_first(storage):
    newer = RUN_ID.replace("8f14", "1111")
    add_run(storage)
    add_run(storage, newer, "2027-02-01T10:00:00Z")
    assert [r["run_id"] for r in get("/api/runs")][2:] == [newer, RUN_ID]


def test_filters_by_branch_and_method():
    path = "/api/runs/sample-rag-run/metrics?branch=asr_transcript&retrieval_method=dense"
    found = get(path)
    assert found
    assert {(r["branch"], r["retrieval_method"]) for r in found} == {("asr_transcript", "dense")}
    both = get("/api/runs/sample-rag-run/predictions?retrieval_method=hybrid")
    assert {r["branch"] for r in both} == {"exact_text", "asr_transcript"}
    assert get("/api/runs/sample-rag-run/predictions?case_id=unknown") == []
    get("/api/runs/sample-rag-run/metrics?branch=spoken", 422)
    get("/api/runs/sample-rag-run/metrics?retrieval_method=google", 422)


@pytest.mark.parametrize("path", [
    "/api/runs/unknown",
    "/api/runs/unknown/predictions",
    "/api/runs/unknown/metrics",
    "/api/runs/..%5Cruns",
    "/api/cases/unknown",
    "/api/passages/unknown",
    "/api/recordings/unknown/audio",
])
def test_unknown_ids_give_404(path):
    get(path, 404)


def test_run_without_results_gives_empty_lists(storage):
    folder = add_run(storage)
    assert get(f"/api/runs/{RUN_ID}/predictions") == []
    assert get(f"/api/runs/{RUN_ID}/metrics") == []
    write(folder / "predictions.jsonl", {"run_id": RUN_ID, "case_id": "Q-001", "branch": "asr"})
    assert get(f"/api/runs/{RUN_ID}/predictions?branch=asr")[0]["fictional"] is False


def test_other_folders_are_not_runs(storage):
    write(storage / "runs" / "notes" / "run.json", {"run_id": "notes"})
    (storage / "runs" / RUN_ID).mkdir()
    assert len(get("/api/runs")) == 2
    get("/api/runs/notes", 404)
    get(f"/api/runs/{RUN_ID}", 404)


def test_damaged_files_do_not_hide_the_others(storage):
    add_run(storage)
    broken = RUN_ID.replace("8f14", "2222")
    add_run(storage, broken)
    (storage / "runs" / broken / "run.json").write_text('{"run_id":', encoding="utf-8")
    no_date = RUN_ID.replace("8f14", "3333")
    write(storage / "runs" / no_date / "run.json", {"run_id": no_date})
    assert [r["run_id"] for r in get("/api/runs")][2:] == [RUN_ID]
    write(storage / "local/a/audio_manifest.jsonl", {"audio_path": "x.wav"})
    (storage / "local/b").mkdir()
    (storage / "local/b/audio_manifest.jsonl").write_text('{"case_id": "R-9"}', encoding="utf-8-sig")
    assert get("/api/recordings")[-1]["case_id"] == "R-9"
    get("/api/recordings/R-9/audio", 404)


def test_writing_waits_while_the_file_is_read(tmp_path, monkeypatch):
    attempts = []

    def busy_twice(source, target):
        attempts.append(target)
        if len(attempts) < 3:
            raise PermissionError

    monkeypatch.setattr("quality_lab.runner.io.os.replace", busy_twice)
    replace_file("new", "old")
    assert len(attempts) == 3


def test_audio_is_served():
    response = client.get("/api/recordings/FIX00/audio")
    assert response.headers["content-type"] == "audio/wav"
    assert response.content == (results.FIXTURE_AUDIO / "fixture_00.wav").read_bytes()
    assert get("/api/recordings")[0]["fictional"] is True


def test_audio_outside_its_folder_or_missing_is_refused(storage):
    write(storage / "secret.wav", "private")
    write(
        storage / "local/demo/audio_manifest.jsonl",
        {"case_id": "R-1", "audio_path": "../../secret.wav"},
        {"case_id": "R-2", "audio_path": "missing.wav"},
    )
    assert get("/api/recordings")[-1]["fictional"] is False
    get("/api/recordings/R-1/audio", 404)
    get("/api/recordings/R-2/audio", 404)


def test_results_are_read_only_and_local():
    assert client.post("/api/runs", json={}).status_code == 405
    assert client.get("/api/runs", headers={"host": "example.com"}).status_code == 400


def test_kind_and_report_of_a_run(storage):
    assert [r["kind"] for r in get("/api/runs")] == ["experiment", "transcripts"]
    folder = add_run(storage)
    url = f"/api/runs/{RUN_ID}"
    assert get(url)["kind"] is None and get(f"{url}/report") is None
    write(folder / "predictions.jsonl", {"branch": "exact_text"})
    assert get(url)["kind"] == "answers"
    write(folder / "predictions.jsonl", {"branch": "exact_text"}, {"branch": "asr_transcript"})
    write(folder / "report.json", {"questions": 1})
    assert get(url)["kind"] == "experiment" and get(f"{url}/report") == {"questions": 1}
    (folder / "predictions.jsonl").write_text("{", encoding="utf-8")
    assert get(url)["kind"] is None
    get("/api/runs/unknown/report", 404)
