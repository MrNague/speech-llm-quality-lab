"""The one interface every language model must follow, so the provider can change."""
from dataclasses import dataclass
import os
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class Reply:
    text: str
    input_tokens: int
    output_tokens: int
    problem: str | None = None  # why the reply is unusable: truncated, refused...
    waited_s: float = 0.0  # pause for a rate limit, not counted as answer time


class LLMError(Exception):
    """A call that returned no reply.

    billed: the provider may have charged it (a timeout, a lost connection).
    fatal: every later call would fail the same way (a wrong key, no credit).
    waited_s: pause for a rate limit before the failure, not counted as answer time.
    """

    def __init__(self, code, status="inference_error", billed=False, fatal=False):
        super().__init__(code)
        self.waited_s = 0.0
        self.code, self.status, self.billed, self.fatal = code, status, billed, fatal


class LLM(Protocol):
    model: str
    usd_per_mtok: tuple[float, float]  # input, output
    max_tokens: int

    def complete(self, system: str, user: str, schema: dict) -> Reply: ...


def read_key(name, path=Path(".env")):
    """The key comes from the environment or from .env, which Git ignores."""
    if os.environ.get(name):
        return os.environ[name].strip()
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            found, _, value = line.partition("=")
            if found.strip() == name:
                return value.strip().strip("\"'") or None
    return None
