import httpx
import pytest

from backend.app import llm


class Resp:
    def __init__(self, status, payload=None):
        self.status_code, self._p, self.text = status, payload or {}, "x"

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("e", request=None, response=self)

    def json(self):
        return self._p


OK = {"choices": [{"message": {"content": "```python\nx=1\n```"}}], "usage": {"prompt_tokens": 1, "completion_tokens": 1}}


def client(monkeypatch, script):
    calls = iter(script)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)

    def post(*a, **k):
        r = next(calls)
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(llm.httpx, "post", post)
    return llm.OpenAICompatClient("http://x/v1", "k", "m", 5)


def test_retries_network_drop_and_429_then_succeeds(monkeypatch):
    c = client(monkeypatch, [httpx.RemoteProtocolError("incomplete chunked read"), Resp(429), Resp(503), Resp(200, OK)])
    assert "x=1" in c.chat([{"role": "user", "content": "hi"}]).text


def test_gives_up_after_four_tries(monkeypatch):
    c = client(monkeypatch, [Resp(503)] * 4)
    with pytest.raises(llm.LLMError, match="HTTP 503"):
        c.chat([{"role": "user", "content": "hi"}])


def test_auth_errors_are_not_retried(monkeypatch):
    c = client(monkeypatch, [Resp(401)])
    with pytest.raises(llm.LLMError, match="HTTP 401"):
        c.chat([{"role": "user", "content": "hi"}])
