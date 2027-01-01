"""The one interface every language model must follow, so the provider can change."""
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Reply:
    text: str
    input_tokens: int
    output_tokens: int
    problem: str | None = None  # why the reply is unusable: truncated, refused...


class LLMError(Exception):
    """A call that returned no reply.

    billed: the provider may have charged it (a timeout, a lost connection).
    fatal: every later call would fail the same way (a wrong key, no credit).
    """

    def __init__(self, code, status="inference_error", billed=False, fatal=False):
        super().__init__(code)
        self.code, self.status, self.billed, self.fatal = code, status, billed, fatal


class LLM(Protocol):
    model: str
    usd_per_mtok: tuple[float, float]  # input, output
    max_tokens: int

    def complete(self, system: str, user: str, schema: dict) -> Reply: ...
