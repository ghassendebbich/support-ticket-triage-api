class LLMError(Exception):
    """Base class for every failure that comes from the model side."""


class ModelUnavailableError(LLMError):
    """The model server cannot be reached."""


class ModelTimeoutError(LLMError):
    """The model server did not answer in time."""


class ModelHTTPError(LLMError):
    """The model server answered with an error status."""


class BadModelOutputError(LLMError):
    """The model answered, but the answer is unusable."""


class ModelRefusalError(LLMError):
    """The model's reply looks like a refusal."""


class InvalidTicketError(Exception):
    """The caller's ticket is not acceptable. Not a model failure."""
