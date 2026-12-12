# Phase 1 — Gemini Image Generation Integration: Design

**Project:** Visual Learning Automation Studio (VLAS)  
**Phase:** 1 — Gemini Image Generation  
**Technology stack:** Python 3.11+, `google-genai` SDK (optional), `local_builder.py` HTTP server  
**Date:** 2025-07

---

## Overview

The image generation feature is implemented as a self-contained Python package, `image_generation/`, that sits alongside `local_builder.py` in the worktree root. `local_builder.py` calls into it after the Mermaid SVG step and before `make_html()`. The package is organised around a provider abstraction: `GeminiImageProvider`, `ManualImageProvider`, and `NullImageProvider` all implement `ImageGenerationProvider`. `ImageGenerationService` selects the right provider from the request and configuration, calls it with retry logic, and delegates image byte validation to `ImageValidationService` and result persistence to `ImageMetadataRepository`. `make_html()` receives the list of saved image filenames (or an empty list) and chooses between embedding `<img>` tags and the existing text-prompt fallback. The entire code path is guarded by a `NullImageProvider` that activates when no key is configured or no provider is requested, keeping all existing behaviour intact.

---

## API Choice: Python SDK over Direct HTTPS

The feasibility research (`gemini_api_feasibility.md`, Section 11) documents that the `google-genai` SDK handles authentication, the `Api-Revision` header, serialisation, and error mapping automatically. Direct HTTPS would require manual management of these concerns and provide no benefit for VLAS's use case. **The `google-genai` SDK is the chosen API layer.**

The package is imported lazily inside `GeminiImageProvider.__init__` so that the SDK's absence does not break any import at startup. If `google-genai` is not installed, `GeminiImageProvider` raises `GeminiDependencyError` at construction time, allowing `ImageGenerationService` to fall back to `NullImageProvider` with a warning.

---

## Directory Structure

```
image_generation/
    __init__.py               # re-exports ImageGenerationService
    config.py                 # reads env vars, returns ImageGenerationConfig dataclass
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

### `image_generation/exceptions.py`

All domain exceptions inherit from a common base `ImageGenerationError(Exception)`. Defined exceptions:

| Exception | When raised |
|---|---|
| `ImageGenerationError` | Base class; never raised directly |
| `GeminiDependencyError(ImageGenerationError)` | `google-genai` not installed |
| `GeminiAuthError(ImageGenerationError)` | API key rejected (HTTP 401/403) |
| `GeminiBillingError(ImageGenerationError)` | Billing not enabled (HTTP 429 permission or specific error code) |
| `GeminiRateLimitError(ImageGenerationError)` | Transient rate limit (HTTP 429, retryable) |
| `GeminiTimeoutError(ImageGenerationError)` | Request exceeded 90-second timeout |
| `GeminiAPIError(ImageGenerationError)` | Any other non-retryable API error; carries `status_code` and `message` |
| `ImageValidationError(ImageGenerationError)` | Returned bytes fail magic-byte, size, or dimension check |
| `ManualImageError(ImageGenerationError)` | Supplied base64 is malformed or decoded bytes fail validation |

The distinction between `GeminiBillingError` and `GeminiRateLimitError` is determined by inspecting the error body: a `PERMISSION_DENIED` or `RESOURCE_EXHAUSTED` error that includes `"billing"` or `"upgrade"` in the message string is treated as `GeminiBillingError` (non-retryable). A `RESOURCE_EXHAUSTED` without billing language is treated as `GeminiRateLimitError` (retryable).

---

### `image_generation/config.py`

Reads environment variables at import time into a frozen dataclass `ImageGenerationConfig`. All values are optional; defaults are applied.

```python
@dataclass(frozen=True)
class ImageGenerationConfig:
    api_key: str | None           # GEMINI_API_KEY; None if not set
    model: str                    # GEMINI_IMAGE_MODEL; default "gemini-nano-banana-3"
    image_size: str               # GEMINI_IMAGE_SIZE; default "1K"
    aspect_ratio: str             # GEMINI_IMAGE_ASPECT_RATIO; default "4:3"
    max_retries: int              # GEMINI_IMAGE_MAX_RETRIES; default 3
    request_timeout_secs: int     # GEMINI_IMAGE_TIMEOUT_SECS; default 90
```

**Validation in `config.py`:**
- `model` must be in `{"gemini-nano-banana-3", "gemini-nano-banana-2.1", "gemini-3.1-flash-image", "gemini-3.1-flash-lite-image", "gemini-3-pro-image"}`. An unrecognised value is logged as a warning and replaced with the default.
- `image_size` must be in `{"1K", "2K", "4K", "8K"}`. Invalid value → warning, reset to `"1K"`.
- `aspect_ratio` must be in `{"1:1", "4:3", "16:9", "3:2", "2:3", "3:4", "4:5", "5:4", "9:16", "21:9"}`. Invalid value → warning, reset to `"4:3"`.
- `max_retries` and `request_timeout_secs` are parsed as `int`; non-integer values fall back to defaults silently.

The API key is never logged, printed, or included in any exception message. All log lines that reference the key use the string `"[REDACTED]"`.

A module-level singleton `get_config()` function returns a cached `ImageGenerationConfig` instance. Tests override configuration by passing an explicit `ImageGenerationConfig` to `ImageGenerationService`.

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

**Constructor** `__init__(self, config: ImageGenerationConfig)`:
1. Attempts `from google import genai` inside the constructor body. Raises `GeminiDependencyError` if the import fails.
2. Instantiates `genai.Client()` using `config.api_key` passed explicitly (not relying on the environment inside the client, so tests can inject a fake key without setting an env var).
3. Stores `config.model`, `config.image_size`, `config.aspect_ratio`.

**`generate(self, prompt: str, index: int) -> bytes`**:
1. Calls `self._client.interactions.create(model=..., input=prompt, response_format={...})`.
2. Extracts `interaction.output_image.data` (the base64 string from the SDK convenience property).
3. Decodes with `base64.b64decode(data)` and returns the raw bytes.
4. HTTP errors are translated to domain exceptions (see error mapping table below).
5. Retry logic lives in `ImageGenerationService`, not here — this method makes exactly one attempt.

**Error mapping:**

| SDK/HTTP condition | Domain exception |
|---|---|
| `google.api_core.exceptions.PermissionDenied` or error message contains `"billing"` / `"upgrade"` | `GeminiBillingError` |
| `google.api_core.exceptions.ResourceExhausted` without billing language | `GeminiRateLimitError` |
| `google.api_core.exceptions.Unauthenticated` or `Unauthorized` | `GeminiAuthError` |
| `google.api_core.exceptions.DeadlineExceeded` or `TimeoutError` | `GeminiTimeoutError` |
| Any other exception from the SDK | `GeminiAPIError(message=str(e), status_code=getattr(e, "code", None))` |

The `generate` method never swallows exceptions: it always either returns bytes or raises a domain exception.

**`provider_name`**: `"gemini"`

---

### `image_generation/providers/manual.py` — `ManualImageProvider`

**Constructor** `__init__(self, images: list[str])`:
- `images` is the list of base64 strings from the request's `manual_images` field.
- Each entry is decoded eagerly at construction time and stored as `list[bytes]`.
- Malformed base64 raises `ManualImageError` immediately (fail fast before any build work starts).

**`generate(self, prompt: str, index: int) -> bytes`**:
- Returns `self._images[index - 1]` if the index is within bounds.
- If `index > len(self._images)`, raises `ManualImageError("No manual image supplied for prompt index {index}")`. The service treats this as a per-image failure (non-fatal).

**`provider_name`**: `"manual"`

---

### `image_generation/providers/null_provider.py` — `NullImageProvider`

**`generate(self, prompt: str, index: int) -> bytes`**: Always raises `ImageGenerationError("Image generation is disabled")`. The service never calls `generate` on `NullImageProvider`; it short-circuits and records all images as `status: "skipped"`.

The provider exists so `ImageGenerationService` can hold a uniform reference and still produce the metadata records.

**`provider_name`**: `"null"`

---

### `image_generation/validation.py` — `ImageValidationService`

A stateless service (all methods are static or on a plain class with no state). Called by `ImageGenerationService` after receiving bytes from any provider.

**`validate(cls, data: bytes) -> None`**:
Raises `ImageValidationError` with a descriptive message if any check fails:

1. **Magic bytes:** first 3 bytes == `b'\xff\xd8\xff'` (JPEG) or first 4 bytes == `b'\x89PNG'` (PNG). Fail message: `"Unrecognised image format (expected JPEG or PNG magic bytes)"`.
2. **Minimum size:** `len(data) >= 4096`. Fail message: `"Image too small ({N} bytes); minimum is 4096 bytes"`.
3. **Pixel dimensions:** Use `imghdr` or parse headers manually without external dependencies. For JPEG: scan for SOF0/SOF2 markers. For PNG: read width and height from bytes 16–24. Both width and height must be >= 128. Fail message: `"Image dimensions too small ({W}×{H}); minimum is 128×128"`.

**Implementation note on dimensions:** To avoid adding `Pillow` as a mandatory dependency, dimension parsing is done with a pure-Python helper that reads JPEG/PNG headers. If dimension extraction fails (malformed header), the size check passes and dimensions are treated as unknown (logged as a warning, not a failure). This is a deliberate trade-off: corrupted-but-large-enough files are caught by the magic byte check.

---

### `image_generation/metadata.py` — `ImageMetadataRepository`

Responsible for writing `image_generation_metadata.json` to the build output folder.

**Constructor** `__init__(self, folder: Path)`: stores the output folder path.

**`record(self, mode: str, model: str | None, results: list[dict]) -> None`**:
- Assembles the metadata dict:
  ```json
  {
    "timestamp": "<ISO-8601 UTC>",
    "mode": "gemini | manual | skipped | partial",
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
- Returns the dict so `ImageGenerationService` can embed it in the main `build_manifest.json`.

**Error handling:** If the file write fails (e.g., disk full), the exception is caught, logged at WARNING level, and the method returns `None`. The build must not fail because metadata could not be written.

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
  "image_generation_mode": "gemini | manual | skipped | partial",
  "image_filenames": ["illustration_1.jpg", ...],
  "manifest_data": { ... }   // the image_generation key for build_manifest.json
}
```

**Provider selection logic:**

```
image_provider = request.get("image_provider")

if image_provider is None or image_provider == "none":
    provider = NullImageProvider()
    → short-circuit, return mode="skipped" with empty filenames, no manifest_data key
elif image_provider == "manual":
    provider = ManualImageProvider(request["manual_images"])
elif image_provider == "gemini":
    if config.api_key is None:
        → return mode="skipped", reason="no_api_key", warn in logs
    provider = GeminiImageProvider(config)
else:
    raise ValueError(f"Unknown image_provider value: {image_provider!r}")
```

**`NullImageProvider` / "none" short-circuit:** When the provider is `NullImageProvider` or image_provider is `None`/`"none"`, `run` returns immediately without calling `metadata.record()` or writing any files. `image_generation_mode` is not set in the response (omitted for backward compat when image_provider was absent).

**Per-image loop:**
```python
for i, prompt in enumerate(prompts, start=1):
    try:
        raw = self._call_with_retry(provider, prompt, i)
        ImageValidationService.validate(raw)
        ext = "jpg" if raw[:3] == b'\xff\xd8\xff' else "png"
        filename = f"illustration_{i}.{ext}"
        (folder / filename).write_bytes(raw)
        results.append({"index": i, "prompt": prompt, "filename": filename,
                        "status": "ok", "reason": None,
                        "size_bytes": len(raw)})
    except ImageGenerationError as exc:
        results.append({"index": i, "prompt": prompt, "filename": None,
                        "status": "failed", "reason": str(exc), "size_bytes": None})
        # continue to next image
```

**`_call_with_retry(self, provider, prompt, index) -> bytes`**:
```
for attempt in range(max_retries + 1):
    try:
        return provider.generate(prompt, index)
    except GeminiRateLimitError:
        if attempt == max_retries:
            raise
        sleep(min(2**attempt, 60))
    except GeminiBillingError:
        raise   # non-retryable: propagate immediately
    except GeminiTimeoutError:
        if attempt == max_retries:
            raise
        sleep(min(2**attempt, 60))
    except (GeminiAuthError, GeminiAPIError, ManualImageError):
        raise   # non-retryable
```

If `GeminiBillingError` propagates out of the loop, `run` catches it at the outer level, records all remaining images as `status: "skipped"`, `reason: "api_billing_required"`, sets mode to `"skipped"`, and logs the billing guidance message.

**Mode determination:**
- All `"ok"` → `"gemini"` or `"manual"` (matches provider name).
- Mix of `"ok"` and `"failed"` → `"partial"`.
- All `"failed"` or `"skipped"` → `"skipped"`.

After the loop, `run` calls `ImageMetadataRepository(folder).record(mode, model, results)` and returns the result dict.

**Testability:** `ImageGenerationService` accepts `config` via constructor injection. Provider creation is factored into a `_make_provider(request)` method that tests can monkeypatch. `ImageValidationService` can be injected as a constructor argument for unit tests that want to bypass validation.

---

## Integration Points in `local_builder.py`

### After Mermaid SVG, before `make_html()`

Insert the following block in the `build()` function, after the Mermaid SVG block and before the `index.html` write:

```python
# --- Image generation (Phase 1) ---
image_result = None
if p.get("image_provider") not in (None, "none"):
    from image_generation import ImageGenerationService
    svc = ImageGenerationService()
    image_result = svc.run(p, folder)
    if image_result.get("image_generation_mode"):
        r["image_generation_mode"] = image_result["image_generation_mode"]
    r["files"].extend(image_result.get("image_filenames", []))
    if image_result.get("manifest_data"):
        manifest["image_generation"] = image_result["manifest_data"]
```

The import is deferred inside the `if` block, so the `image_generation` package is never imported when `image_provider` is absent. This zero-overhead path guarantees that existing callers see no change in behaviour or timing.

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

### `make_html()` changes

`make_html(p, folder)` gains a third parameter `image_filenames: list[str] = None`. The existing call site in `build()` is updated to pass the list from `image_result` (or `None`/empty list when no images were generated).

The "Illustration prompts" section is rewritten:

```python
def _render_illustration(i, prompt, folder, image_filenames):
    """Return an <article> for one illustration prompt."""
    fname = None
    if image_filenames:
        # illustration_1.jpg is index 0 in list, prompt index 1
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
    # fallback: existing text card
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

The function signature change is backward-compatible because `image_filenames` defaults to `None`.

---

## `build_manifest.json` Additions

The `image_generation` key is added to the manifest dict inside `build()` **after** the service returns, before the manifest is written to disk:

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
`GeminiImageProvider.__init__` raises `GeminiDependencyError`. `ImageGenerationService._make_provider` catches this, logs `"google-genai package not installed — run: pip install google-genai"`, and falls back to treating all images as `status: "failed"`, mode as `"skipped"`. The build continues.

**Empty `illustration_prompts` list:**
`service.run` iterates over an empty list, the loop body never executes, `results = []`, and `mode = "skipped"`. `image_generation_metadata.json` is written with an empty `images` list. No error.

**`manual_images` list shorter than `illustration_prompts`:**
`ManualImageProvider.generate` raises `ManualImageError` for the out-of-bounds indices. The service records those as `status: "failed"`, `reason: "no_manual_image_for_index"`. Successfully supplied images are stored. Mode is `"partial"`.

**Disk write failure for an image:**
If `(folder / filename).write_bytes(raw)` raises `OSError`, the exception is caught in the per-image loop, the image is recorded as `status: "failed"`, `reason: "disk_write_error: {msg}"`, and the loop continues.

**`rendering_mode` protection:**
The `rendering_mode` calculation in `build()` reads `r["rendered"]["architecture_svg"]`, `png_ok`, and `pdf_ok`. None of these are modified by the image generation code path. The image generation result is written to `r["image_generation_mode"]` (a separate key). REQ-7 is enforced structurally: the two code paths do not share variables.

**GeminiBillingError on the first image:**
`service.run` catches `GeminiBillingError` from `_call_with_retry`, immediately marks all remaining images as `skipped / api_billing_required`, logs the billing message, and returns mode `"skipped"`. No further API calls are made for the remaining prompts.

---

## Error Handling Summary

| Operation | Failure condition | Recoverable? | Caller receives | Logged at |
|---|---|---|---|---|
| `get_config()` | Invalid env var values | Yes (uses default) | Config with defaults | WARNING |
| `GeminiImageProvider.__init__` | `google-genai` not installed | Yes (service catches) | `GeminiDependencyError` | ERROR |
| `GeminiImageProvider.generate` | Auth error | No | `GeminiAuthError` | ERROR |
| `GeminiImageProvider.generate` | Billing not enabled | No | `GeminiBillingError` | ERROR |
| `GeminiImageProvider.generate` | Rate limit | Yes (retried up to max_retries) | `GeminiRateLimitError` after exhaustion | WARNING per retry |
| `GeminiImageProvider.generate` | Timeout | Yes (retried) | `GeminiTimeoutError` after exhaustion | WARNING per retry |
| `ImageValidationService.validate` | Bad magic bytes / too small / too small dims | No | `ImageValidationError` | WARNING |
| `ManualImageProvider.__init__` | Malformed base64 | No (request 400) | `ManualImageError` → validation error | — |
| `ManualImageProvider.generate` | Index out of bounds | Per-image | `ManualImageError` | WARNING |
| `ImageMetadataRepository.record` | Disk write failure | Yes | Returns None | WARNING |
| `(folder / filename).write_bytes` | Disk full or permission | Per-image | Caught, recorded as failed | WARNING |
| `ImageGenerationService.run` | Unknown `image_provider` value | No (request 400) | Surfaced as validation error | — |

---

## Input Validation Rules

| Field | Type | Required | Limits | On failure |
|---|---|---|---|---|
| `image_provider` | string | No | One of `"gemini"`, `"manual"`, `"none"` | 400 validation error |
| `manual_images` | list of strings | Conditional (required if `image_provider == "manual"`) | 1–20 items; each non-empty base64 string | 400 validation error |
| Each `manual_images[i]` | string | Yes (if list present) | Non-empty, valid base64, decoded bytes pass `ImageValidationService` | ManualImageError → per-image failure |
| `GEMINI_API_KEY` env | string | No | Non-empty when set | Treated as absent if empty string |
| `GEMINI_IMAGE_MODEL` env | string | No | Allowlist of 5 model IDs | Warning, default used |
| `GEMINI_IMAGE_SIZE` env | string | No | `{"1K","2K","4K","8K"}` | Warning, default used |
| `GEMINI_IMAGE_ASPECT_RATIO` env | string | No | Allowlist of 10 ratios | Warning, default used |

---

## Testability Notes

**Unit-testable in isolation (no HTTP, no disk):**
- `ImageValidationService.validate` — parametrised with crafted byte strings.
- `config.get_config()` — parametrised via `os.environ` patching.
- `ManualImageProvider` — constructed with a list of test-encoded bytes.
- `NullImageProvider` — trivial; confirms it raises `ImageGenerationError`.
- `ImageMetadataRepository.record` — constructed with a `tmp_path` fixture.
- `ImageGenerationService._make_provider` — with a monkeypatched `GeminiImageProvider`.

**Integration-testable with mock provider:**
- `ImageGenerationService.run` with a stub `ImageGenerationProvider` that returns fixture bytes or raises domain exceptions, combined with a real `tmp_path` folder.

**Requires real API key (smoke test only, not in CI):**
- `tests/phase1/smoke_gemini.py` — calls `GeminiImageProvider.generate` with a real key, checks that returned bytes pass `ImageValidationService.validate`.
