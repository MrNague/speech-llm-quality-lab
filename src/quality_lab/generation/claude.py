"""Claude behind the LLM interface. Needs: pip install -e ".[llm]" """
import os
from pathlib import Path

from .llm import LLMError, Reply

KEY = "ANTHROPIC_API_KEY"
# US dollars per million tokens (input, output), from Anthropic's price list, December 2026.
PRICES = {
    "claude-opus-5-6": (4.0, 20.0),
    "claude-sonnet-5-6": (2.0, 10.0),
    "claude-haiku-5-5": (0.1, 0.5),
}
PROBLEMS = {"max_tokens": "truncated", "refusal": "refused",
            "schema_enforcement_failed": "invalid_schema"}


def read_key(path=Path(".env")):
    """The key comes from the environment or from .env, which Git ignores."""
    if os.environ.get(KEY):
        return os.environ[KEY]
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == KEY:
                return value.strip().strip("\"'") or None
    return None


class Claude:
    def __init__(self, model, effort, max_tokens, timeout_s, api_key, http_client=None):
        import anthropic
        self.model, self.effort, self.max_tokens = model, effort, max_tokens
        self.usd_per_mtok = PRICES[model]
        # No automatic retry: a retry after a timeout could be billed twice.
        self.client = anthropic.Anthropic(api_key=api_key, timeout=timeout_s, max_retries=0,
                                          http_client=http_client)

    def complete(self, system, user, schema):
        import anthropic
        import httpx2
        never_sent = (httpx2.ConnectError, httpx2.ConnectTimeout)
        try:
            # No fallback model on a refusal: one run must measure one model.
            reply = self.client.messages.create(
                model=self.model, max_tokens=self.max_tokens, system=system,
                messages=[{"role": "user", "content": user}],
                output_config={"effort": self.effort,
                               "format": {"type": "json_schema", "schema": schema}})
        except anthropic.APITimeoutError as problem:
            raise LLMError("timeout", status="timeout",
                           billed=not isinstance(problem.__cause__, never_sent)) from problem
        except anthropic.APIConnectionError as problem:
            raise LLMError("connection_error",
                           billed=not isinstance(problem.__cause__, never_sent)) from problem
        except anthropic.RateLimitError as problem:
            raise LLMError("rate_limited") from problem
        except anthropic.APIStatusError as problem:
            code = problem.status_code
            # After a server failure the work may be billed. 529 means it never started.
            raise LLMError(f"http_{code}", billed=code >= 500 and code != 529,
                           fatal=400 <= code < 500) from problem
        except ValueError as problem:  # a reply that is not JSON
            raise LLMError("bad_response", billed=True) from problem
        if not isinstance(reply, anthropic.types.Message):  # for example a Wi-Fi login page
            raise LLMError("bad_response", billed=True)
        text = next((b.text for b in reversed(reply.content) if b.type == "text"), "")
        problem = None if reply.stop_reason == "end_turn" else PROBLEMS.get(
            reply.stop_reason, "unexpected_stop")
        return Reply(text, reply.usage.input_tokens, reply.usage.output_tokens, problem)
