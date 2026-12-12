# Phase 1 — Gemini Image Generation Integration: Design

**Project:** Visual Learning Automation Studio (VLAS)
**Phase:** 1 — Gemini Image Generation
**Technology stack:** Python 3.11+, `google-genai` SDK (optional), `local_builder.py` HTTP server
**Date:** 2025-07
**Revision:** 3 — addresses design review findings N-01 through N-05 (Revision 2 review)

---

## Overview

The image generation feature is implemented as a self-contained Python package, `image_generation/`, that sits alongside `local_builder.py` in the worktree root. `local_builder.py` calls into it after the Mermaid SVG step and before `make_html()`. The package is organised around a provider abstraction: `GeminiImageProvider`, `ManualImageProvider`, and `NullImageProvider` all implement `ImageGenerationProvider`. `ImageGenerationService` selects the right provider from the request and configuration, calls it with retry logic, and delegates image byte validation to `ImageValidationService` and result persistence to `ImageMetadataRepository`. `make_html()` receives the list of saved image filenames (or an empty list) and chooses between embedding `<img>` tags and the existing text-prompt fallback. The entire code path is guarded by an early return when no provider is requested, keeping all existing behaviour intact.

---

## API Choice: Python SDK over Direct HTTPS

The feasibility research (`gemini_api_feasibility.md`, Section 11) documents that the `google-genai` SDK handles authentication, the `Api-Revision` header, serialisation, and error mapping automatically. Direct HTTPS would require manual management of these concerns and provide no benefit for VLAS's use case. **The `google-genai` SDK is the chosen API layer.** The SDK encapsulates the Interactions API endpoint internally — VLAS code makes no direct HTTPS calls to `generativelanguage.googleapis.com`.

The package is imported lazily inside `GeminiImageProvider.__init__` so that the SDK's absence does not break any import at startup. If `google-genai` is not installed, `GeminiImageProvider` raises `GeminiDependencyError` at construction time, allowing `ImageGenerationService` to fall back gracefully.

---

## Directory Structure

```
image_generation/
    __init__.py               # re-exports ImageGenerationService
    config.py                 # reads env vars, returns ImageGenerationConfig dataclass
    constants.py              # acceptance-tested log message strings as named constants
    exceptions.py             # domain exceptions
    validation.py             # ImageValidationService
    metadata.py               # ImageMetadataRepository
    service.py                # ImageGenerationService (orchestrator)
    providers/
        __init__.py           # re-exports all providers
        base.py               # ImageGenerationProvider protocol
        gemini.py             # GeminiImageProvider
        manual.py             # ManualImageProvider
        null_provider.py      # NullImageProvider
```

---

## Component Specifications

### `image_generation/constants.py`

Defines all acceptance-tested log message strings as named constants. Both `service.py` and the acceptance criteria reference these constants, so wording changes cannot silently break tests.

```python
# image_generation/constants.py

# Acceptance-tested log strings — do NOT paraphrase these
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

No other logic lives in this file. `MSG_DEPENDENCY_MISSING` is defined for canonical reference by `service.py` but is not part of automated acceptance testing (see REQ-19).

---

### `image_generation/exceptions.py`

All domain exceptions inherit from a common base `ImageGenerationError(Exception)`. Defined exceptions:

| Exception | When raised |
|---|---|
| `ImageGenerationError` | Base class; never raised directly |
| `GeminiDependencyError(ImageGenerationError)` | `google-genai` not installed |
| `GeminiAuthError(ImageGenerationError)` | API key rejected (HTTP 401/403, no billing language) |
| `GeminiBillingError(ImageGenerationError)` | Billing not enabled (error message contains billing language AND matching HTTP status) |
| `GeminiRateLimitError(ImageGenerationError)` | Transient rate limit (HTTP 429, retryable) |
| `GeminiTimeoutError(ImageGenerationError)` | Request exceeded 90-second timeout |
| `GeminiAPIError(ImageGenerationError)` | Any other non-retryable API error; carries `status_code` and `message` |
| `ImageValidationError(ImageGenerationError)` | Returned bytes fail magic-byte, size, or dimension check |
| `ManualImageError(ImageGenerationError)` | Supplied base64 is malformed or decoded bytes fail validation |

The distinction between `GeminiBillingError` and `GeminiRateLimitError` is determined by inspecting both the HTTP status code and the error message string. A billing error requires **both** billing-related language in the message **and** a matching HTTP status code. A `429` without billing language is a retryable rate-limit error. See the error mapping code in the `GeminiImageProvider` section for the exact parenthesised guard expression.

---

### `image_generation/config.py`

Reads environment variables at startup into a frozen dataclass `ImageGenerationConfig`. All values are optional; defaults are applied.

```python
@dataclass(frozen=True)
class ImageGenerationConfig:
    api_key: str | None           # GEMINI_API_KEY; None if not set or empty
    model: str                    # GEMINI_IMAGE_MODEL; default "gemini-nano-banana-3"
    image_size: str               # GEMINI_IMAGE_SIZE; default "1K"
    aspect_ratio: str             # GEMINI_IMAGE_ASPECT_RATIO; default "4:3"
    max_retries: int              # GEMINI_IMAGE_MAX_RETRIES; default 3
    request_timeout_secs: int     # GEMINI_IMAGE_TIMEOUT_SECS; default 90
    total_timeout_secs: int       # GEMINI_IMAGE_TOTAL_TIMEOUT_SECS; default 300
```

**Validation in `config.py`:**

- `model` must be in `{"gemini-nano-banana-3", "gemini-nano-banana-2.1", "gemini-3.1-flash-image", "gemini-3.1-flash-lite-image", "gemini-3-pro-image"}`. An unrecognised value is logged at WARNING and replaced with the default.
- `image_size` must be in `{"1K", "2K", "4K", "8K"}`. Invalid value → WARNING, reset to `"1K"`.
- `aspect_ratio` must be in `{"1:1", "4:3", "16:9", "3:2", "2:3", "3:4", "4:5", "5:4", "9:16", "21:9"}`. Invalid value → WARNING, reset to `"4:3"`.
- `max_retries` and `request_timeout_secs` and `total_timeout_secs` are parsed as `int`; non-integer values fall back to defaults silently.
- **Cross-validation:** After individual field validation, if `image_size == "8K"` and `model != "gemini-nano-banana-3"`, log a WARNING and reset `image_size` to `"4K"`. Exact log message: `f"GEMINI_IMAGE_SIZE=8K is only supported by gemini-nano-banana-3; resetting image_size to '4K' (current model: {model})"`.

The API key is never logged, printed, or included in any exception message. Any log line that might reference it uses `"[REDACTED]"`.

A module-level `get_config()` function returns a cached `ImageGenerationConfig` instance. Tests override configuration by passing an explicit `ImageGenerationConfig` to `ImageGenerationService`.

---

### `image_generation/providers/base.py` — `ImageGenerationProvider`

```python
from typing import Protocol, runtime_checkable

@runtime_checkable
class ImageGenerationProvider(Protocol):
    def generate(self, prompt: str, index: int) -> bytes:
        """Generate image bytes for the given prompt.

        Parameters
        ----------
        prompt : str
            The illustration prompt text.
        index : int
            1-based position in the prompts list (used for logging and naming).

        Returns
        -------
        bytes
            Raw image bytes (JPEG or PNG). Caller is responsible for saving.

        Raises
        ------
        ImageGenerationError subclass on any failure.
        """
        ...

    @property
    def provider_name(self) -> str:
        """Short identifier used in manifest and logs: "gemini", "manual", "null"."""
        ...
```

Using `Protocol` (structural subtyping) rather than an ABC lets all three providers be tested in isolation without an import chain through `base.py`.

---

### `image_generation/providers/gemini.py` — `GeminiImageProvider`

> **Important:** No `google.genai` import may appear at module level in this file. The import must be inside `__init__` only. Any module-level import of `google.genai` silently breaks the lazy-import protection.

**Constructor** `__init__(self, config: ImageGenerationConfig)`:

1. Attempts `from google import genai` inside the constructor body. Raises `GeminiDependencyError` if the import fails.
2. Constructs `genai.Client()` using `config.api_key`. The SDK's `Client` constructor accepts `api_key` as a keyword argument according to the SDK documentation (confirmed in feasibility research Section 11, where the env-var-free example uses `genai.Client()` with no args, implying the constructor does accept explicit credentials). Guard the construction:
   ```python
   try:
       self._client = genai.Client(api_key=config.api_key)
   except TypeError:
       # SDK version does not accept api_key kwarg; fall back to env var
       import os as _os
       _os.environ.setdefault("GEMINI_API_KEY", config.api_key)
       self._client = genai.Client()
   ```
   If this secondary construction also raises, wrap the exception in `GeminiDependencyError` with a message describing the SDK version incompatibility.
3. Stores `config.model`, `config.image_size`, `config.aspect_ratio`.

**`generate(self, prompt: str, index: int) -> bytes`**:

1. Calls:
   ```python
   interaction = self._client.interactions.create(
       model=self._model,
       input=prompt,
       response_format={
           "type": "image",
           "mime_type": "image/jpeg",
           "aspect_ratio": self._aspect_ratio,
           "image_size": self._image_size,
       },
   )
   ```
2. Guards the response — the model may return a text-only or refusal response:
   ```python
   if interaction.output_image is None or interaction.output_image.data is None:
       raise GeminiAPIError(
           message="API returned no image data (model may have refused the prompt)",
           status_code=None,
       )
   ```
3. Decodes with `base64.b64decode(interaction.output_image.data)` and returns the raw bytes.
4. All SDK/HTTP exceptions are translated to domain exceptions (see error mapping below).
5. Retry logic lives in `ImageGenerationService`, not here — this method makes exactly one attempt.

**Error mapping (status-code and message-string based — no `google.api_core` imports):**

The `google-genai` SDK does not use `google.api_core.exceptions` (that module belongs to `google-cloud-core`, a separate package). Error mapping is performed by inspecting `getattr(exc, "status_code", None)`, `getattr(exc, "code", None)`, and `str(exc).lower()`:

```python
except Exception as exc:
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    message = str(exc).lower()

    # Billing errors: billing/upgrade/permission language AND matching HTTP status.
    # Parentheses are required — 'and' binds tighter than 'or' in Python.
    if (("billing" in message or "upgrade" in message or "permission" in message)
            and status in (401, 403, 429)):
        raise GeminiBillingError(str(exc)) from exc

    # Auth errors: 401/403 without billing language
    if status in (401, 403) or "unauthenticated" in message or "unauthorized" in message:
        raise GeminiAuthError(str(exc)) from exc

    # Rate limit: 429 without billing language
    if status == 429:
        raise GeminiRateLimitError(str(exc)) from exc

    # Timeout
    if status == 408 or isinstance(exc, TimeoutError) or "timeout" in message or "deadline" in message:
        raise GeminiTimeoutError(str(exc)) from exc

    # Fallback
    raise GeminiAPIError(message=str(exc), status_code=status) from exc
```

**Critical: the outer parentheses on the billing guard are required.** Without them, Python's operator precedence (`and` binds tighter than `or`) parses the condition as `("billing" in message) or ("upgrade" in message) or ("permission" in message and status in (401, 403, 429))`, which raises `GeminiBillingError` for any error mentioning "billing" or "upgrade" regardless of its HTTP status — including retryable rate-limit errors whose message text happens to mention quota upgrade paths.

The `generate` method never swallows exceptions: it always either returns bytes or raises a domain exception.

**`provider_name`**: `"gemini"`

---

### `image_generation/providers/manual.py` — `ManualImageProvider`

**Constructor** `__init__(self, images: list[str])`:
- `images` is the list of base64 strings from the request's `manual_images` field.
- Each entry is decoded eagerly at construction time with `base64.b64decode` and stored as `list[bytes]`.
- Malformed base64 raises `ManualImageError` immediately (fail fast before any build work starts).

**`generate(self, prompt: str, index: int) -> bytes`**:
- Returns `self._images[index - 1]` if the index is within bounds.
- If `index > len(self._images)`, raises `ManualImageError(f"No manual image supplied for prompt index {index}")`. The service treats this as a per-image failure (non-fatal).

**`provider_name`**: `"manual"`

---

### `image_generation/providers/null_provider.py` — `NullImageProvider`

**`generate(self, prompt: str, index: int) -> bytes`**: Always raises `ImageGenerationError("Image generation is disabled")`.

**`provider_name`**: `"null"`

This provider exists as a named type for cases where code paths require a provider reference (e.g., testing). The service does **not** construct `NullImageProvider` in its normal `"none"` / absent short-circuit path — it exits before constructing any provider at all.

---

### `image_generation/validation.py` — `ImageValidationService`

A stateless service (all methods are class methods or static). Called by `ImageGenerationService` after receiving bytes from any provider.

**`validate(cls, data: bytes) -> None`**:
Raises `ImageValidationError` with a descriptive message if any check fails:

1. **Magic bytes:** first 3 bytes == `b'\xff\xd8\xff'` (JPEG) or first 4 bytes == `b'\x89PNG'` (PNG). Fail message: `"Unrecognised image format (expected JPEG or PNG magic bytes)"`.
2. **Minimum size:** `len(data) >= 4096`. Fail message: `f"Image too small ({N} bytes); minimum is 4096 bytes"`.
3. **Pixel dimensions:** Pure-Python header parsing only — the standard library `imghdr` module is NOT used (it was removed in Python 3.13). For JPEG: scan for SOF0 (marker `0xFFC0`) and SOF2 (marker `0xFFC2`) segments to extract height and width. For PNG: read width from bytes 16–19 and height from bytes 20–23 (big-endian uint32). Both width and height must be >= 128. Fail message: `f"Image dimensions too small ({W}×{H}); minimum is 128×128"`.

**Implementation note on dimensions:** If dimension extraction fails (malformed or truncated header), the validation passes with a WARNING-level log. This is a deliberate trade-off: corrupted-but-large-enough files are caught by the magic byte check, not the dimension check.

---

### `image_generation/metadata.py` — `ImageMetadataRepository`

Responsible for writing `image_generation_metadata.json` to the build output folder.

**Constructor** `__init__(self, folder: Path)`: stores the output folder path.

**`record(self, mode: str, model: str | None, results: list[dict]) -> dict | None`**:
- Assembles the metadata dict:
  ```json
  {
    "timestamp": "<ISO-8601 UTC>",
    "mode": "gemini | manual | skipped | partial | failed",
    "model": "gemini-nano-banana-3 | null",
    "images": [
      {
        "index": 1,
        "prompt": "...",
        "filename": "illustration_1.jpg",
        "status": "ok | failed | skipped",
        "reason": null,
        "size_bytes": 12345
      }
    ]
  }
  ```
- Writes the file atomically: write to `image_generation_metadata.json.tmp`, then rename to `image_generation_metadata.json`. This prevents a partially-written file if the process is interrupted.
- **Returns the assembled dict** so `ImageGenerationService` can embed it in the main `build_manifest.json`.

**Error handling:** If the file write fails (e.g., disk full), the exception is caught, logged at WARNING level, and the method returns `None`. The build must not fail because metadata could not be written. `service.run` handles `None` from `record()` by omitting the `manifest_data` key from its return dict.

---

### `image_generation/service.py` — `ImageGenerationService`

The orchestrator. Called once per build by `local_builder.py`.

**Constructor** `__init__(self, config: ImageGenerationConfig | None = None)`:
- If `config` is `None`, calls `get_config()`.
- Stores config; does not create a provider yet (provider is created per-call in `run`).

**`run(self, request: dict, folder: Path) -> dict`**:

```
request keys used:
  image_provider: "gemini" | "manual" | "none" | absent
  manual_images: list[str] | absent
  content.illustration_prompts: list[str]
```

Returns a result dict:
```json
{
  "image_generation_mode": "gemini | manual | skipped | partial | failed",
  "image_generation_reason": "no_api_key | api_billing_required | dependency_missing | null",
  "image_filenames": ["illustration_1.jpg", ...],
  "manifest_data": { ... }
}
```
`image_generation_reason` is set only when mode is `"skipped"`. It is omitted when mode is `"gemini"`, `"manual"`, `"partial"`, or `"failed"` — in those cases the per-image `reason` fields in the manifest carry any needed explanation.

**Provider selection logic (implemented in `_make_provider`):**

```
image_provider = request.get("image_provider")

# Short-circuit: no provider requested — return immediately without constructing any provider
if image_provider is None or image_provider == "none":
    return {"image_filenames": [], "manifest_data": None}
    # NOTE: image_generation_mode is NOT set in this return dict (backward compat)

elif image_provider == "manual":
    provider = ManualImageProvider(request["manual_images"])

elif image_provider == "gemini":
    if config.api_key is None:
        logger.warning(constants.MSG_NO_API_KEY)
        return {
            "image_generation_mode": "skipped",
            "image_generation_reason": "no_api_key",
            "image_filenames": [],
            "manifest_data": None,
        }
    provider = GeminiImageProvider(config)

else:
    raise ValueError(f"Unknown image_provider value: {image_provider!r}")
```

If `GeminiImageProvider.__init__` raises `GeminiDependencyError`, `_make_provider` catches it, logs `constants.MSG_DEPENDENCY_MISSING`, and returns a skipped-result dict with `image_generation_reason: "dependency_missing"`.

**Total budget guard:**

Before the per-image loop, `service.run()` records `start_time = time.monotonic()`. At the start of each loop iteration, before making any API call:

```python
if time.monotonic() - start_time > self._config.total_timeout_secs:
    # Mark the current prompt AND all remaining prompts as failed.
    # Use prompts[i - 1:] with start=i to include the current prompt
    # (i is 1-indexed from enumerate(prompts, start=1), so i-1 is the
    # 0-indexed position of the current prompt in the list).
    for remaining_i, remaining_prompt in enumerate(prompts[i - 1:], start=i):
        results.append({
            "index": remaining_i,
            "prompt": remaining_prompt,
            "filename": None,
            "status": "failed",
            "reason": "generation_budget_exceeded",
            "size_bytes": None,
        })
    break
```

**Why `prompts[i - 1:]` and not `prompts[i:]`:** The outer loop uses `enumerate(prompts, start=1)`, so `i` is 1-indexed. When budget is exceeded at the start of iteration `i`, the current prompt (at 0-indexed position `i - 1`) has not yet been appended to `results`. `prompts[i:]` would start from the **next** prompt, silently dropping the prompt that triggered the budget check from the results list. `prompts[i - 1:]` correctly starts from the current prompt.

**Per-image loop:**
```python
results = []
image_filenames = []
for i, prompt in enumerate(prompts, start=1):
    # budget check here (see above)
    try:
        raw = self._call_with_retry(provider, prompt, i)
        ImageValidationService.validate(raw)
        ext = "jpg" if raw[:3] == b'\xff\xd8\xff' else "png"
        filename = f"illustration_{i}.{ext}"
        (folder / filename).write_bytes(raw)
        results.append({"index": i, "prompt": prompt, "filename": filename,
                        "status": "ok", "reason": None, "size_bytes": len(raw)})
        image_filenames.append(filename)
    except GeminiBillingError as exc:
        # Non-retryable: cancel all remaining images
        logger.error(constants.MSG_BILLING_REQUIRED)
        results.append({"index": i, "prompt": prompt, "filename": None,
                        "status": "skipped", "reason": "api_billing_required",
                        "size_bytes": None})
        for remaining_i, remaining_prompt in enumerate(prompts[i:], start=i + 1):
            results.append({"index": remaining_i, "prompt": remaining_prompt,
                            "filename": None, "status": "skipped",
                            "reason": "api_billing_required", "size_bytes": None})
        # Write metadata and return early
        manifest_data = ImageMetadataRepository(folder).record("skipped", model, results)
        return {
            "image_generation_mode": "skipped",
            "image_generation_reason": "api_billing_required",
            "image_filenames": [],
            "manifest_data": manifest_data,
        }
    except OSError as exc:
        results.append({"index": i, "prompt": prompt, "filename": None,
                        "status": "failed", "reason": f"disk_write_error: {exc}",
                        "size_bytes": None})
    except ImageGenerationError as exc:
        results.append({"index": i, "prompt": prompt, "filename": None,
                        "status": "failed", "reason": str(exc), "size_bytes": None})
```

**Mode determination (after the loop):**

```
ok_count    = number of results with status "ok"
other_count = number of results with status "failed" or "skipped"

if ok_count > 0 and other_count == 0:
    mode = provider.provider_name   # "gemini" or "manual"
elif ok_count > 0 and other_count > 0:
    mode = "partial"
elif ok_count == 0 and other_count > 0:
    # Determine whether the loop actually engaged (made API calls)
    # or was cut short before any call.
    # If we reach this point in service.run(), the loop always ran
    # (pre-flight skips return before the loop). So all-failed means
    # the system did engage but produced nothing.
    mode = "failed"
else:
    # Empty prompts list — no loop iterations
    mode = "skipped"
```

The `"failed"` mode is distinct from `"skipped"`:
- `"skipped"` — the generation system returned from `_make_provider` before the loop started (no API calls were made).
- `"failed"` — the loop ran and made API calls, but every individual call failed.

**After the loop:**

```python
model_id = config.model if image_provider == "gemini" else None
manifest_data = ImageMetadataRepository(folder).record(mode, model_id, results)
return {
    "image_generation_mode": mode,
    "image_filenames": image_filenames,
    "manifest_data": manifest_data,   # None if record() failed
}
```

**`_call_with_retry(self, provider, prompt: str, index: int) -> bytes`**:
```
for attempt in range(max_retries + 1):
    try:
        return provider.generate(prompt, index)
    except GeminiRateLimitError:
        if attempt == max_retries:
            raise
        time.sleep(min(2**attempt, 60))
    except GeminiTimeoutError:
        if attempt == max_retries:
            raise
        time.sleep(min(2**attempt, 60))
    except (GeminiBillingError, GeminiAuthError, GeminiAPIError, ManualImageError):
        raise   # non-retryable
```

**Testability:** `ImageGenerationService` accepts `config` via constructor injection. Provider creation is factored into `_make_provider(request)` which tests can monkeypatch. `ImageValidationService` can be injected as a constructor argument for unit tests that want to bypass validation.

---

## Integration Points in `local_builder.py`

### After Mermaid SVG, before `make_html()`

Insert the following block in the `build()` function, after the Mermaid SVG block and before the `index.html` write. The `manifest` variable does not exist at this point in `local_builder.py` — it is constructed later at the "Fix 6 — build manifest" block. **Do not assign `manifest["image_generation"]` here.**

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
    # NOTE: manifest["image_generation"] is added below,
    # after the manifest dict is constructed (see manifest construction site).
```

The import is deferred inside the `if` block, so the `image_generation` package is never imported when `image_provider` is absent. This zero-overhead path guarantees that existing callers see no change in behaviour or timing.

### Manifest construction site (after `manifest = { ... }` block)

At the existing "Fix 6 — build manifest" block in `build()`, after the `manifest = { ... }` dict is fully assembled, add the image generation key:

```python
# Phase 1: add image_generation key to manifest if image generation ran
if image_result and image_result.get("manifest_data"):
    manifest["image_generation"] = image_result["manifest_data"]
```

This placement is mandatory. The `manifest` variable does not exist before this point — inserting the assignment anywhere earlier causes `NameError: name 'manifest' is not defined`.

### `validate_request()` extension

**Validation of `image_provider` and `manual_images`** is added to `validate_request()` in `local_builder.py`:

```python
# image_provider (optional)
image_provider = p.get("image_provider")
if image_provider is not None:
    if image_provider not in ("gemini", "manual", "none"):
        errors.append({"field": "image_provider",
                        "issue": "must be 'gemini', 'manual', or 'none'"})
    if image_provider == "manual":
        mi = p.get("manual_images")
        if mi is None:
            errors.append({"field": "manual_images",
                            "issue": "required when image_provider is 'manual'"})
        elif not isinstance(mi, list):
            errors.append({"field": "manual_images", "issue": "must be a list"})
        elif len(mi) == 0:
            errors.append({"field": "manual_images",
                            "issue": "must contain at least one image"})
        elif len(mi) > 20:
            errors.append({"field": "manual_images",
                            "issue": "must not exceed 20 images"})
        else:
            for idx, item in enumerate(mi):
                if not isinstance(item, str) or not item.strip():
                    errors.append({"field": f"manual_images[{idx}]",
                                    "issue": "must be a non-empty base64 string"})
```

**Image-byte validation** (magic bytes, size, dimensions) is **not** performed by `validate_request()`. It occurs per-image inside `service.run()` via `ImageValidationService.validate()`. Failures there result in `status: "failed"`, `reason: "invalid_image"` in the manifest, not a 400 response. The input validation table below reflects this boundary.

### `make_html()` changes

`make_html(p, folder)` gains a third parameter `image_filenames: list[str] | None = None`. The existing call site in `build()` is updated to pass the list from `image_result` (or `None` when no images were generated).

The "Illustration prompts" section is rewritten using a `_render_illustration` module-level helper:

```python
def _render_illustration(i, prompt, folder, image_filenames):
    """Return an <article> for one illustration prompt.

    If no matching filename is found in image_filenames (e.g., that image
    failed), the text-prompt card fallback is used. This is correct and
    expected behaviour for partially-failed runs — it is not an error.
    """
    fname = None
    if image_filenames:
        for name in image_filenames:
            if name == f"illustration_{i}.jpg" or name == f"illustration_{i}.png":
                fname = name
                break
    if fname and (folder / fname).exists():
        return (
            '<article>'
            f'<figure><img src="{e(fname)}" alt="{e(prompt)}" '
            'style="max-width:100%;border-radius:6px;" loading="lazy">'
            f'<figcaption style="font-size:10px;color:#475569">{e(prompt)}</figcaption>'
            '</figure></article>'
        )
    # fallback: existing text card (also used when image_filenames is None or empty)
    return (
        '<article><h3>Image prompt ' + str(i) + '</h3>'
        '<p>' + e(prompt) + '</p></article>'
    )
```

The existing `imgs` string assembly is replaced with:

```python
imgs = "".join(
    _render_illustration(i + 1, x, folder, image_filenames)
    for i, x in enumerate(c["illustration_prompts"])
)
```

The `make_html()` call site in `build()` is updated:

```python
(folder / "index.html").write_text(
    make_html(p, folder, image_result.get("image_filenames") if image_result else None),
    encoding="utf-8"
)
```

The function signature change is backward-compatible because `image_filenames` defaults to `None`.

---

## `build_manifest.json` Additions

The `image_generation` key is added to the manifest dict inside `build()` **after the manifest dict is constructed and after the service returns**, before the manifest is written to disk. See the "Manifest construction site" section above for the placement rule.

```json
{
  "execution_id": "...",
  "topic": "...",
  "timestamp": "...",
  "rendering_mode": "full",
  "image_generation": {
    "mode": "gemini",
    "model": "gemini-nano-banana-3",
    "images": [
      { "index": 1, "prompt": "...", "filename": "illustration_1.jpg",
        "status": "ok", "reason": null, "size_bytes": 45231 }
    ]
  },
  "artifacts": { ... },
  "warnings": [],
  "errors": []
}
```

The key is absent when `image_provider` is `None` or `"none"` (preserving exact Phase 0 manifest schema).

---

## Edge Cases

**`image_provider=gemini` but `google-genai` not installed:**
`GeminiImageProvider.__init__` raises `GeminiDependencyError`. `_make_provider` catches this, logs `constants.MSG_DEPENDENCY_MISSING`, and returns a skipped-result dict with `image_generation_reason: "dependency_missing"`. The build continues.

**Empty `illustration_prompts` list:**
`service.run` iterates over an empty list, the loop body never executes, `results = []`, and mode is `"skipped"` (empty prompts — no loop iterations). `image_generation_metadata.json` is written with an empty `images` list. No error.

**`manual_images` list shorter than `illustration_prompts`:**
`ManualImageProvider.generate` raises `ManualImageError` for the out-of-bounds indices. The service records those as `status: "failed"`, `reason: "no_manual_image_for_index"`. Successfully supplied images are stored. Mode is `"partial"`.

**Disk write failure for an image:**
If `(folder / filename).write_bytes(raw)` raises `OSError`, the exception is caught in the per-image loop, the image is recorded as `status: "failed"`, `reason: f"disk_write_error: {msg}"`, and the loop continues.

**`rendering_mode` protection:**
The `rendering_mode` calculation in `build()` reads `r["rendered"]["architecture_svg"]`, `png_ok`, and `pdf_ok`. None of these are modified by the image generation code path. The image generation result is written to `r["image_generation_mode"]` and `r["image_generation_reason"]` (separate keys). REQ-7 is enforced structurally: the two code paths do not share variables.

**GeminiBillingError on the first image:**
`service.run` catches `GeminiBillingError` from `_call_with_retry`, immediately marks the current and all remaining images as `skipped / api_billing_required`, logs `constants.MSG_BILLING_REQUIRED`, writes metadata, and returns mode `"skipped"`. No further API calls are made.

**Total budget exceeded on first iteration:**
When budget is exceeded at `i=1` (1-indexed), `prompts[i - 1:] = prompts[0:]` captures all prompts including the current one. This is the correct behaviour — none have been attempted yet.

**Budget exceeded mid-run with some successes:**
If budget is exceeded at `i=3` after two successful images, `prompts[i - 1:] = prompts[2:]` records prompts 3 onwards as `"failed"`. Mode is `"partial"` (successes at indices 1, 2; failures at indices 3+).

**All images fail (generic errors, not billing):**
Mode is `"failed"`. `image_generation_reason` is not set (omitted from return dict). The per-image `reason` fields in the manifest carry the individual error messages. `image_generation_metadata.json` is written.

**Model returns no image data:**
If `interaction.output_image is None` or `interaction.output_image.data is None`, `GeminiAPIError` is raised with message `"API returned no image data (model may have refused the prompt)"`. This is treated as a per-image failure — the loop continues to the next prompt.

**SDK constructor `api_key` incompatibility:**
If `genai.Client(api_key=config.api_key)` raises `TypeError`, the fallback sets `os.environ.setdefault("GEMINI_API_KEY", config.api_key)` and retries `genai.Client()`. If that also fails, the exception is wrapped in `GeminiDependencyError`.

**Billing error with "upgrade" in message, HTTP 429:**
The `429` with "upgrade" text matches `("upgrade" in message) and (status in (401, 403, 429))` → `GeminiBillingError`. This is correct: a 429 that explicitly references billing/upgrade is a billing restriction, not a transient rate limit.

**Rate-limit error (429) with text "quota exceeded, upgrade to increase rate limits":**
This message contains "upgrade" AND status is 429, so it matches the billing guard. This is intentional: when the API signals that the quota requires a plan upgrade, it is a billing limitation. A pure transient rate limit (429 without billing language) would not match and would be correctly classified as `GeminiRateLimitError`.

---

## Error Handling Summary

| Operation | Failure condition | Recoverable? | Caller receives | Logged at |
|---|---|---|---|---|
| `get_config()` | Invalid env var values | Yes (uses default) | Config with defaults | WARNING |
| `get_config()` | `8K` size + non-NB3 model | Yes (resets size to 4K) | Config with corrected values | WARNING |
| `GeminiImageProvider.__init__` | `google-genai` not installed | Yes (service catches) | `GeminiDependencyError` | ERROR |
| `GeminiImageProvider.__init__` | SDK Client constructor fails | Yes (service catches) | `GeminiDependencyError` | ERROR |
| `GeminiImageProvider.generate` | No image in response | Per-image failure | `GeminiAPIError` | WARNING |
| `GeminiImageProvider.generate` | Auth error | Per-image failure | `GeminiAuthError` | ERROR |
| `GeminiImageProvider.generate` | Billing not enabled (billing language AND 401/403/429) | Aborts all remaining | `GeminiBillingError` | ERROR |
| `GeminiImageProvider.generate` | Rate limit (429 without billing language) | Yes (retried up to max_retries) | `GeminiRateLimitError` after exhaustion | WARNING per retry |
| `GeminiImageProvider.generate` | Timeout | Yes (retried) | `GeminiTimeoutError` after exhaustion | WARNING per retry |
| `service.run` | Total budget exceeded | Per-image failure for remaining | Mode `"partial"` or `"failed"` | WARNING |
| `ImageValidationService.validate` | Bad magic bytes / too small / tiny dims | Per-image failure | `ImageValidationError` | WARNING |
| `ManualImageProvider.__init__` | Malformed base64 | No (request 400) | `ManualImageError` → validation error | — |
| `ManualImageProvider.generate` | Index out of bounds | Per-image failure | `ManualImageError` | WARNING |
| `ImageMetadataRepository.record` | Disk write failure | Yes | Returns `None` | WARNING |
| `(folder / filename).write_bytes` | Disk full or permission | Per-image failure | Caught, recorded as failed | WARNING |
| `ImageGenerationService.run` | Unknown `image_provider` value | No (request 400) | Surfaced as validation error | — |

---

## Input Validation Rules

| Field | Type | Required | Limits | Validation layer | On failure |
|---|---|---|---|---|---|
| `image_provider` | string | No | One of `"gemini"`, `"manual"`, `"none"` | `validate_request()` | 400 validation error |
| `manual_images` | list of strings | Conditional (required if `image_provider == "manual"`) | 1–20 items | `validate_request()` | 400 validation error |
| Each `manual_images[i]` | string | Yes (if list present) | Non-empty string; syntactically valid base64 is assumed — `validate_request()` checks `isinstance(item, str) and item.strip()` only | `validate_request()` | 400 validation error |
| Image bytes (decoded `manual_images[i]`) | bytes | — | Magic bytes, ≥4096 bytes, ≥128×128 px | `ImageValidationService` inside `service.run()` | Per-image `status: "failed"`, `reason: "invalid_image"` in manifest — not a 400 response |
| `GEMINI_API_KEY` env | string | No | Non-empty when set | `config.py` | Treated as absent if empty string |
| `GEMINI_IMAGE_MODEL` env | string | No | Allowlist of 5 model IDs | `config.py` | WARNING, default used |
| `GEMINI_IMAGE_SIZE` env | string | No | `{"1K","2K","4K","8K"}` | `config.py` | WARNING, default used |
| `GEMINI_IMAGE_SIZE` + `GEMINI_IMAGE_MODEL` | cross-field | — | `8K` only valid for `gemini-nano-banana-3` | `config.py` cross-validation | WARNING, size reset to `"4K"` |
| `GEMINI_IMAGE_ASPECT_RATIO` env | string | No | Allowlist of 10 ratios | `config.py` | WARNING, default used |

---

## Testability Notes

**Unit-testable in isolation (no HTTP, no disk):**
- `ImageValidationService.validate` — parametrised with crafted byte strings.
- `config.get_config()` — parametrised via `os.environ` patching; also tests 8K cross-validation.
- `ManualImageProvider` — constructed with a list of test-encoded bytes.
- `NullImageProvider` — trivial; confirms it raises `ImageGenerationError`.
- `ImageMetadataRepository.record` — constructed with a `tmp_path` fixture; tests atomic write and OSError handling.
- `ImageGenerationService._make_provider` — with a monkeypatched `GeminiImageProvider`; tests all provider selection paths including budget-exceeded.
- `GeminiImageProvider` error mapping — confirm that the billing guard with parentheses correctly requires both keyword-in-message AND status-in-set before raising `GeminiBillingError`. Test: mock exception with `status=200` and `"billing"` in message → must raise `GeminiAPIError`, not `GeminiBillingError`.

**Integration-testable with mock provider:**
- `ImageGenerationService.run` with a stub `ImageGenerationProvider` that returns fixture bytes or raises domain exceptions, combined with a real `tmp_path` folder.
- Mode determination for all five modes (`"gemini"`, `"manual"`, `"skipped"`, `"partial"`, `"failed"`).

**Requires real API key (smoke test only, not in CI):**
- `tests/phase1/smoke_gemini.py` — calls `GeminiImageProvider.generate` with a real key, checks that returned bytes pass `ImageValidationService.validate`.

---

## Review Response Notes (Revision 3)

| Finding | Action taken |
|---|---|
| **N-01 (HIGH)** — Operator-precedence bug in billing-error guard | Fixed: outer parentheses added to the billing guard in `GeminiImageProvider.generate` error mapping. The comment in the code explicitly states why parentheses are required. Added a note to the `exceptions.py` section documenting the classification rule. Added a testability note for a negative test case (status=200, "billing" in message → must NOT raise GeminiBillingError). |
| **N-02 (HIGH)** — Off-by-one index in budget-guard pseudocode | Fixed: budget guard now uses `prompts[i - 1:]` with `start=i`. Added an inline comment explaining the index arithmetic. Added two concrete examples (budget exceeded on first iteration, budget exceeded mid-run) in the Edge Cases section. |
| **N-03 (MEDIUM)** — `manifest["image_generation"]` assigned before `manifest` exists | Fixed: the integration code snippet no longer includes the `manifest["image_generation"]` assignment. A new "Manifest construction site" section documents the placement of this line after the manifest dict is constructed. The placement rule is stated in a prominent NOTE comment in the integration snippet. |
| **N-04 (MEDIUM)** — `"skipped"` mode overloaded for pre-flight and all-failed-runtime cases | Fixed: `"failed"` introduced as a fifth mode value. Mode determination now explicitly distinguishes `"skipped"` (loop never ran) from `"failed"` (loop ran, all calls failed). The mode table, mode determination pseudocode, metadata schema, and error handling summary are all updated. `image_generation_reason` is omitted for `"failed"` mode. |
| **N-05 (NIT)** — `MSG_DEPENDENCY_MISSING` untested with no documented rationale | Fixed: `constants.py` section updated to note that `MSG_DEPENDENCY_MISSING` is defined for canonical reference but is not acceptance-tested. Cross-reference to REQ-19 added. |
