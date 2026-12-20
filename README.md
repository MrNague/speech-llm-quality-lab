# Speech & LLM Quality Lab

How much does a RAG answer degrade when the question is spoken and transcribed instead of typed?

We compare three retrieval methods on the same French questions, once with the exact text and once with the speech recognition transcript.

**Status:** under development. ASR tooling exists; the RAG part is planned and has no results yet.

![Overview page with fictional sample data](docs/design/screens/Overview-Desktop-light.png)

*Interface design. All values shown are fictional.*

## The experiment

```mermaid
flowchart LR
  Q[French question] --> T[Exact text]
  Q --> A[Recording] --> W[Whisper transcript]
  T --> R[BM25 / dense / hybrid]
  W --> R
  D[Public French guides] --> R
  R --> G[Answer with cited passages]
  G --> E[Evaluation]
```

| Stage | Measures |
|---|---|
| Speech recognition | WER, CER, error severity |
| Retrieval | Recall@k, MRR |
| Answer | Correctness, groundedness, appropriate behavior, instruction following |

## What works today

- Python package and command-line interface
- JSON schemas and audio manifest validation
- Local faster-whisper pilot runner
- Raw and normalized WER/CER
- Recording and reference review scripts
- Automated tests

**Not built yet:** document ingestion, retrieval, answer generation, results API and the connected interface. `app.py` is a placeholder.

## Setup

Python 3.11, from the repository root, in Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
.\.venv\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e .
.\.venv\Scripts\python.exe scripts/make_fixtures.py
.\.venv\Scripts\python.exe -m pytest -q -rs
.\.venv\Scripts\python.exe -m quality_lab validate --config configs/dev.json
```

Real transcription also needs the optional ASR dependencies and local model weights: see the [AP2 setup guide](docs/guides/AP2_START.md).

## Repository

```text
src/quality_lab/   Python package
tests/             Automated tests
scripts/           Fixtures, recording and hardware tools
configs/           Development and pilot configurations
data/              Corpus, labels and sample LLM cases
docs/              Design, guides, specifications and evidence
```

Full index: [docs/README.md](docs/README.md).

## Data rules

- Never commit personal recordings, transcripts, model weights, keys or diagnostic packages.
- `data/local/`, `runs/` and `models/` stay on your computer.
- Access to a recording does not give permission to publish it or train on it.
- Synthetic fixtures test the software. They are not evidence of model quality.

## Team

Pascal Nague, Michel-Ange and Akepson. The project was initiated by Pascal Cabrel Nague.

Software licensing is not settled yet. Models, datasets and recordings keep their own licenses.
