# Phase 1 — Gemini Image Generation Integration: Implementation Tasks

**Project:** Visual Learning Automation Studio (VLAS)
**Phase:** 1 — Gemini Image Generation
**Covers:** Waves 3–5 (Implementation, Integration, Testing)
**Date:** 2025-07
**Revision:** 5 — addresses ChatGPT review findings F-04, F-06, F-07 (Revision 4 review)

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

**Step 2 — `image_generation/constants.py`**

Create the file. Define the three log message strings as named module-level constants:

```python
MSG_NO_API_KEY = (
    "Image generation disabled: GEMINI_API_KEY environment variable is not set"
)
MSG_BILLING_REQUIRED = (
    "Image generation not available: Gemini API requires a paid tier"
)
MSG_DEPENDENCY_MISSING = (
    "google-genai package not installed — run: pip install google-genai"
)
```

No imports, no other logic. `MSG_NO_API_KEY` and `MSG_BILLING_REQUIRED` are acceptance-tested interface contracts — any change to their wording breaks acceptance tests. `MSG_DEPENDENCY_MISSING` is defined for canonical reference by `service.py` but is not part of automated acceptance testing (see REQ-19).

Deliverable: `image_generation/constants.py`

---

**Step 3 — `image_generation/config.py`**

Create the file. Define `ImageGenerationConfig` as a frozen dataclass. Implement `get_config()` with the env-var reading and validation logic from the design. Apply the allowlist guards for `model`, `image_size`, and `aspect_ratio`.

The model allowlist contains exactly five values:
```python
ALLOWED_MODELS = {
    "gemini-nano-banana-2.1",
    "gemini-3.1-flash-image",
    "gemini-3.1-flash-lite-image",
    "gemini-3-pro-image",
    "nano-banana-pro-preview",
}
# All five ids are verified in the SDK 2.x Interactions Model enum (2026-12-15).
# gemini-nano-banana-3 is excluded: absent from the 2.x enum.
# gemini-2.5-flash-image excluded: legacy model, documented as deprecated in
# feasibility research Section 1. Users should migrate to gemini-3.1-flash-lite-image.
```

After individual field validation, reject `image_size == "8K"` with a WARNING (`8K` is not a 2.x `image_size` value; valid sizes are `512`, `1K`, `2K`, `4K`) and reset it to `"1K"`. Cache the result in a module-level variable so repeated calls return the same instance. Include `total_timeout_secs` field (env `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS`, default 300).

Imports: `os`, `dataclasses`, `logging`, `functools`.

Deliverable: `image_generation/config.py`

---

**Step 4 — `image_generation/providers/base.py`**

Create the file. Define `ImageGenerationProvider` as a `typing.Protocol` with `runtime_checkable`. Declare `generate(self, prompt: str, index: int) -> bytes` and the `provider_name` property. Add the full docstring from the design.

Imports: `typing`.

Deliverable: `image_generation/providers/base.py`

---

**Step 5 — `image_generation/providers/null_provider.py`**

Create the file. Implement `NullImageProvider`. `generate` always raises `ImageGenerationError("Image generation is disabled")`. `provider_name` returns `"null"`. Add a module docstring explaining that this provider exists for type-uniform references in tests; the service does not construct it in the normal `"none"` / absent short-circuit path.

Imports: `image_generation.exceptions`.

Deliverable: `image_generation/providers/null_provider.py`

---

**Step 6 — `image_generation/providers/manual.py`**

Create the file. Implement `ManualImageProvider` with:
- Constructor: accepts `images: list[str]`. Decodes each with `base64.b64decode`. Raises `ManualImageError` on malformed input. Note: in the production path `validate_request()` guarantees base64 syntax is valid before this constructor is called, so `ManualImageError` from the constructor should only occur in tests or if the constructor is used outside the normal HTTP request path.
- `generate`: returns `self._images[index - 1]`; raises `ManualImageError` if out of bounds.
- `provider_name`: returns `"manual"`.

Imports: `base64`, `image_generation.exceptions`.

Deliverable: `image_generation/providers/manual.py`

---

**Step 7 — `image_generation/providers/gemini.py`**

Create the file. Implement `GeminiImageProvider` with:

- Constructor:
  - **No `google.genai` import at module level.** The import must be inside `__init__` only. Any module-level import breaks the lazy protection.
  - Lazy `from google import genai` import; raises `GeminiDependencyError` on `ImportError`.
  - Constructs client with `genai.Client(api_key=config.api_key)`. The `api_key` kwarg is confirmed to work in `google-genai>=2.0` (SDK README/source at `v2.34.0`, verified 2026-12-15). **No `TypeError` fallback and no `os.environ` mutation.** (Finding F-04 and F-08.)
  - Sanitises any SDK exception message with `_redact_key(str(exc), config.api_key)` before wrapping in `GeminiDependencyError`. Never includes the raw API key in any exception message. (Finding F-08.)
  - If client construction fails, wraps exception in `GeminiDependencyError` with a sanitised message.

- `generate`:
  - Calls `self._client.interactions.create(...)`.
  - Explicitly checks `interaction.output_image is None or interaction.output_image.data is None` and raises `GeminiAPIError` with message `"API returned no image data (model may have refused the prompt)"` if true.
  - Decodes `interaction.output_image.data` with `base64.b64decode` and returns bytes.
  - Maps all SDK/HTTP exceptions using the following guard.

  **The billing keyword set is `{"billing", "upgrade", "enable billing"}`.**
  **`"permission"` is intentionally NOT included.** The word "permission" appears in standard authentication-failure messages (e.g., "Permission denied" for a revoked key returning HTTP 403). Including it in the billing set would cause `GeminiAuthError` to be unreachable for the most common authentication failure. Only use billing-specific words.

  **The outer parentheses on the billing condition are required** — without them, Python's `and`-before-`or` precedence causes any error mentioning "billing" or "upgrade" to trigger `GeminiBillingError` regardless of HTTP status code:

  ```python
  # CORRECT — keyword set excludes "permission"; parentheses enforce AND condition
  BILLING_KEYWORDS = {"billing", "upgrade", "enable billing"}
  if (any(kw in message for kw in BILLING_KEYWORDS)
          and status in (401, 403, 429)):
      raise GeminiBillingError(str(exc)) from exc

  # Auth errors: 401/403 without billing language
  # This path is reachable for HTTP 403 "Permission denied" because
  # "permission" is not in BILLING_KEYWORDS.
  if status in (401, 403) or "unauthenticated" in message or "unauthorized" in message:
      raise GeminiAuthError(str(exc)) from exc
  ```

  **Do not** write this as:
  ```python
  # WRONG — includes "permission" in billing keywords, making GeminiAuthError
  # unreachable for HTTP 403 "Permission denied"
  if (("billing" in message or "upgrade" in message or "permission" in message)
          and status in (401, 403, 429)):
  ```

  - **Do not import `google.api_core` or `google.api_core.exceptions` anywhere in this file.** `google-cloud-core` is not a dependency.

- `provider_name`: returns `"gemini"`.

Imports: `base64`, `logging`, `os`, `image_generation.config`, `image_generation.exceptions`, `image_generation.constants`. The `google.genai` import is deferred to `__init__`.

Deliverable: `image_generation/providers/gemini.py`

---

**Step 8 — `image_generation/validation.py`**

Create the file. Implement `ImageValidationService` with a single class method `validate(cls, data: bytes) -> None`.

Checks (in order):
1. Empty/too-small pre-filter: reject `len(data) == 0` or `len(data) < 1024`.
2. Magic bytes check: JPEG (`\xff\xd8\xff`) or PNG (`\x89PNG`). Reject anything else.
3. Minimum size: reject `len(data) < 4096`.
4. Full decode attempt (finding F-07):
   - **If Pillow is available** (`importlib.util.find_spec('PIL')` is not None): `Image.open(BytesIO(data)).verify()` then re-open for dimensions. `verify()` catches truncated IDAT, corrupt JPEG, etc.
   - **If Pillow is NOT available** (pure-Python fallback): For PNG, scan for IEND chunk marker; for JPEG, verify last 2 bytes are `\xff\xd9` (EOI). Raise `ImageValidationError` on truncation detected.
5. Dimension check: width and height ≥ 128.

Dimension parsing **must not use `imghdr`** — that module was removed in Python 3.13. Use pure-Python JPEG SOF marker scanning (markers `0xFFC0` and `0xFFC2`) and PNG IHDR byte parsing (bytes 16–23). When Pillow is available, use the re-opened image's `.size` for dimensions.

Dimension extraction failure (malformed header) in the pure-Python path is treated as a warning, not an error. When Pillow is available, `verify()` will catch malformed headers before the dimension step.

Imports: `logging`, `importlib.util`, `io.BytesIO`, `image_generation.exceptions`.

Deliverable: `image_generation/validation.py`

---

**Step 9 — `image_generation/metadata.py`**

Create the file. Implement `ImageMetadataRepository` with `__init__(self, folder: Path)` and `record(self, mode: str, model: str | None, results: list[dict]) -> dict | None`. Use atomic write (write-then-rename). Catch and log `OSError` without re-raising. **Return the assembled dict** (not `None`) on success so the service can embed it in `build_manifest.json`. The `mode` field in the written JSON accepts five values: `"gemini"`, `"manual"`, `"skipped"`, `"partial"`, `"failed"`.

Imports: `json`, `logging`, `pathlib`, `datetime`, `image_generation.exceptions`.

Deliverable: `image_generation/metadata.py`

---

**Step 10 — `image_generation/service.py`**

Create the file. Implement `ImageGenerationService` with:

- `__init__(self, config=None)`.
- `run(self, request: dict, folder: Path) -> dict` — includes total-budget guard using `time.monotonic()` and `config.total_timeout_secs`. When budget is exceeded at the start of loop iteration `i` (1-indexed), record the **current and all remaining** prompts as `status: "failed"`, `reason: "generation_budget_exceeded"`. Use `prompts[i - 1:]` with `start=i` to include the current prompt. Also emit a WARNING-level log that states how many images were attempted before the budget was exhausted:

  ```python
  attempted_count = i - 1
  logger.warning(
      f"Image generation total budget exceeded after {attempted_count} image(s); "
      f"marking remaining {len(prompts) - attempted_count} image(s) as failed."
  )
  for remaining_i, remaining_prompt in enumerate(prompts[i - 1:], start=i):
      results.append({...})
  break
  ```

  Using `prompts[i:]` is an off-by-one error that silently drops the prompt that triggered the budget check.

- Mode determination uses five values: `"gemini"`, `"manual"`, `"skipped"`, `"partial"`, `"failed"`:
  - All results `"ok"`: `provider.provider_name` (`"gemini"` or `"manual"`).
  - Mix of `"ok"` and `"failed"`/`"skipped"`: `"partial"`.
  - All results `"failed"` (loop ran, no successes): `"failed"`.
  - Empty results (empty prompts list, loop never ran): `"skipped"`.
  - Pre-flight stops (`_make_provider` returning early): `"skipped"` (returned directly by `_make_provider`).

- `_make_provider(self, request: dict)` — provider selection logic. Short-circuit for `None`/`"none"` returns immediately **without constructing any provider object**. Catches `GeminiDependencyError` from `GeminiImageProvider.__init__`.
- `_call_with_retry(self, provider, prompt: str, index: int) -> bytes` — retry loop with exponential backoff. `GeminiRateLimitError` and `GeminiTimeoutError` are both retried with the same `2**attempt` formula.
- `GeminiBillingError` caught in the per-image loop aborts all remaining images, logs `constants.MSG_BILLING_REQUIRED`, and returns early with mode `"skipped"`.
- Explicit assignment: `manifest_data = ImageMetadataRepository(folder).record(mode, model_id, results)` — `manifest_data` may be `None` on disk failure; handled by conditional inclusion in return dict.
- Uses `constants.MSG_NO_API_KEY` and `constants.MSG_BILLING_REQUIRED` from `image_generation.constants` for all acceptance-tested log messages.
- `image_generation_reason` is included in the return dict only when mode is `"skipped"`. It is **omitted** (not set to `None`) when mode is `"gemini"`, `"manual"`, `"partial"`, or `"failed"`.

Imports: `time`, `logging`, `pathlib`, `image_generation.config`, `image_generation.constants`, `image_generation.exceptions`, `image_generation.validation`, `image_generation.metadata`, `image_generation.providers.*`.

Deliverable: `image_generation/service.py`

---

**Step 11 — Package `__init__.py` files**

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

This `__init__.py` imports `gemini.py` at package-import time. Because `gemini.py` has no `google.genai` import at module level (only inside `__init__`), this is safe. Verify by importing the package with `google-genai` uninstalled and confirming no `ImportError`.

Deliverable: `image_generation/__init__.py`, `image_generation/providers/__init__.py`

---

### Wave 4 — VLAS Integration

**Step 12 — `validate_request()` extension in `local_builder.py`**

Add the `image_provider` and `manual_images` validation block to the existing `validate_request()` function, as specified in the design. The block is appended after the existing `illustration_prompts` validation. No existing validation code is modified.

The `manual_images` validation block **must include base64 syntax validation** for each item using `base64.b64decode(item, validate=True)`. An item that fails this check produces a 400 error with field `manual_images[N]` and issue `"must be a valid base64-encoded string"`. Do not perform image-byte validation (magic bytes, size, dimensions) in `validate_request()` — that is `ImageValidationService`'s responsibility.

```python
import base64 as _b64

# (inside validate_request, in the else branch for valid manual_images list)
for idx, item in enumerate(mi):
    if not isinstance(item, str) or not item.strip():
        errors.append({"field": f"manual_images[{idx}]",
                        "issue": "must be a non-empty base64 string"})
    else:
        try:
            _b64.b64decode(item, validate=True)
        except Exception:
            errors.append({"field": f"manual_images[{idx}]",
                            "issue": "must be a valid base64-encoded string"})
```

Deliverable: updated `local_builder.py` (`validate_request` function only)

---

**Step 13 — `build()` integration point in `local_builder.py`**

The integration requires **two separate edits** to `build()`:

**Edit A — image generation call block** (placed after the Mermaid SVG block and before `make_html()`):
```python
# --- Image generation (Phase 1) ---
image_result = None
if p.get("image_provider") not in (None, "none"):
    from image_generation import ImageGenerationService
    svc = ImageGenerationService()
    image_result = svc.run(p, folder)
    if image_result.get("image_generation_mode"):
        r["image_generation_mode"] = image_result["image_generation_mode"]
    if image_result.get("image_generation_reason"):
        r["image_generation_reason"] = image_result["image_generation_reason"]
    r["files"].extend(image_result.get("image_filenames", []))
    # NOTE: manifest["image_generation"] is added at Edit B below,
    # after the manifest dict is constructed.
```

**Edit B — manifest key addition** (placed after the `manifest = { ... }` dict is fully assembled at the "Fix 6 — build manifest" block):
```python
# Phase 1: add image_generation key to manifest if image generation ran
if image_result and image_result.get("manifest_data"):
    manifest["image_generation"] = image_result["manifest_data"]
```

**Critical:** Do NOT place Edit B at the same location as Edit A. The `manifest` variable is defined at the "Fix 6" block (confirmed in source), which is after `make_html()`. Placing `manifest["image_generation"] = ...` before the manifest dict is constructed causes `NameError: name 'manifest' is not defined`.

Deliverable: updated `local_builder.py` (`build` function only — two edits)

---

**Step 14 — `make_html()` changes in `local_builder.py`**

Add the `image_filenames: list[str] | None = None` parameter to `make_html()`. Implement `_render_illustration()` as a module-level helper. The helper's docstring must include the sentence: "If no matching filename is found in `image_filenames`, the text-prompt card fallback is used. This is correct and expected behaviour for partially-failed runs." Replace the `imgs` string assembly with the new helper call. Update the `make_html()` call site in `build()` to pass `image_result.get("image_filenames") if image_result else None`.

Deliverable: updated `local_builder.py` (`make_html` function and `_render_illustration` helper)

---

### Wave 5 — Testing

**Step 15 — Unit tests for `constants.py` and `config.py`**

Create `tests/phase1/test_config.py`. Test:
- Default values when no env vars are set.
- Each env var correctly overrides its field.
- Invalid `model` / `image_size` / `aspect_ratio` values fall back to defaults.
- API key read correctly; empty string treated as `None`.
- `get_config()` returns the same instance on repeated calls.
- `GEMINI_IMAGE_SIZE=8K` (invalid 2.x value) → `image_size` reset to `"1K"` with a warning.
- `GEMINI_IMAGE_MODEL=gemini-nano-banana-3` (absent from the 2.x model enum) → rejected with WARNING, default model used.
- `GEMINI_IMAGE_MODEL=gemini-2.5-flash-image` → rejected with WARNING, default model used (verify the legacy model is excluded).
- `constants.MSG_NO_API_KEY` and `constants.MSG_BILLING_REQUIRED` are non-empty strings (smoke test that the constants file exists and is importable without `google-genai` installed).

No external dependencies. Use `unittest.mock.patch.dict(os.environ, ...)`.

Deliverable: `tests/phase1/test_config.py`

---

**Step 16 — Unit tests for `validation.py`**

Create `tests/phase1/test_validation.py`. Test:
- Valid JPEG bytes pass.
- Valid PNG bytes pass.
- Bytes with wrong magic fail with `ImageValidationError`.
- Bytes shorter than 4096 fail.
- JPEG/PNG with header indicating dimensions < 128 fail.
- Dimension extraction failure (truncated header) produces a warning, not an error.
- Confirm `imghdr` is not imported anywhere in `validation.py` (search the source text).

Use hand-crafted byte strings; no real images required.

Deliverable: `tests/phase1/test_validation.py`

---

**Step 17 — Unit tests for `metadata.py`**

Create `tests/phase1/test_metadata.py`. Test:
- `record` writes `image_generation_metadata.json` with correct content.
- Atomic write: temp file is cleaned up after rename.
- `OSError` on write is caught and returns `None`.
- Returned dict matches what was written to disk (verify they are equal, not just the return value).
- `mode` field accepts all five values (`"gemini"`, `"manual"`, `"skipped"`, `"partial"`, `"failed"`).

Use `pytest tmp_path` fixture.

Deliverable: `tests/phase1/test_metadata.py`

---

**Step 18 — Unit tests for `ManualImageProvider`**

Create `tests/phase1/test_manual_provider.py`. Test:
- Valid base64 JPEG bytes: constructor succeeds, `generate(1)` returns bytes.
- Malformed base64: constructor raises `ManualImageError`.
- `generate` with out-of-bounds index raises `ManualImageError`.
- `provider_name` returns `"manual"`.

Deliverable: `tests/phase1/test_manual_provider.py`

---

**Step 19 — Unit tests for `NullImageProvider`**

Create `tests/phase1/test_null_provider.py`. Test:
- `generate` raises `ImageGenerationError`.
- `provider_name` returns `"null"`.

Deliverable: `tests/phase1/test_null_provider.py`

---

**Step 20 — Unit tests for `GeminiImageProvider` with mocks**

Create `tests/phase1/test_gemini_provider.py`. Test (all mocked — no real `google-genai` calls):

- Successful generate: mock SDK returns a response with `output_image.data` set; provider returns decoded bytes.
- `interaction.output_image` is `None`: raises `GeminiAPIError` with message containing `"no image data"`.
- `interaction.output_image.data` is `None`: same as above.
- `ImportError` on `google-genai` import raises `GeminiDependencyError`.
- SDK raises exception with `status_code=403` and `"billing not enabled"` in message → `GeminiBillingError`.
- SDK raises exception with `status_code=200` and `"billing"` in message → **must raise `GeminiAPIError`, not `GeminiBillingError`** (verifies the billing guard requires both keyword AND matching status).
- SDK raises exception with `status_code=403` and `"Permission denied"` in message → **must raise `GeminiAuthError`, not `GeminiBillingError`** (verifies `"permission"` is not a billing keyword).
- SDK raises exception with `status_code=403` without billing text → `GeminiAuthError`.
- SDK raises exception with `status_code=429` without billing text → `GeminiRateLimitError`.
- SDK raises exception with `status_code=429` and `"upgrade"` in message → `GeminiBillingError` (429 with billing language = billing restriction, not transient rate limit).
- SDK raises exception with `"timeout"` in message → `GeminiTimeoutError`.
- SDK raises unknown exception → `GeminiAPIError`.
- API key is never logged or included in exception messages (assert `config.api_key` does not appear in any log output or exception string).
- Verify that `google.api_core` is never imported by `gemini.py` (inspect `sys.modules` before and after provider construction with mocked SDK).

Use `unittest.mock.patch` for the `google.genai` lazy import.

Deliverable: `tests/phase1/test_gemini_provider.py`

---

**Step 21 — Unit tests for `ImageGenerationService`**

Create `tests/phase1/test_service.py`. Test (all mocked):
- `image_provider=None` returns dict without `image_generation_mode` key, empty `image_filenames`.
- `image_provider="none"` returns dict without `image_generation_mode` key, empty `image_filenames`.
- `image_provider="gemini"`, no API key: returns `mode="skipped"`, `reason="no_api_key"`; log contains `constants.MSG_NO_API_KEY`.
- `image_provider="gemini"`, mock provider succeeds for all prompts: mode `"gemini"`, correct filenames in return and on disk.
- `image_provider="gemini"`, first call returns `GeminiBillingError`: all images skipped, mode `"skipped"`, reason `"api_billing_required"`; log contains `constants.MSG_BILLING_REQUIRED`.
- `image_provider="gemini"`, first call succeeds, second fails: mode `"partial"`.
- `image_provider="gemini"`, all calls fail (generic `GeminiAPIError`, not billing): mode `"failed"`, no `image_generation_reason` key in return dict.
- `image_provider="manual"`, valid images: mode `"manual"`, correct filenames.
- Retry: `GeminiRateLimitError` on attempt 1, success on attempt 2 → mode `"gemini"`, single image.
- Retry exhausted: 3 `GeminiRateLimitError`s → image `"failed"`.
- Budget exceeded: mock provider sleeps long enough to trigger `total_timeout_secs`; remaining images (including the current prompt at the iteration where budget was exceeded) recorded as `"failed"` with `reason: "generation_budget_exceeded"`.
- Budget exceeded on first iteration: all prompts appear in `results` with `status: "failed"` (none are silently dropped).
- Budget exceeded mid-run: WARNING-level log is emitted that states how many images were attempted before the budget was exhausted.
- `rendering_mode` is not modified by any service call (checked: the returned dict contains no `rendering_mode` key).

Use `pytest tmp_path` for the folder argument.

Deliverable: `tests/phase1/test_service.py`

---

**Step 22 — Integration test for `local_builder.py` with image generation**

Create `tests/phase1/test_builder_image_integration.py`. Sends HTTP POST to `/build` with a mock `ImageGenerationService` patched in. Test:
- Request with no `image_provider`: response identical to Phase 0 (no `image_generation_mode` key, no `image_generation` in manifest).
- Request with `image_provider="none"`: same as above.
- Request with `image_provider="gemini"` + mock success: `image_generation_mode="gemini"` in response, filenames in `files`, `image_generation` key in manifest.
- Request with `image_provider="manual"` + valid base64: same structure, mode `"manual"`.
- Request with `image_provider="gemini"` + mock billing error: mode `"skipped"`, `reason="api_billing_required"` in response, `rendering_mode` unchanged.
- Request with `image_provider="gemini"` + all images failing generically: mode `"failed"` in response, no `image_generation_reason` key, `rendering_mode` unchanged.
- Request with invalid `image_provider` value: 400 response with validation error.
- Request with `image_provider="manual"` and no `manual_images`: 400 response.
- **Request with `image_provider="manual"` and `manual_images` containing syntactically invalid base64** → 400 response with `"error": "Validation failed"` and `details` containing `{"field": "manual_images[0]", "issue": "must be a valid base64-encoded string"}`. This test verifies that the base64 validation in `validate_request()` (Step 12) produces the documented 400 path.
- Verify `manifest["image_generation"]` is present in `build_manifest.json` when image generation ran (confirms Edit B from Step 13 is correctly placed after manifest construction).

Deliverable: `tests/phase1/test_builder_image_integration.py`

---

**Step 23 — Smoke test script (not automated CI)**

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

**Step 24 — Regression validation**

Run all three test suites to confirm no regressions:
```
python -m pytest test_outputs.py -v
python -m pytest test_regression.py -v
python automation/tests/test_full_cycle.py
```

All must pass with zero failures and zero errors. Fix any failures before proceeding to Wave 6.

Deliverable: passing test output (evidence in test_execution_report.md, Wave 6)

---

## Dependency

Add `google-genai` to `requirements.txt` (or create it if absent) as an optional dependency with the pinned version constraint (finding F-04):

```
# Optional: required for Gemini image generation (image_provider=gemini)
# 2.34.0 is the newest stable release in the 2.x line as of 2026-12-15
# (source: pypi.org/pypi/google-genai/json); the legacy 1.x Interactions
# schema is rejected live with HTTP 400.
google-genai>=2.34.0,<3
```

It must NOT be listed as a hard dependency that breaks the install when absent; the package is imported lazily. The `google-cloud-core` and `google-api-core` packages must NOT be added — exception mapping in `gemini.py` uses status codes and message strings, not `google.api_core` class instances.

**Install command for development:**
```bash
pip install "google-genai>=2.34.0,<3"
```

---

**Step 25 — Run integration tests with live builder before creating PR** *(finding F-06)*

Before creating the PR, the builder must be running on port 8765 and the full integration test suite must pass with zero skips:

```bash
# 1. Start the builder
python local_builder.py &

# 2. Wait for the builder to be ready
python -c "import urllib.request, time; [time.sleep(1) or urllib.request.urlopen('http://localhost:8765/health') for _ in range(10)]"

# 3. Run all Phase 1 tests including integration tests
python -m pytest tests/phase1/ -v

# 4. Verify: zero skips, zero failures, zero errors
```

**Expected:** All tests in `tests/phase1/` pass, including the previously-skipped:
- `tests/phase1/test_pipeline_integration.py` — HTTP integration (10 tests)
- `tests/phase1/test_regression_phase1.py` — Phase 0 contract regression (12 tests)

This step must be documented in the PR description with the unedited test output as evidence.

Deliverable: passing test output with zero skips (evidence in PR description)

---

## Review Response Notes (Revision 5)

| Finding | Action taken in this document |
|---|---|
| **F-04 (HIGH)** — SDK version constraint | Dependency section updated: `google-genai>=2.34.0,<3` with rationale, install command. Step 7 updated: `TypeError` fallback and `os.environ` mutation removed; direct `genai.Client(api_key=...)` with sanitised error wrapping. |
| **F-06 (MEDIUM)** — Integration testing plan | Step 25 added: run integration tests with live builder on port 8765 before creating PR; zero skips required. |
| **F-07 (MEDIUM)** — Image validation | Step 8 updated: Pillow-based full decode (`verify()`) when available; pure-Python truncation detection (IEND/EOI checks) when not; rejects corrupt-but-valid-header images. |
| **F-08 (MEDIUM)** — Environment safety | Step 7 updated: `_redact_key()` sanitisation before any exception wrapping; API key never in exception messages or logs. |

## Review Response Notes (Revision 4)

| Finding | Action taken in this document |
|---|---|
| **F-01 (HIGH)** — `"permission"` in billing keywords causes `GeminiAuthError` to be unreachable | Step 7 updated: `"permission"` removed from the billing keyword set. The keyword set constant is now `{"billing", "upgrade", "enable billing"}`. The correct and incorrect guard expressions are both shown with explanatory comments. Step 20 adds a new test case: `status_code=403`, message `"Permission denied"` → must raise `GeminiAuthError`, not `GeminiBillingError`. Step 15 adds a test that `gemini-2.5-flash-image` is rejected by the config allowlist. |
| **F-02 (HIGH)** — Timeout-retry × total-budget interaction undocumented | Step 10 updated: the total-budget guard pseudocode now includes the WARNING-level log stating how many images were attempted before the budget was exhausted. Step 21 adds a test case verifying this WARNING log is emitted when the budget is exceeded mid-run. |
| **F-03 (MEDIUM)** — `validate_request()` does not validate base64 syntax | Step 12 updated: the `manual_images` validation block now includes `base64.b64decode(item, validate=True)` per entry, with explicit code showing the try/except and the resulting error format. Step 22 adds an integration test: `manual_images` with invalid base64 → 400 with `"Validation failed"` and field `manual_images[0]`. |
| **F-04 (MEDIUM)** — `os.environ.setdefault` undocumented permanent mutation | Step 7 updated: `setdefault` replaced with `os.environ["GEMINI_API_KEY"] = config.api_key` (plain assignment). The step explicitly notes that this permanently mutates `os.environ` and that tests requiring `GEMINI_API_KEY` to be absent must use `unittest.mock.patch.dict(os.environ, clear=True)` for isolation. |
| **F-05 (NIT)** — `gemini-2.5-flash-image` exclusion unexplained | Step 3 updated: a commented constant `ALLOWED_MODELS` now explicitly names the exclusion with the reason. Step 15 adds a test verifying the legacy model is rejected. |
