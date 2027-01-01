# Speech & LLM Quality Lab

**When a question is spoken instead of typed, how much worse does an AI answer get?**

Speech recognition can turn *"six mois"* into *"dix mois"*. One wrong word, and the AI gives the wrong answer. This project measures that damage and looks for the search method that resists it best.

![Overview page with sample data](docs/design/screens/Overview-Desktop-light.png)

*Interface design with fictional data.*

## How it works

```mermaid
flowchart LR
  A[Typed question] --> C[Search in French public guides]
  B[Spoken question] --> W[Whisper transcript] --> C
  C --> D[AI answer with sources] --> E[Compare the results]
```

1. Ask the same French question twice: typed and spoken.
2. Search the documents with three methods: BM25, dense and hybrid.
3. Compare the passages found and the answers given.

## Status

| Part | State |
|---|---|
| Audio validation, Whisper pilot, WER/CER | Working |
| Interface design | Ready |
| Document search: BM25, dense, hybrid | Working |
| [Results API](backend/README.md) | Working, with sample results |
| AI answers, connected interface | Planned |

First search results, on 20 typed development questions: BM25 finds a useful passage for 9, dense for 14, hybrid for 16. [Details and limits](docs/evidence/T9-retrieval-dev.md). There are no results on spoken questions or AI answers yet.

## Quick start

Windows PowerShell, Python 3.11:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
.\.venv\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e .
.\.venv\Scripts\python.exe scripts/make_fixtures.py
.\.venv\Scripts\python.exe -m pytest -q
```

To transcribe real audio, follow the [ASR setup guide](docs/guides/AP2_START.md).

## Learn more

- [Documentation](docs/README.md)
- [Interface design](docs/design/README.md)
- [Open tasks](https://github.com/MrNague/speech-llm-quality-lab/issues)

## Privacy

Never commit personal recordings, transcripts, model weights or API keys.

## Team

Pascal Nague, Michel-Ange and Akepson. Project started by Pascal Cabrel Nague.

Code: [MIT](LICENSE). Models, datasets and recordings keep their own licenses.
