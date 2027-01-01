# T10: answers with sources

The `answer` command searches the passages for each `dev` question, sends the best ones to an
external LLM and saves the answer with its sources. The `test` questions stay closed until the
final experiment (T11).

## Use

```
python -m quality_lab answer --limit 3
python -m quality_lab answer --estimate     # highest cost, without key or call
```

The key goes in `.env` (copy `.env.example`), which Git ignores, or in the environment variable
`GROQ_API_KEY`. The settings are in `configs/answers.json`.

## The model

`openai/gpt-oss-120b`, an open model, on Groq's free plan. The budget is set to 0 EUR, so a paid
model is refused before any call.

- [Groq's limits](https://console.groq.com/docs/rate-limits), read on 2027-01-01: 10 requests and
  8,000 tokens per minute, 100 requests and 200,000 tokens per day. The limits page of the account
  has the exact values.
- At the limit per minute the program waits, and this pause is not counted in `elapsed_s`. At the
  limit per day it stops with `quota_exhausted`. [T11](T11-experiment.md) can continue the next day.
- Only an account **without a payment method** is free. Groq bills the others, and the program
  cannot see the difference.

Claude (`generation/claude.py`) is the paid alternative. It needs `pip install -e ".[llm]"`, the
variable `ANTHROPIC_API_KEY`, and a `budget_eur` between 0 and 5.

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
| Daily limit of the free plan | `inference_error` | `quota_exhausted` | skipped |
| Cut off, refused, unusable | `invalid_output` | `truncated`, `refused`, `invalid_json`, `invalid_schema`, `unknown_citation`, `missing_citation` | continue |
| Spending cap | `skipped` | `budget_exceeded` | skipped |

Every prediction stores its time, tokens and cost. The run stores the model, the prompt version
and the prompt hash.

## The spending cap (paid models)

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
- **No retry after a timeout**, because a paid call could be billed twice. Only a rate limit is
  tried again.
- **No fallback model** after a refusal: one run must measure one model.
- **The answers can still change between two runs**: Groq uses the temperature 0 and the seed 0,
  but does not guarantee the same result.

First result on the development questions: [evidence/T10-answers-dev.md](evidence/T10-answers-dev.md).
