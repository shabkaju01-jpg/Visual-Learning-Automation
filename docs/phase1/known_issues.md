# Phase 1 — Known Issues

**Project:** Visual Learning Automation Studio (VLAS)
**Phase:** 1 — Gemini Image Generation
**Date:** 2025-07
**Spec revision:** 4

This document records known limitations, design trade-offs, and unresolved issues identified during Phase 1 implementation. Issues are numbered KI-1 through KI-N. None of these issues blocks Phase 1 delivery; they are documented for operator awareness and future resolution.

---

## KI-1 — `os.environ` Mutation by `TypeError` Fallback

**Component:** `image_generation/providers/gemini.py` → `GeminiImageProvider.__init__()`

**Description:**
The `google-genai` SDK constructor accepts `api_key` as a keyword argument in known versions, but the design includes a `TypeError` fallback for SDK versions that do not. If the fallback triggers, it sets `GEMINI_API_KEY` in the process environment via a plain assignment:

```python
import os as _os
_os.environ["GEMINI_API_KEY"] = config.api_key
```

This permanently mutates `os.environ` for the entire lifetime of the Python process. It cannot be undone without code that explicitly deletes the key.

**Impact:**
- Tests that rely on `GEMINI_API_KEY` being absent must run before any `GeminiImageProvider` construction, or use `unittest.mock.patch.dict(os.environ, clear=True)` to isolate.
- In a long-running server process (the typical deployment), this means the key set at first construction stays in the environment for all subsequent requests. This is intentional (the SDK needs the env var) but the side effect is not obvious from the call site.

**Mitigation:**
- Document the behaviour in the constructor docstring (done).
- Tests that test the "no key" path must run first or use `patch.dict` isolation.
- If the SDK universally supports the `api_key` kwarg in all versions that VLAS targets, the fallback can be removed in a future cleanup.

**Resolution path:** Monitor `google-genai` SDK changelog. When the minimum supported version consistently accepts `api_key`, remove the `TypeError` fallback.

---

## KI-2 — Total Budget Can Be Exhausted by One Slow Timeout

**Component:** `image_generation/service.py` → `ImageGenerationService.run()` total-budget guard

**Description:**
The total generation budget is controlled by `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS` (default 300 seconds). This budget guards the entire image generation loop for a build.

With default settings, a single image request that times out on every retry attempt consumes the following wall-clock time:

```
attempt 0: 90s timeout + 1s backoff sleep
attempt 1: 90s timeout + 2s backoff sleep
attempt 2: 90s timeout + 4s backoff sleep
attempt 3: 90s timeout (re-raise, no sleep)
Total: 90 + 1 + 90 + 2 + 90 + 4 + 90 = 367 seconds
```

367 seconds exceeds the 300-second default budget by 67 seconds. When the total budget is exceeded:
- The budget guard fires at the start of the **next** loop iteration (not mid-call).
- All remaining images (including the prompt at the current iteration when the guard fires) are recorded as `status: "failed"`, `reason: "generation_budget_exceeded"`.
- A WARNING-level log is emitted: `"Image generation total budget exceeded after N image(s); marking remaining M image(s) as failed."`

**Impact:**
Operators running with default settings who experience network or API timeouts may find that a single hanging image consumes the entire budget, causing all subsequent images in the same build to be marked failed rather than even attempted.

**Mitigation:**
Set `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS` to at least `request_timeout_secs × (max_retries + 1)` = 90 × 4 = 360 seconds, or raise it to 400 seconds for a margin.

The WARNING-level log message enables operators to distinguish a misconfigured budget from an API availability issue by reporting how many images were attempted.

**Resolution path:** Consider defaulting `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS` to a value derived from `request_timeout_secs` and `max_retries` rather than a hardcoded 300. This requires restructuring config loading to do cross-field derived defaults, which is a Phase 2 or config-system improvement.

---

## KI-3 — `gemini-2.5-flash-image` Excluded from Model Allowlist

**Component:** `image_generation/config.py` → `_VALID_MODELS`

**Description:**
The model `gemini-2.5-flash-image` is intentionally excluded from the five-entry allowlist. The feasibility research (Section 1, `docs/phase1/gemini_api_feasibility.md`) documents it as a legacy model with a recommended migration path to `gemini-3.1-flash-lite-image`.

If a user sets `GEMINI_IMAGE_MODEL=gemini-2.5-flash-image`, the config validator logs a WARNING and falls back to the default `gemini-nano-banana-2.1`.

**Impact:**
Users who have existing tooling or documentation referencing `gemini-2.5-flash-image` will silently get a different model. The WARNING log provides visibility.

**Resolution path:** No action needed unless the model is updated to a non-legacy status in future Google documentation. At that point, add it to `_VALID_MODELS`.

---

## KI-4 — `imghdr` Not Used (Python 3.13 Compatibility)

**Component:** `image_generation/validation.py` → `ImageValidationService`

**Description:**
The standard library `imghdr` module was removed in Python 3.13. The `ImageValidationService` uses pure-Python JPEG SOF marker scanning and PNG IHDR byte parsing instead of `imghdr`.

This is a deliberate design decision, not a defect. It ensures the validation code works on Python 3.11, 3.12, and 3.13+.

**Impact:**
No runtime impact. The pure-Python implementation is equivalent in coverage to what `imghdr` would have provided, with the addition of dimension extraction.

**Resolution path:** None required. The design is correct and future-proof.

---

## KI-5 — Dimension Check Passes on Malformed Headers (by Design)

**Component:** `image_generation/validation.py` → `_extract_jpeg_dimensions()`, `_extract_png_dimensions()`

**Description:**
If JPEG SOF marker scanning or PNG IHDR byte parsing fails (e.g., the header is malformed, truncated, or uses an unusual JPEG encoding), the dimension extraction returns `None`. When this happens:
- A WARNING-level log is emitted: `"Could not extract image dimensions; skipping dimension check"`.
- The file passes or fails based only on the magic-byte and size checks.

The practical implication is that a JPEG or PNG with a malformed header but valid magic bytes and size ≥ 4096 bytes will pass validation even if its actual dimensions are below 128×128.

**Impact:**
A very small but correctly-formatted image file (magic bytes intact, header otherwise corrupted) could pass validation and be stored and embedded. The resulting `<img>` tag in HTML would render whatever the browser can produce from the corrupted bytes.

JPEG dimension extraction uses only SOF0 (baseline, `0xFFC0`) and SOF2 (progressive, `0xFFC2`) markers. Some less common JPEG subtypes (SOF1, SOF3, arithmetic coding variants) are not scanned and their dimensions will not be extracted.

**Resolution path:**
Consider adding a minimal `PIL`/`Pillow` dimension check as an optional enhancement in a future phase. This would require adding `Pillow` as an optional dependency. For Phase 1, the trade-off (simpler, no-dependency validation with a documented corner case) is acceptable.

---

## KI-6 — SynthID Watermark in Generated Images

**Component:** `image_generation/providers/gemini.py` (all generated images)

**Description:**
All images generated via the Gemini API carry Google's invisible SynthID watermark. The watermark is embedded in the pixel data and cannot be detected by the human eye. No attempt is made to detect or strip it in VLAS.

**Impact:**
Users who publish the generated images should be aware that they carry an invisible watermark indicating AI generation. This is a Google policy feature, not a bug.

**Resolution path:** Document in the README and in operator guidance. No code change is appropriate — stripping third-party watermarks would violate Google's terms of service.

---

## KI-7 — Single-Threaded Builder Serialises All Builds

**Component:** `local_builder.py` (inherited from Phase 0)

**Description:**
`local_builder.py` uses `http.server.HTTPServer` with a single `BaseHTTPRequestHandler`. Concurrent `/build` requests queue behind each other. With Phase 1, a Gemini-enabled build can take several minutes (image generation retry loops). This makes the queuing problem worse.

**Impact:**
In a development environment (single user, one request at a time), this is acceptable. In any shared or production environment, concurrent requests will time out or queue for an unacceptably long time.

**Resolution path:** This is a known Phase 0 limitation tracked in `docs/01_PROJECT_OVERVIEW.md` §10. Resolution requires replacing `HTTPServer` with a multi-threaded or async server (e.g., FastAPI), which is out of scope for Phase 1.

---

## KI-8 — Skipped Integration Tests Require a Live Builder

**Component:** `tests/phase1/test_pipeline_integration.py`, `tests/phase1/test_regression_phase1.py`

**Description:**
22 of the 67 collected Phase 1 tests are skipped when `local_builder.py` is not running on port 8765. These tests cover the full HTTP integration path including manifest injection (Edit B), HTML `<img>` embedding, and 400 validation error responses.

**Impact:**
Automated CI environments that do not start the builder before running pytest will show 22 skipped tests. This is expected and documented.

**Resolution path:** Add a pytest fixture or conftest.py that starts the builder as a subprocess for integration tests, or use in-process patching of the `BaseHTTPRequestHandler` class. This is a testing improvement, not a production defect.
