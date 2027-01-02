"""Human ratings of the answers. The only part of the API that writes.

They are saved in the folder of the run, in ratings.jsonl. A rating is never changed or
deleted: a correction is a new rating that names the one it replaces in `supersedes`.
"""
from datetime import datetime, timezone
from threading import Lock
from typing import Annotated, Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from backend import results
from quality_lab.runner.pilot import atomic_jsonl

RUBRIC_VERSION = "v1"  # the meaning of 0, 1 and 2 is in backend/README.md
Score = Annotated[int, Field(strict=True, ge=0, le=2)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
lock = Lock()  # two requests must not replace the same rating


class Refused(Exception):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status, self.reason = status, reason


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AsrSource(Strict):
    run_id: str
    case_id: str


class Criteria(Strict):
    correctness: Score
    groundedness: Score
    appropriate_behavior: Score
    instruction_following: Score


class NewRating(Strict):
    # Which answer: the same four fields as in the prediction.
    case_id: str
    branch: Literal["exact_text", "asr_transcript"]
    retrieval_method: Literal["bm25", "dense", "hybrid"] | None = None
    asr_source: AsrSource | None = None
    reviewer_id: Annotated[str, StringConstraints(pattern=r"^[a-z0-9]{2,20}$")]  # not a real name
    criteria: Criteria
    rationale: Text
    evidence_ids: list[str] = []
    supersedes: str | None = None


def answer_of(record):
    source = record.get("asr_source") or {}
    return (record["case_id"], record["branch"], record.get("retrieval_method"),
            source.get("run_id"), source.get("case_id"))


def current(ratings):
    """Without the ratings that a later one replaced."""
    replaced = {rating["supersedes"] for rating in ratings}
    return [rating for rating in ratings if rating["rating_id"] not in replaced]


def save(run_id, new):
    folder = results.run_folders().get(run_id)
    if folder is None:
        if results.run_records(run_id, "predictions") is None:
            raise Refused(404, "Unknown run_id")
        raise Refused(403, "Sample data cannot be rated")
    rating = new.model_dump()
    try:
        new.rationale.encode("utf-8")
    except UnicodeEncodeError as error:
        raise Refused(422, "rationale contains half a character") from error
    answer = next((p for p in results.run_records(run_id, "predictions")
                   if answer_of(p) == answer_of(rating)), None)
    if answer is None:
        raise Refused(404, "Unknown answer in this run")
    if answer["status"] != "success":
        raise Refused(422, "This answer failed: there is nothing to rate")
    if not {p["passage_id"] for p in results.passages()}.issuperset(rating["evidence_ids"]):
        raise Refused(422, "Unknown passage in evidence_ids")
    rating = {"schema_version": "1.0", "rating_id": str(uuid.uuid4()), "run_id": run_id, **rating,
              "rubric_version": RUBRIC_VERSION, "rated_at": datetime.now(timezone.utc).isoformat()}
    with lock:
        saved = [{k: v for k, v in r.items() if k != "fictional"}
                 for r in results.run_records(run_id, "ratings")]
        mine = [r["rating_id"] for r in current(saved)
                if r["reviewer_id"] == new.reviewer_id and answer_of(r) == answer_of(rating)]
        if new.supersedes != (mine[0] if mine else None):
            raise Refused(409, f"supersedes must be the current rating of this reviewer: {mine[0] if mine else None}")
        atomic_jsonl(folder / "ratings.jsonl", [*saved, rating])
    return {**rating, "fictional": False}
