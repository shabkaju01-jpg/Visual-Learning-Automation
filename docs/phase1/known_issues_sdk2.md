# Known Issues — SDK 2.x Migration

## KI-SDK2-1: Live Gemini smoke returns HTTP 429 (Retry-After 8972s) on Free Tier

Live Gemini smoke returns HTTP 429 (Retry-After 8972s) on Free Tier (0 requests/day quota for image generation). Requires billing-enabled account to close. No code change needed — the 2.x request shape is accepted by the live API (auth passed, quota response proves it reached Google's service).

---

## Full migration status

Status date: 2026-12-15. Branch: `phase/1-sdk2-migration` (commit `2f61811`).
This file records the SDK 2.x migration status and supersedes the SDK-version
statements in `known_issues_r6.md` / `known_issues_r7.md` / `known_issues_r8.md`.

## Migration status: COMPLETE for code and documentation; live image output still pending (quota)

### Resolved by this migration

| ID | Issue | Status |
|---|---|---|
| KI-SDK2-1 | Live blocker: HTTP 400 `The legacy Interactions API schema is no longer supported. Please upgrade your google-genai Python SDK to version >= 2.0.0 ... see https://ai.google.dev/gemini-api/docs/interactions-breaking-changes-may-2026` under `google-genai` 1.75.0 | RESOLVED — `requirements.txt` now pins `google-genai>=2.34.0,<3`; installed version is 2.34.0. A live `POST /v1beta/interactions` with the 2.x payload is processed by the service (no schema rejection). |
| KI-SDK2-2 | Constructor dependency hint named the retired 1.x pin | RESOLVED — `GeminiImageProvider.__init__` `TypeError` hint now names `google-genai>=2.0,<3`. |
| KI-SDK2-3 | `image_size="8K"` and model `gemini-nano-banana-3` were not valid SDK 2.x surface values | RESOLVED — `_VALID_SIZES` is now `{"512","1K","2K","4K"}` and `_VALID_MODELS` contains only ids verified in the 2.x Interactions `Model` enum; the default model is `gemini-nano-banana-2.1`. The NB3-only 8K cross-validation was removed with the model itself. |
| KI-SDK2-4 | SDK 2.x honours server `Retry-After` (a live 429 carried `Retry-After: 8972`/`9847`/`13200` seconds), so `interactions.create()` could sleep for hours inside `generate()` and bypass the service retry loop and `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS` deadline | MITIGATED — the provider constructs the client with `types.HttpOptions(timeout=<request_timeout_secs*1000>, retry_options=types.HttpRetryOptions(attempts=0))` and runs the create call on a daemon thread bounded by `join(timeout)`; an overrun raises `GeminiTimeoutError` through the existing mapping, so every retry and the total deadline stay under `ImageGenerationService` control. Verified by `tests/phase1/test_gemini_provider.py::TestProviderCallBounded`. |

### Open

| ID | Issue | Status |
|---|---|---|
| KI-R8-1 | Live Gemini image generation verification | OPEN — PENDING-with-error. Live attempt on 2026-12-15 (SDK 2.34.0, model `gemini-nano-banana-2.1`) authenticated and had its request shape accepted, but the account's project is on the Free Tier, where the model quota is zero. Verbatim live response: HTTP 429, `Retry-After: 8972`, body `{"error":{"message":"Rate limit exceeded for model gemini-nano-banana-2.1 (limit: 0 requests per day on Free Tier). Please upgrade your tier at https://aistudio.google.com/rate-limit.","code":"too_many_requests"}}`. Because the SDK's own Retry-After handling did not return within the per-request budget, the smoke test reported: `FAIL: GeminiImageProvider.generate() raised GeminiTimeoutError: google-genai interactions.create exceeded the per-request timeout of 90.0s without returning`. Re-run `py -3.11 tests/phase1/smoke_test_gemini_live.py` once the account is billing-enabled; no source change is expected to be required. Production readiness is not claimed while this is open. |

### Environment evidence

- Python 3.11.9; Pillow 13.0.0; google-genai 2.34.0 (`genai.__version__` and package metadata agree); pytest 9.2.0.
- Full suite results and verbatim outputs: `docs/phase1/test_execution_report_sdk2.md`.
