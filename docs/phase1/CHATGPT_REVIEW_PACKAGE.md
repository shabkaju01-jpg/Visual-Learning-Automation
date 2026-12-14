# VLAS Phase 1 � ChatGPT Validation Brief (Revision 7)

**Project:** Visual Learning Automation Studio (VLAS)
**Review scope:** Phase 1 � Gemini Image Generation Integration
**Reviewer:** External (ChatGPT)
**Date:** 2025-07
**Spec revision:** 7

---

## What Changed in Revision 7 vs Revision 6

This package is Revision 7, produced in response to ChatGPT's Revision 6 finding that production image validation was not connected to the full Pillow decode path, budget configuration was duplicated, retry backoff was unbounded, and test fixtures were synthetic (not genuinely decodable by Pillow).

### Fix 1 � ImageValidationService.validate() connected to full Pillow decode

**Finding:** alidate() used magic bytes + dimension extraction only. alidate_image_bytes() with Pillow was present but not called by the production path.

**Fix:** image_generation/validation.py � ImageValidationService.validate() now delegates to alidate_image_bytes(data, min_bytes=_MIN_SIZE_BYTES). Also added img2.load() to force full pixel decode (Pillow erify() alone does not catch truncated JPEGs).

**Tests proving it:**
- TestPillowGeneratedFixtures::test_corrupt_png_raises_validation_error � PASS
- TestPillowGeneratedFixtures::test_truncated_jpeg_raises_validation_error � PASS
- TestPillowGeneratedFixtures::test_valid_png_fixture_passes_validation � PASS
- TestPillowGeneratedFixtures::test_valid_jpeg_fixture_passes_validation � PASS

### Fix 2 � Budget configuration consolidated

**Finding:** config.py had both udget_secs/VLAS_IMAGE_BUDGET_SECONDS and 	otal_timeout_secs/GEMINI_IMAGE_TOTAL_TIMEOUT_SECS with different defaults (240 vs 300).

**Fix:** image_generation/config.py � udget_secs field and VLAS_IMAGE_BUDGET_SECONDS env-var block removed. _DEFAULT_TOTAL_TIMEOUT_SECS reduced to 240 (leaves 60s headroom within a 300s build budget). Single env var: GEMINI_IMAGE_TOTAL_TIMEOUT_SECS.

**Tests proving it:**
- TestTotalTimeoutEnvVar::test_total_timeout_env_var_controls_deadline � PASS
- TestTotalTimeoutEnvVar::test_total_timeout_default_is_240 � PASS

### Fix 3 � Deadline enforced across retry backoff

**Finding:** _call_with_retry() slept the full backoff (up to 60s) without checking how much time remained in the budget.

**Fix:** image_generation/service.py � _call_with_retry() now accepts the absolute monotonic deadline, checks it before sleeping (emaining = deadline - time.monotonic()), caps sleep to min(sleep_secs, remaining), and raises GeminiTimeoutError if the deadline has already passed.

**Tests proving it:**
- TestDeadlineEnforcedDuringRetry::test_budget_exhausted_during_retry_backoff � PASS
- TestDeadlineEnforcedDuringRetry::test_backoff_capped_to_remaining_budget � PASS
- TestDeadlineEnforcedDuringRetry::test_no_sdk_call_after_deadline � PASS

### Fix 4 � Genuine Pillow fixtures replace synthetic byte arrays

**Finding:** _make_png() and _make_jpeg() helpers in test files produced synthetic byte arrays that passed old magic-bytes validation but failed Pillow full decode.

**Fix:** Replaced in 	est_image_validation.py, 	est_image_service.py, and 	est_pipeline_integration.py with Pillow-generated real images (300�300 PNG; 300�300 gradient JPEG). Added TestPillowGeneratedFixtures class with corrupt/truncated fixture tests.

---

## Test Counts � Revision 7

| Suite | Tests | Skips | Failures |
|---|---|---|---|
| 	est_image_validation.py | 32 | 0 | 0 |
| 	est_gemini_provider.py | 23 | 0 | 0 |
| 	est_image_service.py | 25 | 0 | 0 |
| 	est_pipeline_integration.py | 10 | 0 | 0 |
| 	est_regression_phase1.py | 12 | 0 | 0 |
| 	est_outputs.py | 22 | 5 | 0 |
| 	est_regression.py | 33 | 0 | 0 |
| utomation/tests/test_full_cycle.py | 18 | 0 | 0 |
| **TOTAL** | **175** | **5** | **0** |

---

## Checklist for Reviewer

- [ ] ImageValidationService.validate() calls alidate_image_bytes() (not custom magic-byte path)
- [ ] Pillow load() called after erify() to catch truncated JPEGs
- [ ] udget_secs / VLAS_IMAGE_BUDGET_SECONDS absent from config.py
- [ ] GEMINI_IMAGE_TOTAL_TIMEOUT_SECS default is 240 (not 300)
- [ ] _call_with_retry() caps backoff sleep to remaining deadline
- [ ] _call_with_retry() raises GeminiTimeoutError if deadline passed before sleep
- [ ] All test fixtures use Pillow-generated real images
- [ ] 	est_pipeline_integration.py: 0 skips (requires builder on 8765)
- [ ] 	est_regression_phase1.py: 0 skips (requires builder on 8765)
- [ ] 	est_regression.py: 33 passed
- [ ] utomation/tests/test_full_cycle.py: 18 PASS
- [ ] KI-R7-1 (Gemini live API PENDING) acknowledged as deployment blocker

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
6. Configuration from environment variables (`ImageGenerationConfig` frozen dataclass) with field allowlists and 8K/model cross-validation.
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
| `tests/phase1/test_gemini_provider.py` | **23 passed** | Provider — success, auth/billing/rate-limit/timeout error mapping, env isolation, key redaction |
| `tests/phase1/test_image_service.py` | **20 passed** | Service — all paths, partial failure, budget exceeded, short-circuit, per-request timeout formula |
| `tests/phase1/test_image_validation.py` | **26 passed** | Validation — JPEG/PNG pass, too small, wrong magic bytes, Pillow full decode, pure-Python fallback |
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
| KI-R6-1 | Gemini model names (`gemini-nano-banana-3` etc.) are from Wave 1 research; actual availability must be verified with a live API key before production use | Medium |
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

8. **SDK version (F-04):** Confirm `requirements.txt` pins `google-genai>=1.0,<2` (R6 uses `1.75.0`). Confirm no `TypeError` fallback in `gemini.py`.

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
