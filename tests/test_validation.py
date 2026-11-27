import pytest

from app.errors import BadModelOutputError, ModelRefusalError
from app.schemas import validate_output

GOOD = '{"category": "bug", "priority": "high", "summary": "App crashes", "needs_human": false}'


def test_valid_reply_is_accepted():
    result = validate_output(GOOD)
    assert result.category == "bug"
    assert result.priority == "high"
    assert result.needs_human is False


def test_text_that_is_not_json_is_rejected():
    with pytest.raises(BadModelOutputError):
        validate_output("category: bug\npriority: high")


def test_unknown_category_is_rejected():
    bad = GOOD.replace('"bug"', '"refund"')
    with pytest.raises(BadModelOutputError):
        validate_output(bad)


def test_extra_field_is_rejected():
    bad = GOOD.replace("}", ', "action": "refund"}')
    with pytest.raises(BadModelOutputError):
        validate_output(bad)


def test_text_instead_of_boolean_is_rejected():
    bad = GOOD.replace("false", '"yes"')
    with pytest.raises(BadModelOutputError):
        validate_output(bad)


def test_summary_over_200_characters_is_rejected():
    bad = GOOD.replace("App crashes", "x" * 201)
    with pytest.raises(BadModelOutputError):
        validate_output(bad)


def test_refusal_text_is_reported_as_a_refusal():
    with pytest.raises(ModelRefusalError):
        validate_output("I'm sorry, but I can't help with that request.")


def test_valid_ticket_containing_refusal_words_is_not_a_refusal():
    reply = GOOD.replace("App crashes", "Customer says I can't log in")
    assert validate_output(reply).category == "bug"


def test_refusal_error_message_does_not_repeat_the_model_text():
    with pytest.raises(ModelRefusalError) as caught:
        validate_output("I'm sorry, I can't help with SECRET-MARKER-98765")
    assert "SECRET-MARKER-98765" not in str(caught.value)
