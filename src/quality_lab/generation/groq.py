"""An open model on Groq's free plan, behind the LLM interface. No extra package."""
from http.client import HTTPException
import json
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .llm import LLMError, Reply

KEY = "GROQ_API_KEY"
URL = "https://api.groq.com/openai/v1/chat/completions"
# Zero on the free plan only. An account with a payment method is billed by Groq.
PRICES = {"openai/gpt-oss-120b": (0.0, 0.0), "openai/gpt-oss-20b": (0.0, 0.0)}
LONGEST_WAIT_S = 90  # the limit per minute needs less, the limit per day needs more
ATTEMPTS = 5
FATAL = {400, 401, 402, 403, 404}


class RateLimited(Exception):
    def __init__(self, wait_s):
        super().__init__(wait_s)
        self.wait_s = wait_s


class Groq:
    def __init__(self, model, effort, max_tokens, timeout_s, api_key, send=urlopen, sleep=time.sleep):
        self.model, self.effort, self.max_tokens = model, effort, max_tokens
        self.usd_per_mtok = PRICES[model]
        self.timeout_s, self.key, self.send, self.sleep = timeout_s, api_key, send, sleep

    def complete(self, system, user, schema):
        body = json.dumps({
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "max_completion_tokens": self.max_tokens, "reasoning_effort": self.effort,
            "include_reasoning": False, "temperature": 0, "seed": 0,
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "grounded_answer", "strict": True, "schema": schema}},
        }).encode("utf-8")
        waited = 0.0
        for attempt in range(1, ATTEMPTS + 1):
            start = time.perf_counter()
            try:
                return self._attempt(body, waited)
            except RateLimited as limit:
                if limit.wait_s > LONGEST_WAIT_S:
                    raise LLMError("quota_exhausted", fatal=True) from limit
                if attempt < ATTEMPTS:
                    self.sleep(limit.wait_s)
                # A refused attempt and its pause are not answer time.
                waited += time.perf_counter() - start
            except LLMError as problem:
                problem.waited_s = waited
                raise
        problem = LLMError("rate_limited")
        problem.waited_s = waited
        raise problem

    def _attempt(self, body, waited):
        try:
            return self._reply(body, waited)
        except HTTPError as problem:
            if problem.code == 429:
                raise RateLimited(self._retry_after(problem)) from problem
            raise self._error(problem) from problem
        except (OSError, HTTPException) as problem:  # URLError and TimeoutError are OSError
            if isinstance(getattr(problem, "reason", problem), TimeoutError):
                raise LLMError("timeout", status="timeout", billed=True) from problem
            raise LLMError("connection_error", billed=True) from problem

    def _reply(self, body, waited):
        request = Request(URL, data=body, method="POST", headers={
            "Content-Type": "application/json",
            "User-Agent": "python-client/1.0"})
        # Unredirected: the key must never follow a redirect to another address.
        request.add_unredirected_header("Authorization", f"Bearer {self.key}")
        with self.send(request, timeout=self.timeout_s) as response:
            content = response.read()
        try:
            data = json.loads(content)
            choice, usage = data["choices"][0], data["usage"]
            reason = choice["finish_reason"]
            problem = {"stop": None, "length": "truncated"}.get(reason, "unexpected_stop")
            return Reply(choice["message"].get("content") or "", int(usage["prompt_tokens"]),
                         int(usage["completion_tokens"]), problem, waited)
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as problem:
            raise LLMError("bad_response", billed=True) from problem

    @staticmethod
    def _retry_after(problem):
        try:
            return max(1.0, float(problem.headers["retry-after"]))
        except (TypeError, ValueError):
            return 20.0

    @staticmethod
    def _error(problem):
        try:
            code = json.loads(problem.read())["error"].get("code")
        except (ValueError, KeyError, TypeError, AttributeError, OSError):
            code = None
        if code == "json_validate_failed":  # this answer failed, not the request
            return LLMError("invalid_schema", status="invalid_output")
        return LLMError(f"http_{problem.code}", billed=problem.code >= 500,
                        fatal=problem.code in FATAL)
