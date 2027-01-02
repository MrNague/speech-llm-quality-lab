from concurrent.futures import ThreadPoolExecutor
from importlib.resources import files
import json

from jsonschema import Draft202012Validator
import pytest

from test_results_api import RUN_ID, add_run, client, get, storage, write  # noqa: F401

URL = f"/api/runs/{RUN_ID}/ratings"
VOICE = {"run_id": "asr", "case_id": "Q-001-voix1"}
RATING = {"case_id": "Q-001", "branch": "exact_text", "retrieval_method": "hybrid", "reviewer_id": "voix1",
          "criteria": {"correctness": 2, "groundedness": 2, "appropriate_behavior": 1,
                       "instruction_following": 0},
          "rationale": "Réponse juste.", "evidence_ids": ["F1344-004"]}


@pytest.fixture(autouse=True)
def run(storage):  # noqa: F811
    folder = add_run(storage)
    base = {"run_id": RUN_ID, "case_id": "Q-001", "status": "success"}
    write(folder / "predictions.jsonl",
          {**base, "branch": "exact_text", "retrieval_method": "hybrid", "asr_source": None},
          {**base, "branch": "asr_transcript", "retrieval_method": "hybrid", "asr_source": VOICE},
          {**base, "branch": "exact_text", "retrieval_method": "bm25", "status": "invalid_output"})
    return folder


def post(status=201, url=URL, headers=None, **changes):
    response = client.post(url, json={**RATING, **changes}, headers=headers)
    assert response.status_code == status, response.text
    return response.json()


def test_a_rating_is_saved_and_follows_the_schema(run):
    saved = post()
    assert get(URL) == [saved] and saved["rationale"] == "Réponse juste." and saved["fictional"] is False
    text = files("quality_lab.data").joinpath("schemas/ratings.schema.json").read_text(encoding="utf-8")
    line = json.loads((run / "ratings.jsonl").read_text(encoding="utf-8"))
    Draft202012Validator(json.loads(text)).validate(line)
    assert "fictional" not in line


def test_a_correction_keeps_the_earlier_rating():
    first = post()
    assert first["rating_id"] in post(409)["detail"]  # a second first rating
    second = post(supersedes=first["rating_id"], rationale="Relu.")
    post(409, supersedes=first["rating_id"])  # it was already replaced
    assert get(URL) == [second]
    assert get(f"{URL}?history=true") == [first, second]


def test_answers_and_reviewers_do_not_mix():
    mine = post()
    other = post(reviewer_id="voix2")
    spoken = post(branch="asr_transcript", asr_source=VOICE)
    assert get(f"{URL}?reviewer_id=voix2") == [other]
    assert get(f"{URL}?branch=asr_transcript") == [spoken]
    post(409, reviewer_id="voix2", supersedes=mine["rating_id"])


@pytest.mark.parametrize("status, changes", [
    (404, {"case_id": "Q-999"}), (404, {"retrieval_method": "dense"}),
    (404, {"branch": "asr_transcript"}),  # which voice?
    (422, {"retrieval_method": "bm25"}),  # this answer failed
    (422, {"evidence_ids": ["F0-0"]}), (422, {"rationale": "  "}), (422, {"branch": "asr"}),
    (422, {"reviewer_id": "Jean Dupont"}), (422, {"rated_at": "2020"}), (409, {"supersedes": "x"}),
    *[(422, {"criteria": {**RATING["criteria"], "correctness": bad}}) for bad in (3, -1, 1.5, "2", True, None)],
    (422, {"criteria": {"correctness": 2}}), (422, {"criteria": {**RATING["criteria"], "style": 1}})])
def test_invalid_ratings_are_refused(run, status, changes):
    post(status, **changes)
    assert not (run / "ratings.jsonl").exists()


def test_unknown_runs_and_samples_are_refused():
    post(404, url="/api/runs/unknown/ratings")
    post(403, url="/api/runs/sample-rag-run/ratings")
    get("/api/runs/unknown/ratings", 404)
    assert get("/api/runs/sample-rag-run/ratings")[0]["fictional"] is True


def test_another_web_page_cannot_write(run):
    post(403, headers={"origin": "https://example.com"})
    assert not (run / "ratings.jsonl").exists()
    post(headers={"origin": "http://localhost:5173"})
    post(headers={"origin": "http://127.0.0.1:8000"}, reviewer_id="voix2")


def test_ratings_sent_together_are_all_kept():
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda i: client.post(
            URL, json={**RATING, "reviewer_id": f"voix{i % 4}"}).status_code, range(8)))
    assert sorted(codes) == [201] * 4 + [409] * 4 and len(get(URL)) == 4


def test_rare_characters_do_not_break_the_file():
    saved = post(rationale="a\u2028b\u0085c")
    assert get(URL) == [saved] and saved["rationale"] == "a\u2028b\u0085c"


@pytest.mark.parametrize("old, bad", [('"correctness": 2', '"correctness": NaN'), ("juste.", "\\ud83d")])
def test_values_that_json_cannot_send_back_are_refused(run, old, bad):
    body = json.dumps(RATING, ensure_ascii=False)
    assert old in body
    response = client.post(URL, content=body.replace(old, bad).encode(), headers={"content-type": "application/json"})
    assert response.status_code == 422, response.text
    assert not (run / "ratings.jsonl").exists()
