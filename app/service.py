from app.errors import InvalidTicketError

MAX_TICKET_CHARS = 2000

SUSPICIOUS_PHRASES = [
    "ignore all previous instructions",
    "ignore previous instructions",
    "ignore the above",
    "forget your instructions",
    "disregard your instructions",
    "system:",
]


def looks_suspicious(text):
    lowered = text.lower()
    for phrase in SUSPICIOUS_PHRASES:
        if phrase in lowered:
            return True
    return False


class TriageService:
    def __init__(self, provider):
        self.provider = provider

    def process(self, ticket_text):
        cleaned = ticket_text.strip()

        if cleaned == "":
            raise InvalidTicketError("ticket is empty")
        if len(cleaned) > MAX_TICKET_CHARS:
            raise InvalidTicketError(f"ticket is longer than {MAX_TICKET_CHARS} characters")

        result = self.provider.triage(cleaned)

        flagged = looks_suspicious(cleaned)
        if flagged:
            result = result.model_copy(update={"needs_human": True})

        return result, flagged
