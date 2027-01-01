"""The Groq adapter against a fake server: no network."""
from email.message import Message
import io
import json
import time
from urllib.error import HTTPError, URLError

import pytest

from quality_lab.generation.groq import Groq
from quality_lab.generation.llm import LLMError
from quality_lab.generation.prompt import SCHEMA


def reply(finish="stop", content="{}"):
    return io.BytesIO(json.dumps({
        "choices": [{"finish_reason": finish, "message": {"content": content}}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 7}}).encode())


def refusal(status, body=b"{}", retry_after=None):
    headers = Message()
    if retry_after:
        headers["retry-after"] = retry_after
    return HTTPError("url", status, "refused", headers, io.BytesIO(body))


def groq(*answers):
    sent, pauses, left = [], [], list(answers)

    def send(request, timeout):
        sent.append(request)
        answer = left.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer
    return Groq("openai/gpt-oss-120b", "low", 1000, 5, "test-key", send, pauses.append), sent, pauses


def test_request_and_reply():
    llm, sent, _ = groq(reply())
    answer = llm.complete("system", "user é", SCHEMA)
    assert (answer.text, answer.input_tokens, answer.output_tokens, answer.problem) == ("{}", 12, 7, None)
    body = json.loads(sent[0].data)
    assert body["response_format"]["json_schema"]["schema"] == SCHEMA
    assert body["response_format"]["json_schema"]["strict"] is True
    assert body["messages"][1]["content"] == "user é"
    assert sent[0].get_header("Authorization") == "Bearer test-key"


def test_cut_off_and_empty_replies():
    answer = groq(reply("length", None))[0].complete("s", "u", SCHEMA)
    assert (answer.text, answer.problem) == ("", "truncated")


def test_the_minute_limit_waits_and_tries_again():
    llm, sent, pauses = groq(refusal(429, retry_after="7.5"), refusal(429), reply())
    assert llm.complete("s", "u", SCHEMA).text == "{}"
    assert pauses == [7.5, 20.0] and len(sent) == 3


def test_the_daily_limit_stops_the_run():
    llm, sent, pauses = groq(refusal(429, retry_after="5000"))
    with pytest.raises(LLMError) as caught:
        llm.complete("s", "u", SCHEMA)
    assert caught.value.code == "quota_exhausted" and caught.value.fatal
    assert not pauses and len(sent) == 1


def test_it_does_not_try_forever():
    llm, sent, pauses = groq(*[refusal(429, retry_after="1") for _ in range(9)])
    with pytest.raises(LLMError) as caught:
        llm.complete("s", "u", SCHEMA)
    assert caught.value.code == "rate_limited" and len(sent) == 5 and len(pauses) == 4


@pytest.mark.parametrize("problem, code, status, fatal", [
    (refusal(401), "http_401", "inference_error", True),
    (refusal(503), "http_503", "inference_error", False),
    (refusal(413), "http_413", "inference_error", False),
    (refusal(400, b'{"error": {"code": "json_validate_failed"}}'), "invalid_schema", "invalid_output", False),
    (refusal(400, b"<html>"), "http_400", "inference_error", True),
    (TimeoutError(), "timeout", "timeout", False),
    (URLError(TimeoutError()), "timeout", "timeout", False),
    (URLError("no network"), "connection_error", "inference_error", False),
    (ConnectionResetError(), "connection_error", "inference_error", False),
    (io.BytesIO(b"<html>login</html>"), "bad_response", "inference_error", False),
    (io.BytesIO(b"[]"), "bad_response", "inference_error", False)])
def test_failures(problem, code, status, fatal):
    with pytest.raises(LLMError) as caught:
        groq(problem)[0].complete("s", "u", SCHEMA)
    assert (caught.value.code, caught.value.status, caught.value.fatal) == (code, status, fatal)
    assert "test-key" not in str(caught.value)


def test_a_failure_after_a_pause_reports_the_pause():
    llm, _, _ = groq(refusal(429, retry_after="1"), refusal(503))
    llm.sleep = lambda seconds: time.sleep(0.05)
    with pytest.raises(LLMError) as caught:
        llm.complete("s", "u", SCHEMA)
    assert caught.value.code == "http_503" and caught.value.waited_s >= 0.04


def test_the_key_does_not_follow_a_redirect():
    llm, sent, _ = groq(reply())
    llm.complete("s", "u", SCHEMA)
    assert "Authorization" not in sent[0].headers
