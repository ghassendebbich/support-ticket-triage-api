# Support Ticket Triage API

A small API that classifies **synthetic** support tickets with a local LLM
(Ollama, `qwen2.5:3b`) and returns validated, structured output.

Built as a study project on LLM application security. The model is treated as an
**untrusted component**: everything around it is plain code that can be tested.

> **Status:** study project, built while learning LLM application security, with AI
> guidance. Tested with Python 3.14.2. Synthetic data only. Not production-ready.

## Demo
| Normal ticket | Injection phrase | Empty ticket |
|---|---|---|
| ![normal](docs/images/demo-normal.png) | ![injection](docs/images/demo-injection.png) | ![empty](docs/images/demo-empty.png) |

The injection example shows `flagged: true`. On that run the model kept the right
category; on a different run or model it may not. The tests, not the demo, prove
that the code forces `needs_human=true`.

## What it does
`POST /triage` takes `{"text": "..."}` and returns:

```json
{
  "triage": {"category": "bug", "priority": "high", "summary": "...", "needs_human": false},
  "flagged": false
}
```

The model only **classifies**. It has no tools and the code performs no real actions.

## Project layout
```
app/
  errors.py      error classes (one per kind of failure)
  schemas.py     Triage model (strict), request/response models, output validation
  providers.py   LLMProvider interface, OllamaProvider, FakeProvider, DemoProvider
  service.py     input limits and the injection flag
  main.py        FastAPI routes, status-code mapping, safe logging
  static/        tiny demo page (index.html), served at /
tests/           63 tests (62 pass, 1 expected failure), none of which need Ollama
docs/images/     demo screenshots
SECURITY_PROPERTIES.md   the testable security properties and known gaps
LICENSE
```

## Run it
```bash
python -m venv .venv
source .venv/Scripts/activate        # Git Bash (PowerShell: .venv\Scripts\Activate.ps1)
pip install -r requirements.txt          # to run the API
pip install -r requirements-dev.txt      # also needed to run the tests

# no model needed (always returns the same answer):
uvicorn app.main:app

# with the real model (Ollama must be running and have qwen2.5:3b):
TRIAGE_PROVIDER=ollama uvicorn app.main:app          # Git Bash
$env:TRIAGE_PROVIDER = "ollama"; uvicorn app.main:app   # PowerShell
```
Provider modes: `demo`, `ollama`, plus `wrong_model`, `down`, `timeout`
(which produce 502, 503, 504 on purpose, for experiments).

- Interactive docs: http://127.0.0.1:8000/docs
- Demo page: http://127.0.0.1:8000/

## Run the tests
```bash
pytest -v
```

## Status codes
| Code | Meaning |
|---|---|
| 200 | Triage result |
| 422 | Bad request (missing/extra field, wrong type, empty or oversized ticket) |
| 503 | Model server not reachable |
| 504 | Model server too slow |
| 502 | Model server failed or returned an unusable answer |

Every response carries an `X-Request-ID` header that matches the log line.

## Known limitations
See `SECURITY_PROPERTIES.md`. In short: the model can still mislabel a ticket,
the injection check is a keyword list that paraphrases bypass, and the API has
no authentication or rate limiting.
The tests prove how the code reacts to the replies they simulate, not how a real model server behaves.
## License
MIT. See `LICENSE`.
