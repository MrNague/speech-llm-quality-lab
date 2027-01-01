# Results API

Read-only. It listens on `127.0.0.1` only, so other computers cannot reach it.

From the root of the repository, after the Quick start of the main README:

```powershell
.\.venv\Scripts\python.exe -m pip install "fastapi>=0.115,<0.116" "uvicorn[standard]>=0.32,<0.33"
.\.venv\Scripts\python.exe -m backend
```

Then open <http://127.0.0.1:8000/docs> to try every address.

| Address | Content |
|---|---|
| `/api/runs`, `/api/runs/{run_id}` | Runs: samples first, then real ones, newest first |
| `/api/runs/{run_id}/predictions` | Transcripts or answers. Filters: `branch`, `retrieval_method`, `case_id` |
| `/api/runs/{run_id}/metrics` | Scores. Filters: `branch`, `retrieval_method` |
| `/api/cases`, `/api/cases/{case_id}` | Questions |
| `/api/passages`, `/api/passages/{passage_id}` | Passages of the public guides |
| `/api/recordings`, `/api/recordings/{case_id}/audio` | Recordings and their WAV file |

- Records follow the schemas in `src/quality_lab/data/schemas/`, plus one field: `fictional`. When it is `true`, show the "Sample data" label.
- An unknown ID gives a 404 error. An empty list means that the run has no result yet: show "Not available", never 0.
- Real runs are read from the QualityLab folder of the user: `run.json`, `predictions.jsonl` and `metrics.jsonl`. The ASR pilot writes its scores to `metrics.json` in another format, so they do not appear yet (#40).
- Private recordings are read from `data/local/*/audio_manifest.jsonl`. A `case_id` must be used only once across these folders: the first one found is played.
- A damaged `run.json` or manifest is ignored, with a warning in the terminal.
