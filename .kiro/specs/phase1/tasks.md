# Phase 1 — Gemini Image Generation Integration: Implementation Tasks

**Project:** Visual Learning Automation Studio (VLAS)  
**Phase:** 1 — Gemini Image Generation  
**Covers:** Waves 3–5 (Implementation, Integration, Testing)  
**Date:** 2025-07

---

## Implementation Order

Tasks must be completed in this sequence. Each step depends on the ones above it.

---

### Wave 3 — Core Module Implementation

**Step 1 — `image_generation/exceptions.py`**

Create the file. Define:
- `ImageGenerationError(Exception)` — base class.
- `GeminiDependencyError(ImageGenerationError)`.
- `GeminiAuthError(ImageGenerationError)`.
- `GeminiBillingError(ImageGenerationError)`.
- `GeminiRateLimitError(ImageGenerationError)`.
- `GeminiTimeoutError(ImageGenerationError)`.
- `GeminiAPIError(ImageGenerationError)` with `__init__(self, message: str, status_code: int | None = None)`.
- `ImageValidationError(ImageGenerationError)`.
- `ManualImageError(ImageGenerationError)`.

No external imports. No business logic. Each class has a one-line docstring.

Deliverable: `image_generation/exceptions.py`

---

**Step 2 — `image_generation/config.py`**

Create the file. Define `ImageGenerationConfig` as a frozen dataclass. Implement `get_config()` with the env-var reading and validation logic from the design. Apply the allowlist guards for model, image_size, and aspect_ratio. Cache the result in a module-level variable so repeated calls return the same instance.

Imports: `os`, `dataclasses`, `logging`, `functools`.

Deliverable: `image_generation/config.py`

---

**Step 3 — `image_generation/providers/base.py`**

Create the file. Define `ImageGenerationProvider` as a `typing.Protocol` with `runtime_checkable`. Declare `generate(self, prompt: str, index: int) -> bytes` and the `provider_name` property. Add the full docstring from the design.

Imports: `typing`.

Deliverable: `image_generation/providers/base.py`

---

**Step 4 — `image_generation/providers/null_provider.py`**

Create the file. Implement `NullImageProvider`. `generate` always raises `ImageGenerationError("Image generation is disabled")`. `provider_name` returns `"null"`.

Imports: `image_generation.exceptions`.

Deliverable: `image_generation/providers/null_provider.py`

---

**Step 5 — `image_generation/providers/manual.py`**

Create the file. Implement `ManualImageProvider` with:
- Constructor: accepts `images: list[str]`. Decodes each with `base64.b64decode`. Raises `ManualImageError` on malformed input.
- `generate`: returns `self._images[index - 1]`; raises `ManualImageError` if out of bounds.
- `provider_name`: returns `"manual"`.

Imports: `base64`, `image_generation.exceptions`.

Deliverable: `image_generation/providers/manual.py`

---

**Step 6 — `image_generation/providers/gemini.py`**

Create the file. Implement `GeminiImageProvider` with:
- Constructor: lazy `from google import genai` import; raises `GeminiDependencyError` on `ImportError`; constructs `genai.Client(api_key=config.api_key)`.
- `generate`: calls `self._client.interactions.create(...)`, decodes `interaction.output_image.data`, maps SDK exceptions to domain exceptions per the error mapping table in the design.
- `provider_name`: returns `"gemini"`.

Imports: `base64`, `logging`, `image_generation.config`, `image_generation.exceptions`. The `google.genai` import is deferred to `__init__`.

Deliverable: `image_generation/providers/gemini.py`

---

**Step 7 — `image_generation/validation.py`**

Create the file. Implement `ImageValidationService` with a single class method `validate(cls, data: bytes) -> None`. Implement the three checks (magic bytes, minimum size, minimum dimensions) using pure-Python header parsing with no external library. Dimension parsing failure is treated as a warning (not an error).

Imports: `logging`, `image_generation.exceptions`.

Deliverable: `image_generation/validation.py`

---

**Step 8 — `image_generation/metadata.py`**

Create the file. Implement `ImageMetadataRepository` with `__init__(self, folder: Path)` and `record(self, mode: str, model: str | None, results: list[dict]) -> dict | None`. Use atomic write (write-then-rename). Catch and log `OSError` without re-raising.

Imports: `json`, `logging`, `pathlib`, `datetime`, `image_generation.exceptions`.

Deliverable: `image_generation/metadata.py`

---

**Step 9 — `image_generation/service.py`**

Create the file. Implement `ImageGenerationService` with:
- `__init__(self, config=None)`.
- `run(self, request: dict, folder: Path) -> dict`.
- `_make_provider(self, request: dict)` — provider selection logic.
- `_call_with_retry(self, provider, prompt: str, index: int) -> bytes` — retry loop with exponential backoff.

Fully implements the per-image loop, mode determination, and billing-error short-circuit from the design.

Imports: `time`, `logging`, `pathlib`, `image_generation.config`, `image_generation.exceptions`, `image_generation.validation`, `image_generation.metadata`, `image_generation.providers.*`.

Deliverable: `image_generation/service.py`

---

**Step 10 — Package `__init__.py` files**

Create `image_generation/__init__.py` with:
```python
from image_generation.service import ImageGenerationService
__all__ = ["ImageGenerationService"]
```

Create `image_generation/providers/__init__.py` with:
```python
from image_generation.providers.base import ImageGenerationProvider
from image_generation.providers.gemini import GeminiImageProvider
from image_generation.providers.manual import ManualImageProvider
from image_generation.providers.null_provider import NullImageProvider
__all__ = ["ImageGenerationProvider", "GeminiImageProvider",
           "ManualImageProvider", "NullImageProvider"]
```

Deliverable: `image_generation/__init__.py`, `image_generation/providers/__init__.py`

---

### Wave 4 — VLAS Integration

**Step 11 — `validate_request()` extension in `local_builder.py`**

Add the `image_provider` and `manual_images` validation block to the existing `validate_request()` function, as specified in the design. The block is appended after the existing `illustration_prompts` validation. No existing validation code is modified.

Deliverable: updated `local_builder.py` (`validate_request` function only)

---

**Step 12 — `build()` integration point in `local_builder.py`**

Add the image generation call block to `build()`, placed after the Mermaid SVG block and before the `make_html()` call. Add the `image_generation` key to the manifest dict when `image_result["manifest_data"]` is present. Add `image_generation_mode` to `r` when present.

Deliverable: updated `local_builder.py` (`build` function only)

---

**Step 13 — `make_html()` changes in `local_builder.py`**

Add the `image_filenames` parameter (default `None`) to `make_html()`. Implement `_render_illustration()` as a module-level helper. Replace the `imgs` string assembly with the new helper call. Update the `make_html()` call site in `build()` to pass `image_result.get("image_filenames") if image_result else None`.

Deliverable: updated `local_builder.py` (`make_html` function and `_render_illustration` helper)

---

### Wave 5 — Testing

**Step 14 — Unit tests for `exceptions.py` and `config.py`**

Create `tests/phase1/test_config.py`. Test:
- Default values when no env vars are set.
- Each env var correctly overrides its field.
- Invalid `model` / `image_size` / `aspect_ratio` values fall back to defaults.
- API key read correctly; empty string treated as `None`.
- `get_config()` returns the same instance on repeated calls.

No external dependencies. Use `unittest.mock.patch.dict(os.environ, ...)`.

Deliverable: `tests/phase1/test_config.py`

---

**Step 15 — Unit tests for `validation.py`**

Create `tests/phase1/test_validation.py`. Test:
- Valid JPEG bytes pass.
- Valid PNG bytes pass.
- Bytes with wrong magic fail with `ImageValidationError`.
- Bytes shorter than 4096 fail.
- JPEG/PNG with header indicating dimensions < 128 fail.
- Dimension extraction failure (truncated header) produces a warning, not an error.

Use hand-crafted byte strings; no real images required.

Deliverable: `tests/phase1/test_validation.py`

---

**Step 16 — Unit tests for `metadata.py`**

Create `tests/phase1/test_metadata.py`. Test:
- `record` writes `image_generation_metadata.json` with correct content.
- Atomic write: temp file is cleaned up.
- `OSError` on write is caught and returns `None`.
- Returned dict matches what was written to disk.

Use `pytest tmp_path` fixture.

Deliverable: `tests/phase1/test_metadata.py`

---

**Step 17 — Unit tests for `ManualImageProvider`**

Create `tests/phase1/test_manual_provider.py`. Test:
- Valid base64 JPEG bytes: constructor succeeds, `generate(1)` returns bytes.
- Malformed base64: constructor raises `ManualImageError`.
- `generate` with out-of-bounds index raises `ManualImageError`.
- `provider_name` returns `"manual"`.

Deliverable: `tests/phase1/test_manual_provider.py`

---

**Step 18 — Unit tests for `NullImageProvider`**

Create `tests/phase1/test_null_provider.py`. Test:
- `generate` raises `ImageGenerationError`.
- `provider_name` returns `"null"`.

Deliverable: `tests/phase1/test_null_provider.py`

---

**Step 19 — Unit tests for `GeminiImageProvider` with mocks**

Create `tests/phase1/test_gemini_provider.py`. Test (all mocked):
- Successful generate: mock SDK returns a response with `output_image.data`; provider returns decoded bytes.
- `ImportError` on `google-genai` import raises `GeminiDependencyError`.
- SDK raises `PermissionDenied` with `"billing"` text → `GeminiBillingError`.
- SDK raises `PermissionDenied` without billing text → `GeminiAuthError`.
- SDK raises `ResourceExhausted` → `GeminiRateLimitError`.
- SDK raises `DeadlineExceeded` → `GeminiTimeoutError`.
- SDK raises unknown exception → `GeminiAPIError`.
- API key is never logged or included in exception messages.

Use `unittest.mock.patch` for `google.genai`.

Deliverable: `tests/phase1/test_gemini_provider.py`

---

**Step 20 — Unit tests for `ImageGenerationService`**

Create `tests/phase1/test_service.py`. Test (all mocked):
- `image_provider=None` returns mode omitted, empty filenames.
- `image_provider="none"` returns mode omitted, empty filenames.
- `image_provider="gemini"`, no API key: returns `mode="skipped"`, `reason="no_api_key"`.
- `image_provider="gemini"`, mock provider succeeds for all prompts: mode `"gemini"`, correct filenames.
- `image_provider="gemini"`, first call returns `GeminiBillingError`: all images skipped, mode `"skipped"`.
- `image_provider="gemini"`, first call succeeds, second fails: mode `"partial"`.
- `image_provider="manual"`, valid images: mode `"manual"`, correct filenames.
- Retry: `GeminiRateLimitError` on attempt 1, success on attempt 2 → mode `"gemini"`, single image.
- Retry exhausted: 3 `GeminiRateLimitError`s → image `"failed"`.
- `rendering_mode` is not modified by any service call (checked via returned dict keys).

Use `pytest tmp_path` for the folder argument.

Deliverable: `tests/phase1/test_service.py`

---

**Step 21 — Integration test for `local_builder.py` with image generation**

Create `tests/phase1/test_builder_image_integration.py`. Sends HTTP POST to `/build` with a mock `ImageGenerationService` patched in. Test:
- Request with no `image_provider`: response identical to Phase 0 (no `image_generation_mode` key, no `image_generation` in manifest).
- Request with `image_provider="none"`: same as above.
- Request with `image_provider="gemini"` + mock success: `image_generation_mode="gemini"` in response, filenames in `files`, `image_generation` key in manifest.
- Request with `image_provider="manual"` + valid base64: same structure, mode `"manual"`.
- Request with `image_provider="gemini"` + mock billing error: mode `"skipped"`, `rendering_mode` unchanged.
- Request with invalid `image_provider` value: 400 response with validation error.
- Request with `image_provider="manual"` and no `manual_images`: 400 response.

Deliverable: `tests/phase1/test_builder_image_integration.py`

---

**Step 22 — Smoke test script (not automated CI)**

Create `tests/phase1/smoke_gemini.py`. A standalone script that:
1. Reads `GEMINI_API_KEY` from the environment; exits with an informative message if absent.
2. Calls `GeminiImageProvider.generate` with a simple test prompt.
3. Calls `ImageValidationService.validate` on the returned bytes.
4. Saves the image as `tests/phase1/smoke_output/smoke_illustration.jpg`.
5. Prints dimensions and file size.
6. Exits 0 on success, 1 on any error with a descriptive message.

This script is never run in CI. It is documented in the README for manual verification.

Deliverable: `tests/phase1/smoke_gemini.py`

---

**Step 23 — Regression validation**

Run all three test suites to confirm no regressions:
```
python -m pytest test_outputs.py -v
python -m pytest test_regression.py -v
python automation/tests/test_full_cycle.py
```

All must pass. Fix any failures before proceeding to Wave 6.

Deliverable: passing test output (evidence in test_execution_report.md, Wave 6)

---

## Dependency

Add `google-genai` to `requirements.txt` (or create it if absent) as an optional dependency with a comment:

```
# Optional: required for Gemini image generation (image_provider=gemini)
google-genai>=1.0.0
```

It must NOT be listed as a hard dependency that breaks the install when absent; the package is imported lazily.
