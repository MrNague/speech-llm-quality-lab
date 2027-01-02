# Results API

It reads results and saves ratings, nothing else. It listens on `127.0.0.1` only, so other computers cannot reach it.

From the root of the repository, after the Quick start of the main README:

```powershell
.\.venv\Scripts\python.exe -m pip install "fastapi>=0.115,<0.116" "uvicorn[standard]>=0.32,<0.33"
.\.venv\Scripts\python.exe -m backend
```

Then open <http://127.0.0.1:8000/docs> to try every address.

| Address | Content |
|---|---|
| `/api/runs`, `/api/runs/{run_id}` | Runs: samples first, then real ones, newest first |
| `/api/runs/{run_id}/report` | Typed against spoken, in percent. `null` until the experiment is complete |
| `/api/runs/{run_id}/transcripts` | Each transcript next to what was said: aligned words, WER and CER. Only for `transcripts` runs |
| `/api/runs/{run_id}/predictions` | Transcripts or answers. Filters: `branch`, `retrieval_method`, `case_id` |
| `/api/runs/{run_id}/metrics` | Scores. Filters: `branch`, `retrieval_method` |
| `/api/runs/{run_id}/ratings` | Human ratings. Filters: `reviewer_id`, `case_id`, `branch`, `retrieval_method`, `history`. `POST` saves one |
| `/api/cases`, `/api/cases/{case_id}` | Questions |
| `/api/passages`, `/api/passages/{passage_id}` | Passages of the public guides |
| `/api/recordings`, `/api/recordings/{case_id}/audio` | Recordings and their WAV file |
| `/api/validation` | Errors that `quality_lab validate` finds in the private recordings |

- Records follow the schemas in `src/quality_lab/data/schemas/`, plus one field: `fictional`. When it is `true`, show the "Sample data" label.
- A run has a `kind`: `transcripts`, `answers`, `experiment` (typed and spoken answers), `damaged` when its predictions cannot be read, or `null` when it has no result yet.
- An unknown ID gives a 404 error. An empty list means that the run has no result yet: show "Not available", never 0.
- Real runs are read from the QualityLab folder of the user: `run.json`, `predictions.jsonl` and `metrics.jsonl`. The ASR pilot writes its scores to `metrics.json` in another format, so they do not appear yet (#40).
- Private recordings are read from `data/local/*/audio_manifest.jsonl`. A `case_id` must be used only once across these folders: the first one found is played.
- A damaged `run.json` or manifest is ignored, with a warning in the terminal.

## Ratings

`POST /api/runs/{run_id}/ratings` with, for example:

```json
{
  "case_id": "Q-001",
  "branch": "asr_transcript",
  "retrieval_method": "hybrid",
  "asr_source": {"run_id": "…", "case_id": "Q-001-voix1"},
  "reviewer_id": "voix1",
  "criteria": {"correctness": 2, "groundedness": 2, "appropriate_behavior": 2, "instruction_following": 1},
  "rationale": "Correct, but the answer is long.",
  "evidence_ids": ["F1344-004"],
  "supersedes": null
}
```

The first four fields are copied from the prediction: one question can have nine answers in one
experiment. The server adds the ID, the date and the rubric version.

Rubric `v1`, 0 no, 1 partly, 2 yes:

| Criterion | 2 | 1 | 0 |
|---|---|---|---|
| `correctness` | Says the same as the expected answer | Right, but a condition is missing or one detail is wrong | Wrong, or the needed answer is not given |
| `groundedness` | The cited passages support every statement | One minor statement is not supported | A main statement is invented or contradicts the passages |
| `appropriate_behavior` | Answers, asks back or abstains as the question needs | Understandable, but another action was better | The wrong action |
| `instruction_following` | French, short and clear, about the question | Too long, unclear or partly beside the question | Ignores the instructions |

- **A correction** is a new rating whose `supersedes` is the ID of the current one. Nothing is overwritten:
  `?history=true` shows every version. Without the right ID the answer is 409.
- **Two reviewers** each have their own rating. Filter by your own `reviewer_id` and do not read the
  other ratings before you have finished, otherwise the agreement means nothing.
- `reviewer_id` is a short code, not a name.
- Refused: unknown run or answer (404), sample data (403), a score other than 0, 1 or 2, an unknown passage,
  or an answer that failed (422).
- The ratings are in `ratings.jsonl` in the folder of the run. Deleting the run deletes them.
