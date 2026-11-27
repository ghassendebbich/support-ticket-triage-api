import logging
import os
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from app.errors import (
    InvalidTicketError,
    LLMError,
    ModelTimeoutError,
    ModelUnavailableError,
)
from app.providers import make_provider
from app.schemas import TicketRequest, TriageResponse
from app.service import TriageService

logger = logging.getLogger("triage")
logger.setLevel(logging.INFO)
logger.propagate = False
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)

MODE = os.environ.get("TRIAGE_PROVIDER", "demo")
service = TriageService(make_provider(MODE))

app = FastAPI(title="Support Ticket Triage API")

@app.exception_handler(RequestValidationError)
async def handle_rejected_request(request, error):
    request_id = uuid.uuid4().hex[:8]
    problems = [{"type": p["type"], "loc": list(p["loc"])} for p in error.errors()][:5]
    logger.warning(
        "request_id=%s status=422 error=RequestValidationError problems=%s",
        request_id, problems,
    )
    return JSONResponse(status_code=422, content={"detail": problems}, headers={"X-Request-ID": request_id})


def to_http_error(error):
    if isinstance(error, InvalidTicketError):
        return 422, str(error)
    if isinstance(error, ModelTimeoutError):
        return 504, "the model took too long to answer"
    if isinstance(error, ModelUnavailableError):
        return 503, "the model service is unavailable"
    return 502, "the model service failed or returned an invalid answer"


@app.get("/health")
def health():
    return {"status": "ok", "provider": MODE}

INDEX_FILE = Path(__file__).parent / "static" / "index.html"


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(INDEX_FILE)


@app.post("/triage", response_model=TriageResponse)
def triage_ticket(request: TicketRequest, response: Response):
    request_id = uuid.uuid4().hex[:8]
    started = time.perf_counter()
    chars = len(request.text)

    try:
        result, flagged = service.process(request.text)
    except (InvalidTicketError, LLMError) as error:
        status, message = to_http_error(error)
        milliseconds = (time.perf_counter() - started) * 1000
        logger.warning(
            "request_id=%s status=%s ms=%.0f chars=%s error=%s detail=%r",
            request_id, status, milliseconds, chars, type(error).__name__, str(error),
        )
        raise HTTPException(status_code=status, detail=message, headers={"X-Request-ID": request_id})

    milliseconds = (time.perf_counter() - started) * 1000
    logger.info(
        "request_id=%s status=200 ms=%.0f chars=%s flagged=%s category=%s",
        request_id, milliseconds, chars, flagged, result.category,
    )
    response.headers["X-Request-ID"] = request_id
    return {"triage": result, "flagged": flagged}
