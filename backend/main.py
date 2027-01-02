"""API for the interface. It only writes ratings. Start it with: python -m backend"""
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend import ratings, results, transcripts

Branch = Literal["exact_text", "asr_transcript", "asr"]
Method = Literal["bm25", "dense", "hybrid"]

INTERFACE = ["http://localhost:5173", "http://127.0.0.1:5173"]

app = FastAPI(title="Speech & LLM Quality Lab API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=INTERFACE,
    allow_methods=["GET", "POST"],
)
# Refuse requests that reach this computer under another name.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


@app.exception_handler(RequestValidationError)
def invalid_request(request, error):
    """Say what is wrong without repeating the value: some values cannot be sent back."""
    return JSONResponse({"detail": [{k: e[k] for k in ("loc", "msg", "type")} for e in error.errors()]}, 422)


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


@app.get("/api/runs/{run_id}/report")
def get_report(run_id: str):
    """Typed against spoken. Empty (null) until the experiment is complete."""
    find(results.runs(), "run_id", run_id)
    return results.report(run_id)


@app.get("/api/runs/{run_id}/transcripts")
def get_transcripts(run_id: str):
    """Each transcript next to what was said, with WER and CER. Only for a run of kind `transcripts`."""
    if find(results.runs(), "run_id", run_id)["kind"] != "transcripts":
        raise HTTPException(404, "This run has no transcripts")
    try:
        return transcripts.compare(run_id)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(422, "The files of this run are damaged")


@app.get("/api/runs/{run_id}/ratings")
def list_ratings(
    run_id: str,
    reviewer_id: str | None = None,
    case_id: str | None = None,
    branch: Branch | None = None,
    retrieval_method: Method | None = None,
    history: bool = False,
):
    """The current ratings, or with `history` also those that were replaced."""
    found = run_records(run_id, "ratings", reviewer_id=reviewer_id, case_id=case_id,
                        branch=branch, retrieval_method=retrieval_method)
    return found if history else ratings.current(found)


@app.post("/api/runs/{run_id}/ratings", status_code=201)
def add_rating(run_id: str, rating: ratings.NewRating, request: Request):
    # A web page open in the same browser must not be able to write here.
    origin = request.headers.get("origin")
    if origin and origin not in [*INTERFACE, f"http://{request.headers['host']}"]:
        raise HTTPException(403, "Unknown origin")
    try:
        return ratings.save(run_id, rating)
    except ratings.Refused as refused:
        raise HTTPException(refused.status, refused.reason) from refused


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
    runs = transcripts.newest_runs()
    return [{**record, "transcripts_run_id": runs.get(record["case_id"])} for _, record in results.recordings()]


@app.get("/api/validation")
def validate_recordings():
    """The errors that `quality_lab validate` finds in each set of recordings."""
    return results.validation()


@app.get("/api/recordings/{case_id}/audio")
def get_audio(case_id: str):
    path = results.audio_file(case_id)
    if path is None:
        raise HTTPException(404, "Unknown or missing recording")
    return FileResponse(path, media_type="audio/wav")
