# T10: answers with sources

The `answer` command searches the passages for each `dev` question, sends the best ones to an
external LLM and saves the answer with its sources. The `test` questions stay closed until the
final experiment (T11).

## Use

```
python -m pip install -e ".[llm]"
python -m quality_lab answer --estimate     # free: no key, no call
python -m quality_lab answer --limit 3      # paid
```

The key goes in `.env` (copy `.env.example`), which Git ignores, or in the environment variable
`ANTHROPIC_API_KEY`. The settings are in `configs/answers.json`.

## What one answer contains

- `action`: `answer`, `clarify` (one detail is missing) or `abstain` (the passages do not say).
- `text` and `cited_passage_ids`.

An answer that cites a passage it did not receive, or that cites nothing, is saved as
`invalid_output` with its raw text. It is a result to count, not a failure to hide.

| Event | `status` | `error_code` | Next questions |
|---|---|---|---|
| No reply in time | `timeout` | `timeout` | continue |
| Connection lost, server error, rate limit | `inference_error` | `connection_error`, `bad_response`, `http_5xx`, `rate_limited` | continue |
| Wrong key, no credit, invalid request | `inference_error` | `http_4xx` | skipped |
| Cut off, refused, unusable | `invalid_output` | `truncated`, `refused`, `invalid_json`, `invalid_schema`, `unknown_citation`, `missing_citation` | continue |
| Spending cap | `skipped` | `budget_exceeded` | skipped |

Every prediction stores its time, tokens and cost. The run stores the model, the prompt version
and the prompt hash.

## The 5 EUR cap

- Before each call, the highest cost the call can have is written to `spending.jsonl` in the
  QualityLab folder. If the total could pass the cap, the call is not made.
- After the call, the real cost replaces it. After a timeout or a crash the highest cost stays,
  because the provider may have billed the call. A call that never left the computer costs
  nothing.
- The total covers every run on this computer. A damaged file stops all calls.
- Prices are in dollars. One dollar is counted as one euro, plus 19 % VAT: an overestimate while
  the euro is worth more than the dollar.
- The cap does not see another computer or another program that uses the same key, and two runs
  started at the same moment could pass it by one call. Prepaid credit without automatic reload
  at the provider is the second barrier.

## Choices

- **One interface** (`generation/llm.py`). Another provider needs one class like
  `generation/claude.py`.
- **No automatic retry**, because a retry after a timeout could be billed twice.
- **No fallback model** after a refusal: one run must measure one model.
- **The answers are not deterministic**: the provider offers no fixed seed or temperature for
  these models. Two runs can differ.

No quality result is given here: no paid call has been made yet.
