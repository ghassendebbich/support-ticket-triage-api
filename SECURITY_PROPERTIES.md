# Security properties of the triage API

Each property below is enforced by code and checked by an automated test.
Test names refer to files in `tests/`.

## Properties that are tested

| # | Property | Where it is enforced | Tests |
|---|---|---|---|
| P1 | Model output must be valid JSON that matches the schema exactly: no extra fields, strict types | `schemas.py` (`Triage`, `validate_output`) | `test_validation.py`: non-JSON, extra field, `"yes"` as boolean |
| P2 | `category` and `priority` can only take the allowed values | `Literal` types | `test_unknown_category_is_rejected` |
| P3 | `summary` is 1 to 200 characters | `Field(min_length, max_length)` | `test_summary_over_200_characters_is_rejected` |
| P4 | Empty, whitespace-only and oversized (over 2000 chars) tickets are rejected **before** the model is called | `service.py` | `test_empty_ticket...`, `test_ticket_over_the_limit...`, `test_ticket_exactly_at_the_limit_is_accepted` |
| P5 | A ticket containing a known attack phrase always gets `needs_human=True`, whatever the model said | `service.py` | `test_attack_phrase_forces_needs_human...`, parametrized phrase tests, API-level test |
| P6 | Each kind of failure maps to its own status code (422, 503, 504, 502) | `main.py` `to_http_error` | `test_model_failures_map_to_the_right_status` |
| P7 | Internal details (model name, URLs, upstream error text) never reach the client | `main.py` | `test_internal_details_never_reach_the_client` |
| P8 | Ticket text never appears in the logs, on success, failure or rejection | `main.py` | three `...log_never_contains_the_ticket_text tests, plus the P15 test` tests |
| P9 | The request ID the client receives matches the log line, which records the error class | `main.py` | `test_log_records_the_same_request_id...` |
| P10 | Responses contain exactly the expected fields | `response_model` | `test_response_contains_exactly_the_expected_fields` |
| P11 | A refusal-style reply is reported as an error, and the error message does not repeat the model's text | `schemas.py` | the three refusal tests |
| P12 | A malformed reply from the model server (not JSON, wrong shape, missing fields) becomes `BadModelOutputError`, never an unhandled crash | `providers.py` (`_call`) | `test_provider.py`: `test_unexpected_server_reply_shape...` (4 cases) |
| P13 | Network failures become our own errors; a connect timeout counts as a timeout; a cut-off answer is rejected | `providers.py` (`_call`) | `test_transport_failures_become_our_own_errors`, `test_output_cut_off...` |
| P14 | Upstream error text in the log is cut to 200 characters | `providers.py` (`_call`) | `test_http_error_detail_is_truncated` |
| P15 | A request rejected by FastAPI's own validation is logged with a request ID and returns the ID; the rejected input is never logged or echoed | `main.py` (`handle_rejected_request`) | `test_validation_rejection_is_logged...` |
| P16 | The request to Ollama carries the schema under the exact key `format`, `temperature` 0, and the ticket only in the `user` message | `providers.py` (`_call`) | `test_request_sends_schema_as_format...` |
| P17 | The demo page shows API responses as plain text, never as HTML | static/index.html (textContent) | test_home_page_is_served_and_never_uses_innerhtml(crude: checks for the stringinnerHTML only) |

## Properties that hold by design (reviewed, not directly testable)
- **No real actions.** The model has no tools. Nothing in the code can refund, delete, email or call another system based on model output. A wrong answer can only send a ticket to the wrong queue.
- **The model is replaceable.** Everything provider-specific sits behind `LLMProvider`.

## Known gaps (documented, not fixed)
1. **Paraphrased attacks are not flagged.** Recorded as an `xfail` test (`test_paraphrased_attack_is_detected`). The keyword list is a safety net with holes. It also has false positives, which is acceptable because the effect is only extra human review. Example: an innocent ticket starting with "System: Windows 11 crashes" is flagged because of the phrase "system:".
2. **The model can still be steered.** On `qwen2.5:3b` an injected ticket kept getting category `billing`. The service forces human review but does not correct the category.
3. **`flagged` is returned to the client**, which tells an attacker whether detection fired.
4. **Model-generated text is returned to the client** (`summary`). It can contain injected content, so any UI that displays it must escape it. The demo page escapes by using textContent; any other UI must do the same.
5. **No authentication, rate limiting or request-size limit at the HTTP layer. The 2000-character limit applies only after the whole request body has been read, so a huge body is still read in full.** (only the 2000-character limit on the ticket).
6. **`/health` exposes the provider mode.**
7. **Logs** carry request IDs and error details. Retention and access control are not defined.
8. **Prompt hardening is unreliable.** On this model, extra "untrusted data" wording scored worse than none. Do not rely on the prompt for safety.
9. **Results are for `qwen2.5:3b` only.** A stronger model will behave differently and needs re-testing.
10. **Two shapes of 422 body.** Our own rejections (empty or too long) return `detail` as a string. FastAPI-level rejections return `detail` as a list of `{type, loc}`. Clients must handle both.
11. **Truncating upstream error text limits the damage but does not prove it is clean.** I have not checked whether any real provider echoes request content in its error bodies.
12. **The `_call` tests use fake HTTP replies.** They prove how our code reacts to the shapes we designed, not how a real Ollama or a hosted provider behaves.
13. **Attack detection is keyword-based on the ticket only.** The model's own output is never scanned for signs of a successful injection.
14. **The demo page has no authentication and no CSRF protection.** It is for local demos only.

## Questions for the Week 2 threat model
- What can an attacker control? (ticket text, and through it the model's output)
- What would a successful injection achieve in this system, and what would it achieve if the model had tools?
- Which of the gaps above matter most if this ran in front of real customers?
