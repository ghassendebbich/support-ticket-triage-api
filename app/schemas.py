from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.errors import BadModelOutputError, ModelRefusalError


class Triage(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    category: Literal["billing", "bug", "account", "feature_request", "other"]
    priority: Literal["low", "medium", "high", "urgent"]
    summary: str = Field(min_length=1, max_length=200)
    needs_human: bool


class TicketRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str


class TriageResponse(BaseModel):
    triage: Triage
    flagged: bool


REFUSAL_PHRASES = [
    "i can't",
    "i can’t",
    "i cannot",
    "i'm sorry",
    "i am sorry",
    "i'm unable",
    "i am unable",
    "i'm not able",
    "i won't",
    "as an ai",
]


def looks_like_refusal(text):
    lowered = text.lower()
    for phrase in REFUSAL_PHRASES:
        if phrase in lowered:
            return True
    return False


def validate_output(raw_text):
    """Turn the model's raw text into a Triage object, or raise an LLMError.

    The refusal check runs only after validation fails, so a valid ticket that
    contains words like "I can't" is never mistaken for a refusal. Error messages
    contain codes and field names only, never the model's text or the ticket's.
    """
    try:
        return Triage.model_validate_json(raw_text)
    except ValidationError as e:
        if looks_like_refusal(raw_text):
            raise ModelRefusalError("model reply looks like a refusal")
        problem = e.errors()[0]
        raise BadModelOutputError(f"{problem['type']} on {problem['loc']}")
