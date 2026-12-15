# Phase 1 — Known Issues (Revision 8)

**Project:** Visual Learning Automation Studio (VLAS)  
**Phase:** 1 — Gemini Image Generation  
**Revision:** 8  
**Date:** 2025-12  

---

## KI-R8-1 — Gemini live API verification pending

**Severity:** High (deployment blocker)  
**Component:** `image_generation/providers/gemini.py`, `image_generation/config.py`

Carried forward from KI-R7-1. The model identifier `gemini-nano-banana-3` and the full Gemini API surface (`client.interactions.create()`, `response_format={...}`) have not been verified with a live API call. All API-shape claims in `gemini_api_feasibility.md` and `model_comparison.md` carry UNVERIFIED markers. Superseded 2026-12-15: the SDK 2.x migration re-based these claims on the 2.x SDK surface; see `docs/phase1/known_issues_sdk2.md`.

The Revision 8 smoke test (`tests/phase1/smoke_test_gemini_live.py`) implements the full verification procedure — it reads `GEMINI_API_KEY` from the environment without ever printing it, builds its configuration through `image_generation.config.get_config()` so the live call exercises the configured model (`GEMINI_IMAGE_MODEL`), size, ratio and timeouts exactly as production would, calls the same provider path as production, validates the returned bytes through `ImageValidationService.validate()`, saves the artifact under `tests/phase1/smoke_output/`, prints Python/SDK/model/status/dimensions/file-size evidence, and exits non-zero on failure. The skip path was executed in the Revision 8 run (`GEMINI_API_KEY` unset → exit code 0 with a clear SKIP message); the live path remains pending.

**Before production deployment:**
1. Set `GEMINI_API_KEY` in `.env` (project root)
2. Run: `py -3.11 tests/phase1/smoke_test_gemini_live.py`
3. Expected: `illustration_smoke.png` (or `.jpg`) saved to `tests/phase1/smoke_output/`
4. If the model is unavailable, update `docs/phase1/model_comparison.md` with the verified model identifier

**Remediation path:** Run the smoke test once a valid `GEMINI_API_KEY` with image-generation access is available.

---

## KI-R8-2 — `test_pipeline_integration.py` and `test_regression_phase1.py` require a live builder process

**Severity:** Low (expected operational constraint)  
**Component:** `tests/phase1/test_pipeline_integration.py`, `tests/phase1/test_regression_phase1.py`

These tests require `local_builder.py` listening on port 8765. In the Revision 8 run the builder was confirmed running (worktree checkout, verified via its `/health` output path) and both suites passed with 0 skips (10 and 12 tests respectively).

**Remediation:** Start `local_builder.py` before running these suites; see `docs/phase1/CHATGPT_REVIEW_PACKAGE.md`.

---

## KI-R8-3 — Render-tool environment degradation (SVG/PNG/PDF artifacts)

**Severity:** Low (documented degraded mode)  
**Component:** `local_builder.py` (`_resolve_mmdc`, `_mmdc_env`), `test_outputs.py`

Degraded-mode rendering remains environment-dependent: PNG/PDF generation requires the Playwright Python package (absent in the target environment), and SVG rendering requires a launchable Chromium for the Mermaid CLI. During Revision 8 verification, the Playwright-managed Chromium in `%LOCALAPPDATA%\ms-playwright\chromium-1259` could not launch (its `icudtl.dat` was missing), so `PUPPETEER_EXECUTABLE_PATH` was pinned to the installed system Chrome for the recorded run. With that pin, the fresh-build artifact suite renders `architecture.svg` and `test_outputs.py` reports 17 passed / 5 skipped (PNG/PDF degraded-mode skips only), matching the Revision 7 baseline. This is recorded in the environment table of `docs/phase1/test_execution_report_r8.md`.

**Remediation:** Keep `PUPPETEER_EXECUTABLE_PATH` pinned to a working Chrome/Chromium, or restore the Playwright browser cache, when reproducing the full artifact checks.

---

## Resolved from Revision 7

| Issue | Resolution in R8 |
|---|---|
| Minimum pixel dimensions not enforced in the Pillow decode path or the pure-Python fallback | Fixed in R8: both paths enforce `width >= 128` and `height >= 128`; the fallback parses PNG IHDR / JPEG SOF dimensions and never returns `(0, 0)` (Fix-1) |
| Retry attempts reused the original per-request timeout and could exceed the total deadline | Fixed in R8: `_call_with_retry` recomputes `call_timeout = min(timeout, remaining_at_call)` before every SDK call and refuses to start a call once the deadline has passed (Fix-2) |
| Conflicting SDK version statements across `requirements.txt`, docs, and the test report | Fixed in R8: single tested 1.x strategy `google-genai>=1.0,<2`; environment evidence records `google-genai` 1.75.0 (Fix-3). Superseded 2026-12-15 by the SDK 2.x migration: pin `google-genai>=2.34.0,<3`, installed 2.34.0 (see `known_issues_sdk2.md`) |
| Domain exceptions chained the original SDK exception via `__cause__` (and after `from None`, remained reachable via `__context__`), risking credential leakage | Fixed in R8 (review correction B1): `_map_exception` returns the mapped exception and the caller raises it outside the except block, so both `__cause__` and `__context__` are `None`; classification data is preserved in the domain message and status code (Fix-4) |
| Live smoke test verification (no key exposure, production validation path, exit codes, printed evidence, collection-time safety) | Verified in R8 for the skip path; live path remains pending as KI-R8-1 (Fix-5) |
