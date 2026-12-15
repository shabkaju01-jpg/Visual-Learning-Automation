# Phase 1 — Known Issues (Revision 7)

**Project:** Visual Learning Automation Studio (VLAS)  
**Phase:** 1 — Gemini Image Generation  
**Revision:** 7  
**Date:** 2025-07  

---

## KI-R7-1 — Gemini live API verification pending

**Severity:** High (deployment blocker)  
**Component:** `image_generation/providers/gemini.py`, `image_generation/config.py`

The model identifier `gemini-nano-banana-3` and the full Gemini API surface (`client.interactions.create()`, `response_format={...}`) have not been verified with a live API call. All API-shape claims in `gemini_api_feasibility.md` and `model_comparison.md` are based on Wave 1 research (2025-07) and carry UNVERIFIED markers. Superseded 2026-12-15: the SDK 2.x migration re-based these claims on the 2.x SDK surface; see `docs/phase1/known_issues_sdk2.md`.

**Before production deployment:**
1. Set `GEMINI_API_KEY` in `.env` (project root)
2. Run: `py -3.11 tests/phase1/smoke_test_gemini_live.py`
3. Expected: `illustration_smoke.png` saved to `tests/phase1/smoke_output/`
4. If the model is unavailable, update `docs/phase1/model_comparison.md` with the verified model identifier

**Remediation path:** Run smoke test once a valid `GEMINI_API_KEY` with image-generation access is available.

---

## KI-R7-2 — `test_pipeline_integration.py` and `test_regression_phase1.py` require a live builder process

**Severity:** Low (expected operational constraint)  
**Component:** `tests/phase1/test_pipeline_integration.py`, `tests/phase1/test_regression_phase1.py`

These tests require `local_builder.py` running on port 8765. In bare CI environments without the builder started, all tests will be skipped rather than failing. In Revision 7 runs, the builder was confirmed running and all 10+12 tests passed with 0 skips.

**Remediation:** Start `local_builder.py` before running these test suites. See `docs/phase1/CHATGPT_REVIEW_PACKAGE.md` for the start command.

---

## KI-R7-3 — Pillow `verify()` does not catch truncated JPEGs; `load()` required

**Severity:** Low (documented behaviour)  
**Component:** `image_generation/validation.py` — `validate_image_bytes()`

Pillow's `Image.verify()` for JPEG images is lenient about missing EOI markers. Revision 7 adds `img2.load()` after `verify()` to force a full pixel decode, which catches truncated JPEGs that `verify()` accepts. This is documented behaviour specific to Pillow's JPEG decoder. The `validate_image_bytes()` function now performs both `verify()` + `load()` to ensure full rejection of truncated images.

**Status:** Mitigated in Revision 7. No further action required.

---

## Resolved from Revision 6

| Issue | Resolution in R7 |
|---|---|
| KI-R6-1 (model UNVERIFIED) | Carried forward as KI-R7-1 with more specific verification procedure |
| KI-R6-2 (builder required) | Carried forward as KI-R7-2; R7 runs show 0 skips with builder running |
| `ImageValidationService.validate()` not connected to `validate_image_bytes()` | Fixed in R7: `validate()` now delegates to `validate_image_bytes()` |
| `budget_secs` / `VLAS_IMAGE_BUDGET_SECONDS` duplicate config | Removed in R7; single env var is `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS` (default 240s) |
| Retry backoff not bounded by deadline | Fixed in R7: `_call_with_retry` accepts deadline and caps sleep to remaining time |
| Synthetic JPEG/PNG test fixtures fail Pillow decode | Fixed in R7: replaced with Pillow-generated real images in all test files |
