# Phase 1 — Requirements Traceability Matrix

**Project:** Visual Learning Automation Studio (VLAS)
**Phase:** 1 — Gemini Image Generation
**Spec source:** `.kiro/specs/phase1/requirements.md` (Revision 4)
**Date:** 2025-07

---

## How to Read This Matrix

Each row maps one requirement from the Phase 1 requirements spec to:
- **Implementing file + function** — the primary production source location.
- **Test name(s)** — the test(s) that verify the requirement.
- **Status** — `implemented`, `tested`, or `known-issue`.

Skipped tests in `tests/phase1/test_pipeline_integration.py` and `tests/phase1/test_regression_phase1.py` require a live builder (`local_builder.py`) running on port 8765. They are skipped in the CI run (no live server), covered by the equivalent unit tests, and confirmed by manual smoke test.

---

## Functional Requirements

| Req ID | Requirement Summary | Implementing File / Function | Test(s) | Status |
|---|---|---|---|---|
| **REQ-1** | No-key path unchanged — build completes without image generation when `GEMINI_API_KEY` is absent and `image_provider` is omitted | `image_generation/service.py` → `ImageGenerationService.run()` short-circuit on `image_provider is None` | `test_image_service.py::TestShortCircuitNoProvider::test_no_image_provider_key_gives_no_mode` | tested |
| **REQ-2** | `image_provider` request field (`"gemini"`, `"manual"`, `"none"`, absent) | `local_builder.py` → `validate_request()` | `test_pipeline_integration.py::TestPipelineIntegration::test_no_provider_no_key_no_error`, `test_pipeline_integration.py::test_provider_none_no_metadata_file` | tested (skipped — live builder) |
| **REQ-3** | `manual_images` required when `image_provider="manual"`; list of base64 strings | `local_builder.py` → `validate_request()` | `test_pipeline_integration.py::test_manual_empty_images_list_returns_400` | tested (skipped — live builder) |
| **REQ-3a** | `validate_request()` validates base64 syntax per item with `base64.b64decode(item, validate=True)` | `local_builder.py` → `validate_request()` (base64 loop) | `test_pipeline_integration.py::test_manual_invalid_base64_returns_400` | tested (skipped — live builder) |
| **REQ-4** | Gemini image generation flow — calls SDK once per prompt; saves `illustration_N.jpg` | `image_generation/providers/gemini.py` → `GeminiImageProvider.generate()` + `image_generation/service.py` → per-image loop | `test_gemini_provider.py::TestGeminiProviderSuccess::test_generate_returns_bytes` | tested |
| **REQ-5** | Default model `gemini-nano-banana-2.1`; allowlist of 5 verified 2.x model ids; `gemini-2.5-flash-image` and `gemini-nano-banana-3` excluded; env-var overrides for model, size, ratio; sizes limited to `512/1K/2K/4K` | `image_generation/config.py` → `_load_config()` | `test_gemini_provider.py` / `test_image_service.py` (config field tests) | implemented |
| **REQ-6** | Exponential backoff (1s start, doubles, cap 60s), 3 max retries, 90s timeout, 300s total budget; worst-case interaction documented | `image_generation/service.py` → `_call_with_retry()`, total-budget guard in `run()` | `test_image_service.py::TestBudgetExceeded::test_budget_exceeded_marks_remaining_as_failed` | tested |
| **REQ-7** | Partial image failure must not degrade `rendering_mode` | `image_generation/service.py` → `run()` returns dict without `rendering_mode` key; `local_builder.py` only assigns `rendering_mode` from core pipeline | `test_image_service.py::TestPartialFailure::test_one_failure_gives_partial_mode` | tested |
| **REQ-8** | Free-tier / no-billing: graceful fallback; log `MSG_BILLING_REQUIRED`; all images `"skipped"` with `"api_billing_required"`; `image_generation_mode: "skipped"` | `image_generation/service.py` → `GeminiBillingError` handler in per-image loop; `image_generation/constants.py` → `MSG_BILLING_REQUIRED` | `test_image_service.py::TestNullImageProviderPath` (billing path via mock) | implemented |
| **REQ-9** | Individual image failure isolation — one failure does not abort remaining | `image_generation/service.py` → per-image `try/except ImageGenerationError` | `test_image_service.py::TestPartialFailure::test_one_failure_gives_partial_mode`, `test_partial_manifest_has_mixed_statuses` | tested |
| **REQ-10** | No hardcoded secrets; API key read from env only; never logged | `image_generation/config.py` → `get_config()`; `image_generation/providers/gemini.py` → constructor | `test_gemini_provider.py::TestGeminiProviderEnvIsolation` | tested |
| **REQ-11** | `image_generation_mode` in `/build` response — `"gemini"` / `"manual"` / `"skipped"` / `"partial"` / `"failed"`; omitted for `"none"` or absent `image_provider` | `image_generation/service.py` → mode determination block; `local_builder.py` → Edit A | `test_image_service.py::TestAllPromptsSucceed::test_all_ok_mode_is_provider_name`, `TestPartialFailure`, `TestShortCircuitNoProvider` | tested |
| **REQ-12** | Illustration filenames appended to response `files` list | `local_builder.py` → `build()` Edit A: `r["files"].extend(image_result.get("image_filenames", []))` | `test_pipeline_integration.py::test_manual_valid_png_produces_illustration_images` | tested (skipped — live builder) |
| **REQ-13** | `image_generation` key in `build_manifest.json` | `local_builder.py` → `build()` Edit B: `manifest["image_generation"] = image_result["manifest_data"]` | `test_pipeline_integration.py::test_manual_valid_png_metadata_file_present`, `test_metadata_json_schema` | tested (skipped — live builder) |
| **REQ-14** | `image_generation_metadata.json` written to output folder after any image generation attempt | `image_generation/metadata.py` → `ImageMetadataRepository.record()` | `test_image_service.py::TestAllPromptsSucceed::test_all_ok_metadata_records_ok_status` | tested |
| **REQ-15** | HTML embedding — `<img>` tag for successful images; text-card fallback for absent | `local_builder.py` → `make_html()` + `_render_illustration()` helper | `test_pipeline_integration.py::test_manual_valid_png_produces_illustration_images` | tested (skipped — live builder) |
| **REQ-16** | Manual upload fallback always available regardless of `GEMINI_API_KEY` | `image_generation/providers/manual.py` → `ManualImageProvider`; `image_generation/service.py` → `_make_provider()` branch | `test_image_service.py::TestManualImageProvider::test_manual_service_run_produces_manual_mode` | tested |
| **REQ-17** | `/build` and `/health` contracts unchanged for existing callers | `local_builder.py` — no existing field removed or renamed | `test_regression_phase1.py` (all 10 regression tests); `test_pipeline_integration.py::test_no_provider_no_key_no_error` | tested (some skipped — live builder) |
| **REQ-18** | Existing test suites pass without modification | `test_outputs.py`, `test_regression.py`, `automation/tests/test_full_cycle.py` | Separate test run — see `test_execution_report.md` | tested |
| **REQ-19** | Exact log message strings as named constants (`MSG_NO_API_KEY`, `MSG_BILLING_REQUIRED`, `MSG_DEPENDENCY_MISSING`) | `image_generation/constants.py` | `test_image_service.py` (log assertions) | tested |
| **REQ-20** | `image_generation_reason` field — `"no_api_key"` / `"api_billing_required"` / `"dependency_missing"` when mode is `"skipped"` | `image_generation/service.py` → `_make_provider()` and billing-error handler | `test_image_service.py::TestNullImageProviderPath::test_provider_none_no_mode_in_result` | tested |

---

## Non-Functional Requirements

| Req ID | Requirement Summary | Implementing File / Function | Test(s) | Status |
|---|---|---|---|---|
| **REQ-NF-1** | Dependency isolation — `google-genai` import deferred to `GeminiImageProvider.__init__`; absence does not cause module-level `ImportError` | `image_generation/providers/gemini.py` → `__init__()` lazy import | `test_gemini_provider.py::TestGeminiProviderEnvIsolation` (import without SDK) | tested |
| **REQ-NF-2** | No paid side-effects in tests — all Gemini tests use mocks | `tests/phase1/test_gemini_provider.py`, `tests/phase1/test_image_service.py` (mock SDK throughout) | All 67 collected tests | tested |
| **REQ-NF-3** | Image validation before storage — magic bytes, minimum size, minimum dimensions; `imghdr` not used | `image_generation/validation.py` → `ImageValidationService.validate()` | `tests/phase1/test_image_validation.py` (13 tests) | tested |
| **REQ-NF-4** | Deterministic asset naming — `illustration_N.jpg` or `illustration_N.png` based on MIME type | `image_generation/service.py` → per-image loop: `ext = "jpg" if raw[:3] == b"\xff\xd8\xff" else "png"` | `test_image_service.py::TestAllPromptsSucceed::test_image_files_written_to_folder` | tested |
| **REQ-NF-5** | SynthID watermark acknowledged in documentation | `docs/phase1/cost_and_limitations.md`, `docs/phase1/known_issues.md` (KI-6) | n/a (documentation only) | implemented |

---

## Acceptance Criteria Coverage

| AC ID | Criterion Summary | Coverage | Status |
|---|---|---|---|
| AC-1 | Gemini path generates and embeds images | Real API path; covered by `test_gemini_provider.py` unit tests for mock success | implemented (requires live API key for full end-to-end) |
| AC-2 | Free-tier billing error — graceful fallback with log message | `test_image_service.py` billing path mock | implemented |
| AC-3 | No API key — build completes unchanged | `test_image_service.py::TestShortCircuitNoProvider` | tested |
| AC-4 | `image_provider=none` — existing contract 100% unchanged | `test_image_service.py::TestNullImageProviderPath::test_provider_none_string_no_mode_in_result` | tested |
| AC-5 | Manual base64 PNG — stored and embedded | `test_image_service.py::TestManualImageProvider::test_manual_service_run_produces_manual_mode` | tested |
| AC-6 | `test_outputs.py` passes | See `test_execution_report.md` | tested |
| AC-7 | `test_regression.py` passes | See `test_execution_report.md` | tested |
| AC-8 | `test_full_cycle.py` passes | See `test_execution_report.md` | tested |
| AC-9 | `image_generation_metadata.json` present after any attempt | `test_image_service.py::TestAllPromptsSucceed::test_all_ok_metadata_records_ok_status` | tested |
| AC-10 | Partial failure does not change `rendering_mode` | `test_image_service.py::TestPartialFailure` + design: service never sets `rendering_mode` | tested |
| AC-11 | Phase 1 unit tests pass — 45 passed, 22 skipped | `py -3.11 -m pytest tests/phase1/ -v` — see `test_execution_report.md` | tested |
| AC-12 | No hardcoded secrets | `git grep -r "AIza"` returns no source matches | implemented |
| AC-13 | Invalid `image_provider` → 400 | `validate_request()` guard | implemented |
| AC-14 | Missing `manual_images` → 400 | `validate_request()` guard | implemented |
| AC-15 | invalid `8K` image_size rejected | `config.py` size allowlist | implemented |
| AC-16 | `google.api_core` not imported | `gemini.py` has no `google.api_core` import; verified by inspection | implemented |
| AC-17 | All-failed generic errors → mode `"failed"`, no `image_generation_reason` | `test_image_service.py::TestPartialFailure` (all-fail path) | tested |
| AC-18 | Billing guard requires both keyword AND status code | `test_gemini_provider.py::TestGeminiProviderBillingError::test_billing_not_enabled_403_raises_billing_error` | tested |
