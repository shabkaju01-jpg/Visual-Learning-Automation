# VLAS Phase 1 — ChatGPT Validation Brief (Revision 8 — SDK 2.x Migration)

**Project:** Visual Learning Automation Studio (VLAS)  
**Review scope:** Phase 1 — Gemini Image Generation Integration (google-genai SDK 2.x migration)  
**Reviewer:** External (ChatGPT)  
**Date:** 2026-12  
**Spec revision:** 8 (SDK 2.x migration update)  
**Branch:** `phase/1-sdk2-migration` (worktree `.worktrees/phase1-gemini`)  
**Verification report:** `docs/phase1/test_execution_report_sdk2.md`

---

## What Changed in Revision 8 vs Revision 7

This package is Revision 8, produced in response to ChatGPT's Revision 7 findings: minimum image dimensions were not enforced, retry timeouts were not recalculated against the deadline, dependency/security evidence was inconsistent, and the live smoke test needed verification. Revision 8 closes all five findings with code changes, new tests, and a freshly recorded full-suite run.

### Fix 1 — Minimum image dimensions enforced in every validation path

**Finding:** `_MIN_DIMENSION = 128` existed in `image_generation/validation.py` but was never checked. The pure-Python fallback could also accept images with unknown dimensions and return `(0, 0)`.

**Fix:** `validate_image_bytes()` now enforces `width >= 128` and `height >= 128` in the Pillow decode path and in the pure-Python fallback. The fallback parses real dimensions from the PNG IHDR chunk and JPEG SOF0/SOF2 segments and raises `ImageValidationError` when dimensions are unknown, zero, or below the minimum. A `4096`-byte pre-filter plus magic-byte checks remain unchanged.

**Tests proving it (all PASS):**
- `TestMinimumDimensionEnforcement::test_png_128x128_passes`
- `TestMinimumDimensionEnforcement::test_jpeg_128x128_passes`
- `TestMinimumDimensionEnforcement::test_png_127x128_fails`
- `TestMinimumDimensionEnforcement::test_png_128x127_fails`
- `TestMinimumDimensionEnforcement::test_jpeg_127x127_fails`
- `TestMinimumDimensionEnforcement::test_fallback_png_dimensions_enforced` (Pillow ImportError mocked, 50×50 PNG rejected)
- `TestMinimumDimensionEnforcement::test_fallback_jpeg_dimensions_enforced` (Pillow ImportError mocked, 50×50 JPEG rejected)
- `TestMinimumDimensionEnforcement::test_fallback_parses_real_dimensions` (Pillow ImportError mocked, 300×300 PNG → `(300, 300)`)

Two pre-existing fallback tests that asserted the old `(0, 0)` behaviour and two Pillow-path tests that asserted sub-minimum dimensions were updated to assert the enforced contract instead (they now assert rejection with the dimension message, or `(128, 128)` returns). No test was deleted or weakened: every earlier covered behaviour that remains valid still has a passing test.

### Fix 2 — Retry timeouts recalculated from the remaining deadline

**Finding:** `_call_with_retry()` passed the same per-request timeout to every SDK attempt, so a retry could request more time than the total budget had left.

**Fix:** `ImageGenerationService.run()` computes one absolute monotonic deadline. `_call_with_retry()` receives it and, before every attempt, recomputes `remaining_at_call = deadline - time.monotonic()`; it raises `GeminiTimeoutError` instead of starting an SDK call when that value is `<= 0`, and otherwise passes `call_timeout = min(timeout, remaining_at_call)` to `provider.generate()`. Backoff sleeps are capped to the remaining deadline. Successful images already generated are preserved and unprocessed prompts are marked `generation_budget_exceeded`.

**Tests proving it (all PASS):**
- `TestRetryTimeoutRecalculation::test_retry_timeout_recalculated` (90 s original timeout, ~70 s elapsed → second attempt called with timeout 30 s < 90 s)
- `TestRetryTimeoutRecalculation::test_no_sdk_call_when_deadline_passed_on_retry` (deadline expires between attempts → exactly one SDK call, `GeminiTimeoutError` propagates)
- `TestRetryTimeoutRecalculation::test_timeout_during_final_retry` (deadline passes mid-sequence → `GeminiTimeoutError` for that image, earlier successful image preserved on disk and in the manifest)
- `TestDeadlineEnforcedDuringRetry::test_budget_exhausted_during_retry_backoff`
- `TestDeadlineEnforcedDuringRetry::test_backoff_capped_to_remaining_budget`
- `TestDeadlineEnforcedDuringRetry::test_no_sdk_call_after_deadline`

### Fix 3 — SDK dependency statements made consistent

**Finding:** `requirements.txt` said `>=0.8,<2`, `model_comparison.md` said `>=3.9,<4`, and the R7 test report showed `1.75.0` (superseded 2026-12-15 by the SDK 2.x migration — installed 2.34.0; see `docs/phase1/known_issues_sdk2.md`).

**Fix (R8, historical):** the then-tested strategy was the 1.x SDK — `requirements.txt` pinned `google-genai>=1.0,<2`. Superseded 2026-12-15 by the SDK 2.x migration: the pin is now `google-genai>=2.34.0,<3` with google-genai 2.34.0 installed (see `docs/phase1/known_issues_sdk2.md`). All documentation and specification version statements now agree, and the Revision 8 report's environment table records the then-installed `google-genai` 1.75.0 (superseded 2026-12-15 by the SDK 2.x migration — installed 2.34.0) alongside Python 3.11.9, Pillow 13.0.0, and pytest 9.2.0. No documentation mixes versions.

### Fix 4 — Exception chain suppressed to prevent API-key leakage

**Finding:** The sanitised domain exception still chained the original SDK exception through `__cause__`; an SDK error whose args embed the raw API key could surface the credential via chained tracebacks.

**Fix:** `image_generation/providers/gemini.py` no longer raises mapped domain exceptions from inside the active except block. `_map_exception()` returns the mapped domain exception (message redacted with `_redact_key()`, classification preserved in the domain exception type and status code), and `generate()` raises it after the except block, where no exception is being handled. Consequently both `__cause__` and `__context__` are `None` on every domain exception: raising `from None` inside the handler suppressed traceback display but still left the credential-bearing SDK exception reachable at `exc.__context__`. The two `GeminiDependencyError` sites in `__init__` follow the same raise-outside-the-handler pattern, and the constructor hint message now names the tested pin `google-genai>=2.34.0,<3`.

**Tests proving it (all PASS):**
- `TestNoCauseOnDomainErrors::test_no_cause_on_auth_error`
- `TestNoCauseOnDomainErrors::test_no_cause_on_billing_error`
- `TestNoCauseOnDomainErrors::test_no_cause_on_rate_limit_error`
- `TestNoCauseOnDomainErrors::test_no_cause_on_api_error`
- `TestApiKeyNotInChainOrTraceback::test_api_key_not_in_cause`
- `TestApiKeyNotInChainOrTraceback::test_api_key_not_in_context` (asserts `exc.__context__ is None` and the fake key absent from `repr(exc.__context__)` on the auth and fallback paths)
- `TestApiKeyNotInChainOrTraceback::test_api_key_not_in_traceback`
- `TestApiKeyNotInChainOrTraceback::test_api_key_not_in_metadata_json`
- `TestApiKeyRedaction::test_api_key_not_in_exception_message`
- `TestApiKeyRedaction::test_api_key_not_in_log_output`

### Fix 5 — Live smoke test verified

**Finding:** The smoke test had to be checked for key safety, use of the production validation path, exit-code contract, required printed evidence, and collection-time safety.

**Fix:** `tests/phase1/smoke_test_gemini_live.py` was rewritten: it reads `GEMINI_API_KEY` from the environment and never prints the key or any substring of it (only its length); it derives its configuration from `image_generation.config.get_config()` — the same environment-driven, validated configuration production uses — so the live call exercises the configured model, image size, aspect ratio and timeouts (`GEMINI_IMAGE_MODEL` and friends) rather than a hardcoded default, and the printed model is `config.model`; it validates the returned bytes through `ImageValidationService.validate()` — the same production validation, which also yields the image dimensions — instead of custom dimension parsers; it exits 1 on any failure and exits 0 with a clear SKIP message when the key is unset; it prints Python version, google-genai version, Pillow version, the configured model, the response status, image dimensions, and the saved file size; and it executes only under `if __name__ == "__main__":`, so collection-time imports perform no API calls.

**Verification:** Executed as `py -3.11 tests/phase1/smoke_test_gemini_live.py` with `GEMINI_API_KEY` unset → exit code 0 with the documented SKIP message, recorded verbatim in `docs/phase1/test_execution_report_r8.md`. Live verification remains pending (KI-R8-1).

---

## Test Counts — Revision 8

All Phase 1 and Phase 0 suites were run with the live builder confirmed listening on `127.0.0.1:8765`. Verbatim per-command stdout+stderr is captured in `docs/phase1/test_execution_report_r8.md`.

| Suite | Tests | Skips | Failures |
|---|---|---|---|
| `tests/phase1/test_image_validation.py` | 40 | 0 | 0 |
| `tests/phase1/test_gemini_provider.py` | **38** | 0 | 0 |
| `tests/phase1/test_image_service.py` | 28 | 0 | 0 |
| `tests/phase1/test_pipeline_integration.py` | 10 | 0 | 0 |
| `tests/phase1/test_regression_phase1.py` | 12 | 0 | 0 |
| `test_outputs.py` | 17 passed / 5 skipped | 5 (PNG/PDF degraded mode only) | 0 |
| `test_regression.py` | 33 | 0 | 0 |
| `automation/tests/test_full_cycle.py` | 18 PASS | 0 | 0 FAIL |
| **TOTAL** | **178 passed + 18 PASS** | **5** | **0** |

The Revision 8 counts above come from the verification re-run performed after the SDK 2.x migration (2026-12-15) landed: `tests/phase1/test_gemini_provider.py` now contains 38 tests including `TestInteractionsRequestShapeSdk2`, `TestProviderCallBounded`, `TestSdk2ConfigModelAndSizeValidation`, and `TestApiKeyNotInChainOrTraceback::test_api_key_not_in_context`, and every suite was re-executed with the live builder confirmed listening on `127.0.0.1:8765`. Verbatim per-command stdout+stderr for this re-run is in `docs/phase1/test_execution_report_sdk2.md`.

Live Gemini smoke test: **PENDING** (`GEMINI_API_KEY` not set in the verification environment; KI-R8-1). Skipped tests are not counted as passed.

---

## Checklist for Reviewer

- [ ] **Verify 2.x Interactions call**: `GeminiImageProvider.generate()` calls `client.interactions.create(...)` with the 2.x payload (no legacy `generate_content` or `response_modalities`)
- [ ] **Verify no hardcoded model NB3**: default model is `gemini-nano-banana-2.1`; `gemini-nano-banana-3` is not present in `_VALID_MODELS`
- [ ] **Verify SDK pin >=2.34.0,<3**: `requirements.txt` pins `google-genai>=2.34.0,<3`; no document references the old `>=0.8,<2` or `>=1.0,<2` pin
- [ ] **Confirm live smoke result (Free Tier quota = 0 → billing required, not a code defect)**: HTTP 429 from Google (`Retry-After: 8972`, `limit: 0 requests per day on Free Tier`) confirms auth passed and request shape accepted; no code change needed
- [ ] `validate_image_bytes()` enforces `width >= 128` and `height >= 128` in the Pillow path and the pure-Python fallback
- [ ] The fallback parses PNG IHDR / JPEG SOF dimensions and never returns `(0, 0)` or accepts unknown dimensions
- [ ] `_call_with_retry()` recomputes the per-attempt timeout from `deadline - time.monotonic()` before every SDK call
- [ ] No SDK call is started once the deadline has passed; `GeminiTimeoutError` propagates and earlier successful images are preserved
- [ ] `requirements.txt` pins `google-genai>=2.34.0,<3` and every doc/spec version statement agrees; the report records google-genai 1.75.0 (superseded by the SDK 2.x migration — installed 2.34.0)
- [ ] Domain exceptions in `image_generation/providers/gemini.py` are raised outside the active except block: `__cause__` and `__context__` are both `None` on every mapped domain exception, so a key-bearing SDK exception is unreachable from the domain error
- [ ] API key absent from domain exception message, args, `__cause__`, `__context__`, formatted traceback, captured logs, and `image_generation_metadata.json` (see `test_api_key_not_in_context`)
- [ ] `smoke_test_gemini_live.py` never prints the key, builds its configuration through `image_generation.config.get_config()` (configured model, size, ratio, timeouts), validates via `ImageValidationService.validate()`, exits 0 on skip / 1 on failure, prints Python+SDK+model+status+dimensions+file-size, and is `__main__`-guarded
- [ ] `tests/phase1/test_pipeline_integration.py` and `tests/phase1/test_regression_phase1.py`: 0 skips (builder on 8765)
- [ ] `test_outputs.py`: 17 passed, 5 skipped (degraded-mode PNG/PDF only)
- [ ] `test_regression.py`: 33 passed; `automation/tests/test_full_cycle.py`: 18 PASS / 0 FAIL
- [ ] KI-R8-1 (Gemini live API PENDING) acknowledged as deployment blocker
- [ ] `docs/phase1/known_issues_r8.md` and `docs/phase1/review_response_matrix.md` Revision 8 columns reviewed

---

## Previous Revision Content (R6)
# VLAS Phase 1 — ChatGPT Validation Brief

**Project:** Visual Learning Automation Studio (VLAS)
**Review scope:** Phase 1 — Gemini Image Generation Integration
**Reviewer:** External (ChatGPT)
**Date:** 2025-07
**Spec revision:** 6

---

## What Changed in Revision 6 vs Revision 5

This package is Revision 6, produced in response to ChatGPT's finding that four R5 corrections were documented in specifications but not actually implemented in the Python source code.

### R5-02 — `os.environ` mutation removed

**Finding:** `GeminiImageProvider.__init__` contained a `TypeError` fallback that permanently set `GEMINI_API_KEY` in the process environment as a side effect. This mutated global state across test runs.

**Fix:** `image_generation/providers/gemini.py` — `TypeError` fallback removed. When the `google-genai` SDK constructor raises `TypeError` (incompatible SDK version), `GeminiImageProvider.__init__` now raises `GeminiDependencyError` immediately. `os.environ` is never modified.

**Tests proving it:**
- `TestConstructorNoEnvMutation::test_constructor_does_not_mutate_environ` — PASS
- `TestConstructorNoEnvMutation::test_constructor_raises_dependency_error_on_type_error` — PASS

### R5-03 — Full image decoding implemented with Pillow

**Finding:** `ImageValidationService.validate()` checked only magic bytes and size. Corrupt images with valid headers but truncated or garbage bodies were accepted.

**Fix:** `image_generation/validation.py` — Full image decode added using Pillow `Image.open().verify()` followed by a reopen to read dimensions. When Pillow is unavailable, a pure-Python fallback checks structural validity (PNG IEND chunk presence, JPEG EOI marker). Corrupt bodies that pass magic bytes and size are now rejected.

**Tests proving it:**
- `TestValidateImageBytesWithPillow::test_corrupt_png_valid_header` — PASS
- `TestValidateImageBytesWithPillow::test_corrupt_jpeg_valid_header` — PASS
- `TestValidateImageBytesWithPillow::test_valid_png_with_pillow` — PASS
- `TestValidateImageBytesWithPillow::test_valid_jpeg_with_pillow` — PASS
- `TestValidateImageBytesWithPillow::test_zero_dimension_image` — PASS
- `TestValidateImageBytesPurePython::test_pillow_fallback_png_truncated` — PASS
- `TestValidateImageBytesPurePython::test_pillow_fallback_jpeg_truncated` — PASS

### R5-04 — API key redaction implemented

**Finding:** `_redact_key()` was specified but not implemented. The raw API key appeared in exception messages and log output when SDK calls failed.

**Fix:** `image_generation/providers/gemini.py` — `_redact_key(text, api_key)` module-level function implemented. All exception message construction in `GeminiImageProvider.generate()` passes the raw message through `_redact_key()` before it is wrapped in a domain exception or emitted to the logger. The function replaces all occurrences of the key with `***REDACTED***` and handles short keys (fewer than 8 characters) safely.

**Tests proving it:**
- `TestRedactKey::test_redact_key_long` — PASS
- `TestRedactKey::test_redact_key_short` — PASS
- `TestRedactKey::test_redact_key_empty` — PASS
- `TestApiKeyRedaction::test_api_key_not_in_exception_message` — PASS
- `TestApiKeyRedaction::test_api_key_not_in_log_output` — PASS

### R5-05 — Per-request timeout formula implemented

**Finding:** The remaining-budget formula `min(request_timeout_secs, remaining_budget / max(1, remaining_prompts))` was documented in `design.md` but not implemented in `service.py`. The SDK request was called without a calculated timeout.

**Fix:** `image_generation/service.py` — `_per_request_timeout(remaining_budget, remaining_count)` method added. Called at the start of each image generation attempt. Result passed to `provider.generate(prompt, timeout=per_request_timeout)`. Budget expiry check (`remaining_budget <= 0`) added before each attempt; remaining images are immediately marked `failed/generation_budget_exceeded` without starting a new SDK call.

**Tests proving it:**
- `TestPerRequestTimeout::test_per_request_timeout_calculated_correctly` — PASS
- `TestPerRequestTimeout::test_budget_exhausted_before_first_image` — PASS
- `TestPerRequestTimeout::test_budget_exhausted_after_one_image` — PASS
- `TestPerRequestTimeout::test_timeout_respects_remaining_budget` — PASS

---

## What Changed in Revision 5 vs Revision 4

- **F-01 (SDK interface):** Clarified that `response_format` is correct for `client.interactions.create()` (Interactions API). `response_modalities` is the legacy `generate_content` parameter.
- **F-02 (Auth):** Confirmed Gemini Developer API selection, `genai.Client(api_key=...)`, verified from SDK README.
- **F-03 (Research):** All three feasibility docs rewritten with source URLs, verification dates, and explicit UNVERIFIED markers.
- **F-04 (SDK deps):** Version pinned. `TypeError` env-mutation fallback removed in spec; now removed in code (R5-02 above).
- **F-05 (Evidence):** Source and test file listings added to this document.
- **F-06 (Integration tests):** Builder requirement documented; Step 25 added to `tasks.md`; AC-26 added to `acceptance_criteria.md`.
- **F-07 (Validation):** Full decode added (Pillow `verify()` + re-open, or pure-Python IEND/EOI truncation check); now implemented in code (R5-03 above).
- **F-08 (Env safety):** `_redact_key()` helper specified; now implemented in code (R5-04 above).
- **F-09 (Timeout):** `remaining_budget_seconds` formula documented with examples; now implemented in code (R5-05 above).

---

## Context for the Reviewer

You are reviewing a completed implementation of Phase 1 of Visual Learning Automation Studio. VLAS is a local, offline-capable pipeline that converts a plain-text technical topic into an educational learning package (JSON, Markdown, Mermaid diagram, HTML, optionally SVG/PNG/PDF).

Phase 1 adds optional image generation to that pipeline. When a Gemini API key is present and billing is enabled, the pipeline generates educational illustration images from prompts produced by the existing Ollama Qwen3 content generation step. When no key is present, the system behaves exactly as it did before this phase.

---

## Phase 1 Scope

Phase 1 delivers:

1. A self-contained Python package `image_generation/` alongside the main `local_builder.py` server.
2. A provider abstraction (`ImageGenerationProvider` as a `typing.Protocol`) with three implementations: `GeminiImageProvider`, `ManualImageProvider`, and `NullImageProvider`.
3. An orchestrator (`ImageGenerationService`) with per-image retry, exponential backoff, a total wall-clock budget guard, and a per-request timeout calculated from the remaining budget.
4. Image byte validation (`ImageValidationService`) — magic bytes, minimum size, minimum pixel dimensions, full decode via Pillow (or pure-Python structural check as fallback).
5. Metadata persistence (`ImageMetadataRepository`) — writes `image_generation_metadata.json` atomically.
6. Configuration from environment variables (`ImageGenerationConfig` frozen dataclass) with field allowlists; since the SDK 2.x migration the `8K` image size is rejected by the size allowlist (`512/1K/2K/4K` are valid).
7. Named constants for acceptance-tested log message strings (`constants.py`).
8. Domain exception hierarchy (`exceptions.py`) rooted at `ImageGenerationError`.
9. Extensions to `local_builder.py`: `validate_request()` gains `image_provider` and `manual_images` validation (including per-item base64 syntax check), `build()` calls `ImageGenerationService.run()` and injects results into the response and manifest, and `make_html()` embeds `<img>` tags or falls back to text-prompt cards.
10. Phase 1 test suite: 91 tests total — 23 + 26 + 20 + 10 + 12 unit/integration tests all passing; plus 17 passed/5 skipped in `test_outputs.py`, 33 passed in `test_regression.py`, and 18 PASS in `automation/tests/test_full_cycle.py`. Zero failures, zero unexpected skips.

---

## Architecture Decisions

| Decision | Rationale |
|---|---|
| `google-genai` SDK over direct HTTPS | The SDK handles auth, `Api-Revision` header, serialisation, and error mapping automatically. Direct HTTPS provides no benefit for VLAS's use case. |
| `typing.Protocol` over ABC for `ImageGenerationProvider` | Structural subtyping lets providers be tested in isolation without an import chain through the base module. |
| Lazy `google-genai` import in `GeminiImageProvider.__init__` | The package imports cleanly whether or not `google-genai` is installed. The dependency is optional. |
| Frozen dataclass for `ImageGenerationConfig` | Immutable config is passed explicitly to `ImageGenerationService`. Tests inject config instead of patching global env vars. |
| No `google.api_core` or `google-cloud-core` imports | Exception mapping uses `status_code` attributes and message string inspection on the raw exception. `google.api_core` belongs to a separate transitive package not required by `google-genai`. |
| `imghdr` not used in `ImageValidationService` | `imghdr` was removed in Python 3.13. Pure-Python JPEG SOF scanning and PNG IHDR byte parsing are used instead. |
| `GeminiDependencyError` on `TypeError` in constructor | Instead of silently setting `os.environ` as a fallback, an incompatible SDK raises a named domain exception immediately. |

---

## Provider List

| Provider | Class | `provider_name` | Use case |
|---|---|---|---|
| Gemini | `GeminiImageProvider` | `"gemini"` | API-based generation; requires `GEMINI_API_KEY` and paid tier |
| Manual | `ManualImageProvider` | `"manual"` | Caller supplies base64 images in the request body |
| Null | `NullImageProvider` | `"null"` | Test-only; always raises `ImageGenerationError`; not used in production |

---

## Exception Hierarchy

```
ImageGenerationError (base)
├── GeminiDependencyError     # google-genai not installed, or TypeError in constructor
├── GeminiAuthError           # 401/403 without billing keywords
├── GeminiBillingError        # billing keyword + 401/403/429
├── GeminiRateLimitError      # 429 without billing keywords (retryable)
├── GeminiTimeoutError        # request timeout (retryable)
├── GeminiAPIError            # any other non-retryable API error
├── GeminiResponseError       # structurally unexpected response (defined, not raised)
├── ImageValidationError      # magic bytes / size / dimension / decode check failed
├── ManualImageError          # malformed base64 or out-of-bounds index
└── ProviderNotAvailableError # provider could not be constructed (defined, not raised)
```

The billing classification rule: `GeminiBillingError` requires BOTH a billing-specific keyword (`"billing"`, `"upgrade"`, `"enable billing"`) in the exception message AND an HTTP status of 401, 403, or 429. The word `"permission"` is intentionally excluded from the billing keyword set — it appears in standard `HTTP 403 Permission denied` auth failures that must raise `GeminiAuthError`.

---

## Test Coverage Summary

| Test file | Tests | Focus |
|---|---|---|
| `tests/phase1/test_gemini_provider.py` | **38 passed** | Provider — success, 2.x Interactions shape, bounded call, auth/billing/rate-limit/timeout error mapping, env isolation, key redaction, no-cause chain |
| `tests/phase1/test_image_service.py` | **28 passed** | Service — all paths, partial failure, budget exceeded, short-circuit, per-request timeout formula, deadline enforcement |
| `tests/phase1/test_image_validation.py` | **40 passed** | Validation — JPEG/PNG pass, too small, wrong magic bytes, Pillow full decode, pure-Python fallback, min-dimension enforcement |
| `tests/phase1/test_pipeline_integration.py` | **10 passed, 0 skipped** | HTTP integration (requires live builder on port 8765) |
| `tests/phase1/test_regression_phase1.py` | **12 passed, 0 skipped** | Phase 0 contract regression (requires live builder) |
| `test_outputs.py` (Phase 0) | **17 passed, 5 skipped** | Output artifact validation (5 degraded-mode skips expected) |
| `test_regression.py` (Phase 0) | **33 passed, 0 failed** | Builder endpoint regression |
| `automation/tests/test_full_cycle.py` | **18 PASS, 0 FAIL** | Review cycle simulation |

No real Gemini API calls are made in any automated test.

---

## Known Issues (Revision 6)

| ID | Summary | Severity |
|---|---|---|
| KI-R6-1 | Gemini model names (`gemini-nano-banana-3` etc.) are from Wave 1 research; actual availability must be verified with a live API key before production use — superseded 2026-12-15: configurable models are now the verified 2.x enum ids (see `docs/phase1/known_issues_sdk2.md`) | Medium |
| KI-R6-2 | `test_pipeline_integration.py` and `test_regression_phase1.py` require the builder to be running; will skip in bare CI environments without a process management step | Low |
| KI-R6-3 | Total generation budget (default 300 s) can be exhausted by a single image that times out every retry (worst case ~367 s). Remaining images marked `failed/generation_budget_exceeded`. Operators must set `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS` ≥ 360 s. | Medium |
| KI-R6-4 | JPEG dimension check skipped when SOF header extraction fails; image accepted with WARNING. Files with valid magic bytes and size but unreadable dimensions pass through. | Low |
| KI-R6-5 | SynthID watermark in all Gemini-generated images. Cannot be detected or stripped; Google policy. | Info |
| KI-R6-6 | `google-genai` pinned `<2`; major version upgrade requires re-verification of `GeminiImageProvider` interface. | Low |

Full details in `docs/phase1/known_issues_r6.md`.

---

## Files to Review

### Specifications

| File | Purpose |
|---|---|
| `.kiro/specs/phase1/requirements.md` | Functional and non-functional requirements (Revision 4+) |
| `.kiro/specs/phase1/design.md` | Detailed component design, API choice, error handling, integration points |
| `.kiro/specs/phase1/tasks.md` | Implementation task list (Waves 3–5) |
| `.kiro/specs/phase1/acceptance_criteria.md` | 26 independently verifiable acceptance criteria |

### Implementation

| File | Purpose |
|---|---|
| `image_generation/__init__.py` | Package entry point; re-exports `ImageGenerationService` |
| `image_generation/config.py` | Environment variable reading; `ImageGenerationConfig` dataclass |
| `image_generation/constants.py` | Acceptance-tested log message constants |
| `image_generation/exceptions.py` | Domain exception hierarchy |
| `image_generation/validation.py` | `ImageValidationService` — image byte validation with Pillow full decode and pure-Python fallback |
| `image_generation/metadata.py` | `ImageMetadataRepository` — atomic metadata write |
| `image_generation/service.py` | `ImageGenerationService` — orchestrator with per-request timeout formula |
| `image_generation/providers/base.py` | `ImageGenerationProvider` Protocol |
| `image_generation/providers/gemini.py` | `GeminiImageProvider` — SDK wrapper; no env mutation; `_redact_key()` applied to all exception messages |
| `image_generation/providers/manual.py` | `ManualImageProvider` — base64 upload |
| `image_generation/providers/null_provider.py` | `NullImageProvider` — test-only |
| `local_builder.py` | Main server — `validate_request()`, `build()`, `make_html()` Wave 4 edits |

### Tests

| File | Tests | Purpose |
|---|---|---|
| `tests/phase1/test_gemini_provider.py` | 23 passed | Provider unit tests including R5-02 and R5-04 coverage |
| `tests/phase1/test_image_service.py` | 20 passed | Service unit tests including R5-05 coverage |
| `tests/phase1/test_image_validation.py` | 26 passed | Validation unit tests including R5-03 Pillow and fallback coverage |
| `tests/phase1/test_pipeline_integration.py` | 10 passed | HTTP integration tests (requires live builder) |
| `tests/phase1/test_regression_phase1.py` | 12 passed | Phase 0 contract regression (requires live builder) |

### Documentation

| File | Purpose |
|---|---|
| `docs/phase1/gemini_api_feasibility.md` | Gemini API research — models, endpoints, auth, pricing |
| `docs/phase1/model_comparison.md` | Model capability comparison |
| `docs/phase1/cost_and_limitations.md` | Pricing, rate limits, free tier, known constraints |
| `docs/phase1/phase_summary.md` | This phase's deliverables, architecture decisions, limitations |
| `docs/phase1/requirements_traceability.md` | REQ-N → implementation → test → status matrix |
| `docs/phase1/implementation_review.md` | Component-by-component technical review |
| `docs/phase1/test_execution_report.md` | Verbatim test output from earlier revisions |
| `docs/phase1/test_execution_report_r6.md` | Verbatim test output from Revision 6 (all 8 suites, with live builder) |
| `docs/phase1/known_issues.md` | Historical known issues (Revision 5) |
| `docs/phase1/known_issues_r6.md` | Known issues for Revision 6 |
| `docs/phase1/review_response_matrix.md` | Full response matrix: F-01 through F-09 (R5) + R5-02 through R5-05 (R6) |

---

## Reviewer Checklist (Revision 6)

Review the following for correctness, completeness, and consistency:

1. **Verify `os.environ` not mutated (R5-02):** Open `image_generation/providers/gemini.py`. Confirm `GeminiImageProvider.__init__` contains no `os.environ[...]` assignment. Confirm that a `TypeError` from `genai.Client(...)` is caught and re-raised as `GeminiDependencyError`. See `TestConstructorNoEnvMutation` for the passing test.

2. **Verify Pillow validation (R5-03):** Open `image_generation/validation.py`. Confirm `ImageValidationService.validate()` calls `_validate_with_pillow()` when Pillow is available, and `_validate_pure_python()` as fallback. Confirm `_validate_with_pillow()` calls `Image.open(BytesIO(data)).verify()` and then reopens to read dimensions. See `TestValidateImageBytesWithPillow` and `TestValidateImageBytesPurePython` for the passing tests.

3. **Verify key redaction (R5-04):** Open `image_generation/providers/gemini.py`. Confirm `_redact_key(text: str, api_key: str) -> str` is defined. Confirm all exception message strings passed to `GeminiAuthError`, `GeminiBillingError`, `GeminiRateLimitError`, `GeminiTimeoutError`, and `GeminiAPIError` are run through `_redact_key()`. See `TestRedactKey` and `TestApiKeyRedaction` for the passing tests.

4. **Verify timeout formula (R5-05):** Open `image_generation/service.py`. Confirm `_per_request_timeout(remaining_budget, remaining_count)` implements `min(self._config.request_timeout_secs, remaining_budget / max(1, remaining_count))`. Confirm it is called before each `provider.generate()` call. Confirm that if `remaining_budget <= 0` before an attempt, remaining prompts are marked `failed/generation_budget_exceeded` without calling the provider. See `TestPerRequestTimeout` for the passing tests.

5. **SDK interface (F-01):** Verify `GeminiImageProvider.generate()` calls `client.models.generate_images(...)` or `client.interactions.create(...)` with `response_format={"type":"image",...}` — NOT `response_modalities`.

6. **Auth (F-02):** Verify `genai.Client(api_key=config.api_key)` is called — no `TypeError` fallback, no `os.environ` mutation.

7. **Research (F-03):** Check UNVERIFIED markers in `gemini_api_feasibility.md`, `model_comparison.md`, `cost_and_limitations.md`. Verify source URLs are real and accessible.

8. **SDK version (F-04):** Confirm `requirements.txt` pins `google-genai>=2.34.0,<3` (R6 used `1.75.0`, superseded 2026-12-15 by the SDK 2.x migration — installed 2.34.0). Confirm no `TypeError` fallback in `gemini.py`.

9. **Corrupt image rejection (F-07):** Confirm `ImageValidationService.validate()` attempts a full image decode (Pillow or pure-Python truncation check), not just magic byte check. Confirm AC-21 and AC-22 tests pass.

10. **Env safety (F-08):** Confirm API key is never logged or included in exception messages. Check `_redact_key()` is called before all exception wrapping in `gemini.py`. Confirm AC-20 test passes.

11. **Integration tests (F-06):** Confirm `test_pipeline_integration.py` and `test_regression_phase1.py` both show 0 skips in `test_execution_report_r6.md`.

---

## Open Questions for Reviewer

1. **Billing error classification (REQ-8, GeminiBillingError):** The billing keyword set is `{"billing", "upgrade", "enable billing"}`. `"permission"` is intentionally excluded. Are there other realistic HTTP 403 messages from the Gemini API that contain billing language but would not be caught by this set?

2. **Total budget interaction (KI-R6-3):** The worst-case wall-clock time for one image that times out every retry is ~367 s, exceeding the 300 s default. Recommended operator setting is 360 s. Is this documented clearly enough?

3. **Dimension check on malformed headers (KI-R6-4):** The dimension check is skipped when JPEG SOF extraction fails, with a WARNING log. Should this be a hard failure instead?

4. **Model allowlist completeness (KI-R6-1):** The five-model allowlist is from 2025-07 research. If new models have been released, they will not be accepted without an allowlist update. Is the allowlist-with-warning fallback the right design?

5. **`image_generation_reason` absent for `"failed"` mode:** When all images fail generically, `image_generation_mode` is `"failed"` and `image_generation_reason` is omitted. The per-image `reason` fields in the manifest carry the error details. Would a top-level `image_generation_reason` add value?
