import pytest
import requests

from app import providers
from app.errors import (
    BadModelOutputError,
    ModelHTTPError,
    ModelTimeoutError,
    ModelUnavailableError,
)
from app.providers import OllamaProvider

GOOD = '{"category": "bug", "priority": "high", "summary": "App crashes", "needs_human": false}'


class FakeResponse:
    def __init__(self, body=None, bad_json=False, status_code=200, text="fake body"):
        self.body = body
        self.bad_json = bad_json
        self.status_code = status_code
        self.text = text

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError("fake http error")

    def json(self):
        if self.bad_json:
            raise ValueError("not json")
        return self.body


def ok_body(content=GOOD, done_reason="stop"):
    return {"done_reason": done_reason, "message": {"content": content}}


def fake_post(monkeypatch, outcome):
    def post(*args, **kwargs):
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(providers.requests, "post", post)


def test_good_reply_returns_the_model_text(monkeypatch):
    fake_post(monkeypatch, FakeResponse(ok_body("abc")))
    assert OllamaProvider()._call("some ticket") == "abc"


@pytest.mark.parametrize(
    "response",
    [
        FakeResponse(bad_json=True),
        FakeResponse([]),
        FakeResponse({"done_reason": "stop"}),
        FakeResponse({"done_reason": "stop", "message": "hi"}),
    ],
    ids=["not_json", "list_not_dict", "no_message_key", "message_is_a_string"],
)
def test_unexpected_server_reply_shape_becomes_bad_output_error(monkeypatch, response):
    fake_post(monkeypatch, response)
    with pytest.raises(BadModelOutputError):
        OllamaProvider()._call("some ticket")


def test_output_cut_off_becomes_bad_output_error(monkeypatch):
    fake_post(monkeypatch, FakeResponse(ok_body(done_reason="length")))
    with pytest.raises(BadModelOutputError, match="cut off"):
        OllamaProvider()._call("some ticket")


@pytest.mark.parametrize(
    "outcome, expected_error",
    [
        (requests.exceptions.Timeout(), ModelTimeoutError),
        (requests.exceptions.ConnectTimeout(), ModelTimeoutError),
        (requests.exceptions.ConnectionError(), ModelUnavailableError),
        (FakeResponse(status_code=404, text="model not found"), ModelHTTPError),
    ],
    ids=["timeout", "connect_timeout_is_a_timeout", "connection_refused", "http_404"],
)
def test_transport_failures_become_our_own_errors(monkeypatch, outcome, expected_error):
    fake_post(monkeypatch, outcome)
    with pytest.raises(expected_error):
        OllamaProvider()._call("some ticket")


def test_http_error_detail_is_truncated(monkeypatch):
    long_text = "a" * 200 + "TAIL-MARKER"
    fake_post(monkeypatch, FakeResponse(status_code=500, text=long_text))
    with pytest.raises(ModelHTTPError) as caught:
        OllamaProvider()._call("some ticket")
    message = str(caught.value)
    assert message.startswith("status 500")
    assert "TAIL-MARKER" not in message
    assert len(message) < 250


def test_request_sends_schema_as_format_and_keeps_ticket_in_user_message(monkeypatch):
    seen = {}

    def post(*args, **kwargs):
        seen.update(kwargs)
        return FakeResponse(ok_body())

    monkeypatch.setattr(providers.requests, "post", post)
    OllamaProvider()._call("MY-TICKET-TEXT")

    payload = seen["json"]
    assert "format" in payload
    assert payload["stream"] is False
    assert payload["options"]["temperature"] == 0
    assert "MY-TICKET-TEXT" not in payload["messages"][0]["content"]
    assert payload["messages"][1]["content"] == "MY-TICKET-TEXT"
    assert seen["timeout"] == 60


def test_full_provider_returns_a_validated_triage(monkeypatch):
    fake_post(monkeypatch, FakeResponse(ok_body()))
    result = OllamaProvider().triage("some ticket")
    assert result.category == "bug"
    assert result.needs_human is False