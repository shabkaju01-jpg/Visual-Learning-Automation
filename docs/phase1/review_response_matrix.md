# Phase 1 — Review Response Matrix

**Review:** ChatGPT Revision 4 → Revision 5  
**Date:** 2025-07-15  

---

| Finding | Description | Files changed | Resolution summary | Status |
|---|---|---|---|---|
| F-01 | SDK request interface: reviewer recommended `response_modalities` over `response_format` | `design.md`, `acceptance_criteria.md` | Official docs (verified 2025-07-15) confirm `response_format={"type":"image",...}` is the correct parameter for `client.interactions.create()`. `response_modalities=["IMAGE"]` applies only to the legacy `generate_content` path. VLAS uses the Interactions API. F-01 clarification note added to `design.md`. AC-19 updated to verify `response_format` is used (not `response_modalities`). | RESOLVED |
| F-02 | API authentication ambiguity: unclear whether Gemini Developer API or Vertex AI, auth method unconfirmed | `gemini_api_feasibility.md` | Explicitly selected Gemini Developer API. Auth confirmed: `x-goog-api-key` header (REST) and `genai.Client(api_key=...)` (SDK). `api_key` kwarg confirmed from SDK README (version 3.9.0). `GEMINI_API_KEY` or `GOOGLE_API_KEY` env var also read automatically. | RESOLVED |
| F-03 | Feasibility research stale/unverified: model IDs, pricing, rate limits not from official sources with verification dates | `gemini_api_feasibility.md`, `model_comparison.md`, `cost_and_limitations.md` | All three documents completely rewritten. Source URLs and verification date (2025-07-15) added to every claim. UNVERIFIED markers added to 6 specific claim categories where the data was not in the fetched page sections (primarily NB3 per-token pricing and rate limits for non-NB3 Nano Banana models). Model IDs, lifecycle status, Interactions API endpoint, NB3 rate limits (Tier 1–3), spend-based limits, tier qualification, and Nano Banana Pro pricing confirmed. | RESOLVED |
| F-04 | SDK dependency management: no pinned version, unnecessary `TypeError`/`os.environ` fallback | `design.md`, `requirements.md`, `tasks.md` | SDK pinned to `google-genai>=2.34.0,<3` (SDK 2.x migration 2026-12-15; 2.34.0 is the newest stable 2.x release, source: pypi.org). `TypeError` fallback and `os.environ["GEMINI_API_KEY"]` mutation removed — `api_key` kwarg confirmed to work. REQ-NF-6 added to `requirements.md`. Dependency section in `tasks.md` updated with pinned version and install command. Step 7 updated to remove fallback. | RESOLVED |
| F-05 | Implementation evidence: review package contained only docs, not actual source/test files | `docs/phase1/CHATGPT_REVIEW_PACKAGE.md` | Added "Implementation Source Files" section listing all 12 `.py` files under `image_generation/` with sizes. Added "Test Files" section listing all test files with test counts and skip reasons. Added note that Revision 5 zip includes actual source and test files. | RESOLVED |
| F-06 | Integration testing: 22 skipped tests require live builder; builder not run before submission | `docs/phase1/CHATGPT_REVIEW_PACKAGE.md`, `acceptance_criteria.md`, `tasks.md` | AC-26 added: requires live builder on port 8765, zero skips, zero failures before PR merge. Step 25 added to `tasks.md` with explicit builder start and verification commands. CHATGPT_REVIEW_PACKAGE.md updated with skip-reason note and integration-test requirement. | RESOLVED |
| F-07 | Image validation: only magic bytes checked; corrupt-but-valid-header images not rejected | `design.md`, `acceptance_criteria.md` | `ImageValidationService` section in `design.md` rewritten: (1) Pillow-based full decode (`Image.open().verify()` + re-open) when available; (2) pure-Python IEND/EOI truncation detection when Pillow absent; (3) explicit accepted/rejected cases including corrupt-body images. AC-21 (corrupt PNG, no IEND) and AC-22 (corrupt JPEG, no EOI) added. Minimum size checks clarified (1024 bytes pre-filter, 4096 final). | RESOLVED |
| F-08 | Environment safety: API key could appear in SDK exception messages, logs, or manifest entries | `design.md`, `acceptance_criteria.md` | "Environment safety (finding F-08)" subsection added to `GeminiImageProvider` section in `design.md`. Specifies: (1) key must never appear in logs/exceptions/reports; (2) `_redact_key(text, api_key)` helper for sanitising SDK exception messages; (3) construction error redaction pattern. REQ-NF-7 added to `requirements.md`. AC-20 added: test verifies key string absent from all exceptions, logs, and manifest after a failed generation. | RESOLVED |
| F-09 | Timeout architecture: no per-request remaining-budget formula; total budget interaction unclear | `design.md`, `acceptance_criteria.md` | "Total budget guard (finding F-09)" subsection replaces the old budget guard section in `design.md`. Documents: (1) `VLAS_BUILD_TIMEOUT_SECONDS` = `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS`; (2) `remaining_budget_seconds` = `total_timeout_secs - elapsed`; (3) per-request timeout formula `min(request_timeout_secs, remaining_budget / max(1, remaining_prompts))`; (4) budget ≤ 0 → immediate mark-remaining-as-failed; (5) two worked examples (normal case and budget-constraint case). AC-23 (budget before first image), AC-24 (budget mid-sequence), AC-25 (per-image timeout formula) added. | RESOLVED |

---

## Revision 6 — R5 Implementation Corrections

**Review:** ChatGPT Revision 5 implementation findings R5-02 through R5-05  
**Date:** 2025-07  
**Branch:** `phase/1-gemini-integration`  
**Commit range:** R5 baseline → 5cc968e

ChatGPT's Revision 5 review identified that four corrections documented in R5 were described in specifications but not actually implemented in the Python source code. Revision 6 corrects each one with verified code and passing tests.

| Finding | Description | File changed | Function / class | Test proving it | Test result | Status |
|---|---|---|---|---|---|---|
| R5-02 | `os.environ` permanently mutated by `TypeError` fallback in `GeminiImageProvider.__init__`; `os.environ["GEMINI_API_KEY"]` set as side effect | `image_generation/providers/gemini.py` | `GeminiImageProvider.__init__` | `TestConstructorNoEnvMutation::test_constructor_does_not_mutate_environ`, `TestConstructorNoEnvMutation::test_constructor_raises_dependency_error_on_type_error` | **23 passed** (`test_gemini_provider.py`) | **RESOLVED** |
| R5-03 | Image validation used only magic bytes and size; corrupt-but-valid-header images not rejected; Pillow not used | `image_generation/validation.py` | `ImageValidationService.validate`, `_validate_with_pillow`, `_validate_pure_python` | `TestValidateImageBytesWithPillow::test_corrupt_jpeg_valid_header`, `TestValidateImageBytesWithPillow::test_corrupt_png_valid_header`, `TestValidateImageBytesWithPillow::test_valid_png_with_pillow`, `TestValidateImageBytesWithPillow::test_valid_jpeg_with_pillow`, `TestValidateImageBytesPurePython::test_pillow_fallback_png_truncated`, `TestValidateImageBytesPurePython::test_pillow_fallback_jpeg_truncated` | **26 passed** (`test_image_validation.py`) | **RESOLVED** |
| R5-04 | API key appeared in exception messages and logs; `_redact_key()` not implemented | `image_generation/providers/gemini.py` | `_redact_key`, `GeminiImageProvider.generate` | `TestRedactKey::test_redact_key_long`, `TestRedactKey::test_redact_key_short`, `TestRedactKey::test_redact_key_empty`, `TestApiKeyRedaction::test_api_key_not_in_exception_message`, `TestApiKeyRedaction::test_api_key_not_in_log_output` | **23 passed** (`test_gemini_provider.py`) | **RESOLVED** |
| R5-05 | Per-request timeout formula `min(request_timeout_secs, remaining_budget / max(1, remaining_prompts))` not implemented; SDK request did not receive calculated timeout | `image_generation/service.py` | `ImageGenerationService.run`, `ImageGenerationService._per_request_timeout` | `TestPerRequestTimeout::test_per_request_timeout_calculated_correctly`, `TestPerRequestTimeout::test_budget_exhausted_before_first_image`, `TestPerRequestTimeout::test_budget_exhausted_after_one_image`, `TestPerRequestTimeout::test_timeout_respects_remaining_budget` | **20 passed** (`test_image_service.py`) | **RESOLVED** |

---

## UNVERIFIED Claims Summary

The following claims from the feasibility research could not be directly confirmed from official documentation fetched during the 2025-07-15 session. They should be re-verified before production deployment:

| Claim | Research file | Where to verify |
|---|---|---|
| Nano Banana 3 output image token rate (~$30/1M) | `gemini_api_feasibility.md` §11, `cost_and_limitations.md` | `https://aistudio.google.com/docs/pricing` — Nano Banana 3 section |
| Nano Banana 3 input token rate (~$1.50/1M) | `gemini_api_feasibility.md` §11 | `https://aistudio.google.com/docs/pricing` |
| Nano Banana 3 per-image costs (1K ~$0.034, 2K ~$0.050, 4K ~$0.113, 8K ~$0.340) | `cost_and_limitations.md` | `https://aistudio.google.com/docs/pricing` |
| Rate limits for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, `gemini-3-pro-image` | `model_comparison.md`, `cost_and_limitations.md` | `https://aistudio.google.com/docs/rate-limits` |
| Per-image pricing for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image` | `model_comparison.md`, `cost_and_limitations.md` | `https://aistudio.google.com/docs/pricing` |
| `gemini-2.5-flash-image` current pricing (~$0.039/image) | `model_comparison.md`, `cost_and_limitations.md` | `https://aistudio.google.com/docs/pricing` |
| Exact pixel dimensions for non-square aspect ratios at each `image_size` tier | `gemini_api_feasibility.md` §9 | `https://aistudio.google.com/docs/image-generation` |
| Complete list of 180+ supported countries | `cost_and_limitations.md` | `https://aistudio.google.com/docs/available-regions` |


---

## Revision 7 � R6 Final Corrections

**Review:** ChatGPT Revision 6 implementation findings  
**Date:** 2025-07  
**Branch:** phase/1-gemini-integration

| Finding | Description | File changed | Function / class | Test name | Test result | Status |
|---|---|---|---|---|---|---|
| Fix-1 | ImageValidationService.validate() not connected to alidate_image_bytes(); Pillow decode not invoked on production path | image_generation/validation.py | ImageValidationService.validate | TestPillowGeneratedFixtures::test_corrupt_png_raises_validation_error, TestPillowGeneratedFixtures::test_truncated_jpeg_raises_validation_error, TestPillowGeneratedFixtures::test_valid_png_fixture_passes_validation, TestPillowGeneratedFixtures::test_valid_jpeg_fixture_passes_validation | **32 passed** (	est_image_validation.py) | **RESOLVED** |
| Fix-2 | udget_secs / VLAS_IMAGE_BUDGET_SECONDS duplicate config alongside 	otal_timeout_secs; default was 300 (too close to 300s build budget) | image_generation/config.py | ImageGenerationConfig, _load_config | TestTotalTimeoutEnvVar::test_total_timeout_env_var_controls_deadline, TestTotalTimeoutEnvVar::test_total_timeout_default_is_240 | **25 passed** (	est_image_service.py) | **RESOLVED** |
| Fix-3 | Retry backoff sleep not bounded by deadline; combined retries and sleep could exceed total budget | image_generation/service.py | ImageGenerationService._call_with_retry | TestDeadlineEnforcedDuringRetry::test_budget_exhausted_during_retry_backoff, TestDeadlineEnforcedDuringRetry::test_backoff_capped_to_remaining_budget, TestDeadlineEnforcedDuringRetry::test_no_sdk_call_after_deadline | **25 passed** (	est_image_service.py) | **RESOLVED** |
| Fix-4 | Synthetic JPEG/PNG test fixtures fail Pillow decode; 	est_valid_jpeg_with_pillow failing with real Pillow | 	ests/phase1/test_image_validation.py, 	ests/phase1/test_image_service.py, 	ests/phase1/test_pipeline_integration.py | _make_png, _make_jpeg, _make_valid_jpeg, _make_valid_png | TestPillowGeneratedFixtures::* (6 tests), TestManualImageProvider::test_manual_service_run_produces_manual_mode, TestPipelineIntegration::test_manual_valid_png_produces_illustration_images | **32+25+10 passed** | **RESOLVED** |
| Wave-5 | Gemini API live verification undocumented; no procedure to verify model availability | docs/phase1/gemini_api_feasibility.md, docs/phase1/model_comparison.md | — | — (documented as KI-R7-1 deployment blocker) | Live verification PENDING | **DOCUMENTED** |

---

## Revision 8 — Final Defect Corrections

**Review:** ChatGPT Revision 7 implementation findings  
**Date:** 2025-12  
**Branch:** `phase/1-gemini-integration` (worktree `.worktrees/phase1-gemini`)  
**Verification report:** `docs/phase1/test_execution_report_r8.md`

| Finding | Description | File changed | Function / class | Test name | Test result | Status |
|---|---|---|---|---|---|---|
| Fix-1 | `_MIN_DIMENSION = 128` existed but was not enforced; fallback could accept unknown dimensions and return `(0, 0)` | `image_generation/validation.py` | `validate_image_bytes`, `_extract_png_dimensions`, `_extract_jpeg_dimensions` | `TestMinimumDimensionEnforcement::test_png_128x128_passes`, `TestMinimumDimensionEnforcement::test_jpeg_128x128_passes`, `TestMinimumDimensionEnforcement::test_png_127x128_fails`, `TestMinimumDimensionEnforcement::test_png_128x127_fails`, `TestMinimumDimensionEnforcement::test_jpeg_127x127_fails`, `TestMinimumDimensionEnforcement::test_fallback_png_dimensions_enforced`, `TestMinimumDimensionEnforcement::test_fallback_jpeg_dimensions_enforced`, `TestMinimumDimensionEnforcement::test_fallback_parses_real_dimensions`, `TestValidateImageBytesPurePython::test_pillow_fallback_png_with_iend_requires_dimensions`, `TestValidateImageBytesPurePython::test_pillow_fallback_jpeg_with_eoi_requires_dimensions`, `TestValidateImageBytesWithPillow::test_valid_png_with_pillow`, `TestValidateImageBytesWithPillow::test_valid_jpeg_with_pillow` | **40 passed** (`test_image_validation.py`, 0 failed, 0 skipped) | **RESOLVED** |
| Fix-2 | `_call_with_retry()` reused the original per-request timeout for every retry; a retry could exceed the remaining deadline | `image_generation/service.py` | `ImageGenerationService._call_with_retry` | `TestRetryTimeoutRecalculation::test_retry_timeout_recalculated`, `TestRetryTimeoutRecalculation::test_no_sdk_call_when_deadline_passed_on_retry`, `TestRetryTimeoutRecalculation::test_timeout_during_final_retry`, `TestDeadlineEnforcedDuringRetry::test_budget_exhausted_during_retry_backoff`, `TestDeadlineEnforcedDuringRetry::test_backoff_capped_to_remaining_budget`, `TestDeadlineEnforcedDuringRetry::test_no_sdk_call_after_deadline` | **28 passed** (`test_image_service.py`, 0 failed, 0 skipped) | **RESOLVED** |
| Fix-3 | Conflicting SDK requirements across `requirements.txt` (`>=0.8,<2`), `model_comparison.md` (`>=3.9,<4`), and the R7 test report (`1.75.0`) | `requirements.txt`, `docs/phase1/model_comparison.md`, `docs/phase1/gemini_api_feasibility.md`, `.kiro/specs/phase1/design.md`, `.kiro/specs/phase1/requirements.md`, `.kiro/specs/phase1/tasks.md`, `docs/phase1/CHATGPT_REVIEW_PACKAGE.md`, `docs/phase1/review_response_matrix.md`, `docs/phase1/known_issues_r6.md` | `requirements.txt` pin; documentation version statements | Environment evidence in `docs/phase1/test_execution_report_r8.md` — google-genai **1.75.0** (superseded 2026-12-15 by the SDK 2.x migration: installed 2.34.0, pin `google-genai>=2.34.0,<3`; see `known_issues_sdk2.md`) | **0 failures across all suites**; version evidence recorded in the r8 report environment table | **RESOLVED** |
| Fix-4 | Sanitised domain exceptions retained the original SDK exception through `__cause__` (and, after `from None`, through `__context__`), so a key-bearing SDK error could leak credentials via the exception chain | `image_generation/providers/gemini.py` | `GeminiImageProvider._map_exception` returns the mapped domain exception; `generate()` and `__init__` raise it outside the active except block, so `__cause__` and `__context__` are both `None` | `TestNoCauseOnDomainErrors::test_no_cause_on_auth_error`, `TestNoCauseOnDomainErrors::test_no_cause_on_billing_error`, `TestNoCauseOnDomainErrors::test_no_cause_on_rate_limit_error`, `TestNoCauseOnDomainErrors::test_no_cause_on_api_error`, `TestApiKeyNotInChainOrTraceback::test_api_key_not_in_cause`, `TestApiKeyNotInChainOrTraceback::test_api_key_not_in_context`, `TestApiKeyNotInChainOrTraceback::test_api_key_not_in_traceback`, `TestApiKeyNotInChainOrTraceback::test_api_key_not_in_metadata_json`, `TestApiKeyRedaction::test_api_key_not_in_exception_message`, `TestApiKeyRedaction::test_api_key_not_in_log_output` | **31 passed** (`test_gemini_provider.py`, 0 failed, 0 skipped) | **RESOLVED** |
| Fix-5 | Live smoke test needed verification: no key exposure, validation through `ImageValidationService.validate()` (not custom checks), exit-code contract, required printed evidence, no execution at collection time | `tests/phase1/smoke_test_gemini_live.py` | `run_smoke_test` (guarded by `if __name__ == "__main__":`; configuration derived from `image_generation.config.get_config()`) | Executed as `py -3.11 tests/phase1/smoke_test_gemini_live.py` with `GEMINI_API_KEY` unset → exit code 0 with the documented SKIP message; verbatim output recorded in `docs/phase1/test_execution_report_r8.md` | **Live verification PENDING** (KI-R8-1); skip path verified | **VERIFIED (skip path)** |

### Revision 8 review corrections (ChatGPT findings on commit 4b35edc)

| Finding | Description | File changed | Correction | Verification | Status |
|---|---|---|---|---|---|
| B1 (high) | `raise ... from None` left the SDK exception reachable through `__context__`; the Wave-5 `__context__` test was absent | `image_generation/providers/gemini.py`, `tests/phase1/test_gemini_provider.py` | `_map_exception` now returns the mapped domain exception and `generate()` raises it outside the except block, where no exception is being handled, so `__context__` is `None`; `__init__` dependency errors follow the same pattern; added `TestApiKeyNotInChainOrTraceback::test_api_key_not_in_context` (auth and fallback paths); the four `test_no_cause_on_*` tests now also assert `__context__ is None` | `test_gemini_provider.py` — **31 passed**, 0 failed, 0 skipped (verbatim output in `docs/phase1/test_execution_report_r8.md`) | **RESOLVED** |
| B2 (medium) | Smoke test hardcoded `model="gemini-nano-banana-3"` and inline timeouts instead of the configured model | `tests/phase1/smoke_test_gemini_live.py` | Configuration now derived from `image_generation.config.get_config()`, which reads `GEMINI_API_KEY`, `GEMINI_IMAGE_MODEL`, size, ratio and timeouts with production validation; the skip check on `GEMINI_API_KEY` stays before construction; the printed model is `config.model` | Skip path re-executed — exit 0 with the SKIP message, verbatim output recorded in the r8 report | **RESOLVED** |
| B3 (low) | `docs/phase1/gemini_api_feasibility.md` Live Verification Status table still said `google-genai>=0.8` under a "Revision 7 addition" heading | `docs/phase1/gemini_api_feasibility.md` | SDK row updated to `google-genai>=1.0,<2` and the section re-labelled for Revision 8, matching the then-current `requirements.txt` and the recorded google-genai 1.75.0 environment evidence (the SDK 2.x migration of 2026-12-15 has since moved the pin to `google-genai>=2.34.0,<3`) | `git grep "google-genai>=0.8"` returns no hits; version statements agree across `requirements.txt` and the Phase 1 docs | **RESOLVED** |

---

## SDK 2.x Migration (2026-12-15)

**Branch:** `phase/1-sdk2-migration`  
**Commit:** `2f61811`  
**Verification report:** `docs/phase1/test_execution_report_sdk2.md`

| Original blocker | Files changed | Live smoke result | Status | Live verification |
|---|---|---|---|---|
| HTTP 400 `The legacy Interactions API schema is no longer supported` under `google-genai` 1.75.0 — `interactions.create()` rejected the 1.x call shape when the API endpoint upgraded to require the 2.x schema | `image_generation/providers/gemini.py` (2.x `interactions.create` call, `HttpOptions(timeout=...)`, daemon-thread bounded-call guard), `requirements.txt` (`google-genai>=2.34.0,<3`), `image_generation/config.py` (`_VALID_SIZES` without `8K`, `_VALID_MODELS` with verified 2.x enum ids, default model `gemini-nano-banana-2.1`), `tests/phase1/test_gemini_provider.py` (+7 SDK 2.x tests) | HTTP 429 from Google (`Retry-After: 8972`), error body: `limit: 0 requests per day on Free Tier` — auth passed, request shape accepted by the live API; quota exhausted on Free Tier account | **RESOLVED** (code-side) | **PENDING-billing** — no code change expected; re-run `py -3.11 tests/phase1/smoke_test_gemini_live.py` once account is billing-enabled |
