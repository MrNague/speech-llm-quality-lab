"""Read-only API for the interface. Start it with: python -m backend"""
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend import results

Branch = Literal["exact_text", "asr_transcript", "asr"]
Method = Literal["bm25", "dense", "hybrid"]

app = FastAPI(title="Speech & LLM Quality Lab API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET"],
)
# Refuse requests that reach this computer under another name.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


def find(records, field, value):
    for record in records:
        if record[field] == value:
            return record
    raise HTTPException(404, f"Unknown {field}")


def run_records(run_id, name, **filters):
    """Return the records of a run. An empty list means: no result yet."""
    records = results.run_records(run_id, name)
    if records is None:
        raise HTTPException(404, "Unknown run_id")
    for field, value in filters.items():
        if value is not None:
            records = [record for record in records if record.get(field) == value]
    return records


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/runs")
def list_runs():
    return results.runs()


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    return find(results.runs(), "run_id", run_id)


@app.get("/api/runs/{run_id}/predictions")
def list_predictions(
    run_id: str,
    branch: Branch | None = None,
    retrieval_method: Method | None = None,
    case_id: str | None = None,
):
    return run_records(
        run_id, "predictions", branch=branch, retrieval_method=retrieval_method, case_id=case_id
    )


@app.get("/api/runs/{run_id}/metrics")
def list_metrics(
    run_id: str, branch: Branch | None = None, retrieval_method: Method | None = None
):
    return run_records(run_id, "metrics", branch=branch, retrieval_method=retrieval_method)


@app.get("/api/cases")
def list_cases():
    return results.cases()


@app.get("/api/cases/{case_id}")
def get_case(case_id: str):
    return find(results.cases(), "case_id", case_id)


@app.get("/api/passages")
def list_passages():
    return results.passages()


@app.get("/api/passages/{passage_id}")
def get_passage(passage_id: str):
    return find(results.passages(), "passage_id", passage_id)


@app.get("/api/recordings")
def list_recordings():
    return [record for _, record in results.recordings()]


@app.get("/api/recordings/{case_id}/audio")
def get_audio(case_id: str):
    path = results.audio_file(case_id)
    if path is None:
        raise HTTPException(404, "Unknown or missing recording")
    return FileResponse(path, media_type="audio/wav")
