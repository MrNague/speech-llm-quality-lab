"""The real SDK against a fake server: no network and no cost."""
import json

import pytest

anthropic = pytest.importorskip("anthropic")
import httpx2

from quality_lab.generation.claude import KEY, Claude, read_key
from quality_lab.generation.llm import LLMError
from quality_lab.generation.prompt import SCHEMA


def claude(handler):
    return Claude("claude-opus-5-6", "low", 1000, 5, "test-key",
                  anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler)))


def message(stop="end_turn"):
    return httpx2.Response(200, json={
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-6",
        "content": [{"type": "thinking", "thinking": "", "signature": "s"},
                    {"type": "text", "text": "{}"}],
        "stop_reason": stop, "stop_sequence": None,
        "usage": {"input_tokens": 12, "output_tokens": 7}})


def test_request_and_reply():
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        return message()
    reply = claude(handler).complete("system", "user", SCHEMA)
    assert (reply.text, reply.input_tokens, reply.output_tokens, reply.problem) == ("{}", 12, 7, None)
    assert sent[0]["output_config"]["format"]["schema"] == SCHEMA
    assert sent[0]["output_config"]["effort"] == "low" and sent[0]["max_tokens"] == 1000


@pytest.mark.parametrize("stop, problem", [
    ("max_tokens", "truncated"), ("refusal", "refused"),
    ("schema_enforcement_failed", "invalid_schema"), ("pause_turn", "unexpected_stop")])
def test_unusable_replies(stop, problem):
    assert claude(lambda r: message(stop)).complete("s", "u", SCHEMA).problem == problem


@pytest.mark.parametrize("status, code, fatal, billed", [
    (401, "http_401", True, False), (400, "http_400", True, False),
    (429, "rate_limited", False, False), (529, "http_529", False, False),
    (500, "http_500", False, True)])
def test_refused_calls_are_sent_once(status, code, fatal, billed):
    calls = []

    def handler(request):
        calls.append(1)
        return httpx2.Response(status, json={"type": "error", "error": {"type": "x", "message": "m"}})
    with pytest.raises(LLMError) as caught:
        claude(handler).complete("s", "u", SCHEMA)
    assert (caught.value.code, caught.value.fatal, caught.value.billed) == (code, fatal, billed)
    assert len(calls) == 1


@pytest.mark.parametrize("reply", [
    httpx2.Response(200, text="<html>login</html>", headers={"content-type": "text/html"}),
    httpx2.Response(200, text="{broken", headers={"content-type": "application/json"})])
def test_a_reply_that_is_not_a_message(reply):
    with pytest.raises(LLMError) as caught:
        claude(lambda r: reply).complete("s", "u", SCHEMA)
    assert caught.value.code == "bad_response" and caught.value.billed


@pytest.mark.parametrize("problem, code, status, billed", [
    (httpx2.ReadTimeout("slow"), "timeout", "timeout", True),
    (httpx2.ConnectTimeout("slow"), "timeout", "timeout", False),
    (httpx2.ReadError("cut"), "connection_error", "inference_error", True),
    (httpx2.ConnectError("down"), "connection_error", "inference_error", False)])
def test_only_sent_calls_may_be_billed(problem, code, status, billed):
    def handler(request):
        raise problem
    with pytest.raises(LLMError) as caught:
        claude(handler).complete("s", "u", SCHEMA)
    assert (caught.value.code, caught.value.status, caught.value.billed) == (code, status, billed)


def test_key_from_environment_or_file(tmp_path, monkeypatch):
    monkeypatch.delenv(KEY, raising=False)
    path = tmp_path / ".env"
    assert read_key(path) is None
    path.write_text(f"# note\n{KEY}=\n")
    assert read_key(path) is None
    path.write_text(f'{KEY} = "from-file"\n', encoding="utf-8-sig")
    assert read_key(path) == "from-file"
    monkeypatch.setenv(KEY, "from-environment")
    assert read_key(path) == "from-environment"
