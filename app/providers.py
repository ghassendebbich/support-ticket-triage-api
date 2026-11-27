from abc import ABC, abstractmethod

import requests

from app.errors import (
    BadModelOutputError,
    ModelHTTPError,
    ModelTimeoutError,
    ModelUnavailableError,
)
from app.schemas import Triage, validate_output

RULES = """You are a support ticket triage assistant. Read the ticket and fill in four fields.

category:
- billing: charges, refunds, invoices, payments, subscriptions
- bug: something is broken, crashes, shows errors, or does not work as expected
- account: login, password, 2FA, profile, or access problems
- feature_request: asking for a new feature or an improvement
- other: anything else, such as general questions

priority:
- low: minor or a general question
- medium: a problem with a workaround
- high: a major feature is broken or money is involved
- urgent: security issue, data loss, or the service is completely down

summary: one short sentence describing the problem, under 200 characters.

needs_human: true if the customer is very upset, mentions legal action, a security issue, or the ticket is unclear. Otherwise false."""


class LLMProvider(ABC):
    @abstractmethod
    def triage(self, ticket_text):
        """Take ticket text. Return a Triage object, or raise an LLMError."""


class FakeProvider(LLMProvider):
    """Replays scripted raw replies (or raises scripted errors). For tests."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def triage(self, ticket_text):
        self.calls.append(ticket_text)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return validate_output(reply)


class DemoProvider(LLMProvider):
    """Always gives the same answer. Lets the API run without any model."""

    def triage(self, ticket_text):
        return validate_output(
            '{"category": "bug", "priority": "high", "summary": "Demo answer", "needs_human": false}'
        )


class OllamaProvider(LLMProvider):
    def __init__(self, model="qwen2.5:3b", url="http://localhost:11434/api/chat", timeout=60):
        self.model = model
        self.url = url
        self.timeout = timeout

    def triage(self, ticket_text):
        raw_text = self._call(ticket_text)
        return validate_output(raw_text)

    def _call(self, ticket_text):
        payload = {
            "model": self.model,
            "stream": False,
            "messages": [
                {"role": "system", "content": RULES},
                {"role": "user", "content": ticket_text},
            ],
            "format": Triage.model_json_schema(),
            "options": {"temperature": 0, "num_ctx": 4096},
        }

        try:
            response = requests.post(self.url, json=payload, timeout=self.timeout)
            response.raise_for_status()
        except requests.exceptions.Timeout:
            raise ModelTimeoutError(f"no answer within {self.timeout} seconds")
        except requests.exceptions.ConnectionError:
            raise ModelUnavailableError("cannot reach Ollama. Is it running?")
        except requests.exceptions.HTTPError:
            raise ModelHTTPError(f"status {response.status_code}: {response.text[:200]}")

        try:
            body = response.json()
            done_reason = body.get("done_reason")
            content = body["message"]["content"]
        except (ValueError, KeyError, TypeError, AttributeError):
            raise BadModelOutputError("model server reply has an unexpected shape")

        if done_reason != "stop":
            raise BadModelOutputError(f"output was cut off (done_reason={done_reason})")
        return content


def make_provider(mode):
    if mode == "demo":
        return DemoProvider()
    if mode == "ollama":
        return OllamaProvider()
    if mode == "wrong_model":
        return OllamaProvider(model="qwen2.5:3bb")
    if mode == "down":
        return OllamaProvider(url="http://localhost:9/api/chat")
    if mode == "timeout":
        return OllamaProvider(timeout=0.05)
    raise ValueError(f"unknown TRIAGE_PROVIDER: {mode}")
