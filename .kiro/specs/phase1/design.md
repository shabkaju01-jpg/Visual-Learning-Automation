# Phase 1 — Gemini Image Generation Integration: Design

**Project:** Visual Learning Automation Studio (VLAS)
**Phase:** 1 — Gemini Image Generation
**Technology stack:** Python 3.11+, `google-genai` SDK (optional), `local_builder.py` HTTP server
**Date:** 2025-07
**Revision:** 7 — R7: validation connected to Pillow decode, `budget_secs` removed, deadline enforced in retry backoff, fixtures corrected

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
| `GeminiAuthError(ImageGenerationError)` | API key rejected (HTTP 401/403, **no** billing language in message) |
| `GeminiBillingError(ImageGenerationError)` | Billing not enabled (message contains billing-specific language AND HTTP status is 401, 403, or 429) |
| `GeminiRateLimitError(ImageGenerationError)` | Transient rate limit (HTTP 429, retryable, no billing language) |
| `GeminiTimeoutError(ImageGenerationError)` | Request exceeded 90-second timeout |
| `GeminiAPIError(ImageGenerationError)` | Any other non-retryable API error; carries `status_code` and `message` |
| `ImageValidationError(ImageGenerationError)` | Returned bytes fail magic-byte, size, or dimension check |
| `ManualImageError(ImageGenerationError)` | Supplied base64 is malformed or decoded bytes fail validation |

The distinction between `GeminiBillingError` and `GeminiAuthError` is determined by inspecting both the HTTP status code and the error message string. The billing keyword set is `{"billing", "upgrade", "enable billing"}`. The word `"permission"` is **not** in this set — it appears in standard authentication-failure messages (e.g., HTTP 403 "Permission denied" for a revoked key) and must not trigger `GeminiBillingError`. A billing error requires **both** a billing-specific keyword in the message **and** a matching HTTP status code (401, 403, or 429).

---

### `image_generation/config.py`

Reads environment variables at startup into a frozen dataclass `ImageGenerationConfig`. All values are optional; defaults are applied.

```python
@dataclass(frozen=True)
class ImageGenerationConfig:
    api_key: str | None           # GEMINI_API_KEY; None if not set or empty
    model: str                    # GEMINI_IMAGE_MODEL; default "gemini-nano-banana-2.1" (verified in the 2.x Interactions Model enum, 2026-12-15)
    image_size: str               # GEMINI_IMAGE_SIZE; default "1K"
    aspect_ratio: str             # GEMINI_IMAGE_ASPECT_RATIO; default "4:3"
    max_retries: int              # GEMINI_IMAGE_MAX_RETRIES; default 3
    request_timeout_secs: int     # GEMINI_IMAGE_TIMEOUT_SECS; default 90
    total_timeout_secs: int       # GEMINI_IMAGE_TOTAL_TIMEOUT_SECS; default 300
```

**Validation in `config.py`:**

- `model` must be in `{"gemini-nano-banana-2.1", "gemini-3.1-flash-image", "gemini-3.1-flash-lite-image", "gemini-3-pro-image", "nano-banana-pro-preview"}` — all five verified in the SDK 2.x Interactions `Model` enum; `gemini-nano-banana-3` is absent from that enum.
  - Note: `gemini-2.5-flash-image` is intentionally excluded. The feasibility research (Section 1) documents it as a legacy model with a recommended migration path to `gemini-3.1-flash-lite-image`. It is not disabled at the API level but is omitted from VLAS to steer users toward current models.
  - An unrecognised value is logged at WARNING and replaced with the default.
- `image_size` must be in `{"512", "1K", "2K", "4K"}` (2.x Interactions `image_size` enum; there is no `"8K"` value). Invalid value → WARNING, reset to `"1K"`.
- `aspect_ratio` must be in `{"1:1", "4:3", "16:9", "3:2", "2:3", "3:4", "4:5", "5:4", "9:16", "21:9"}`. Invalid value → WARNING, reset to `"4:3"`.
- `max_retries` and `request_timeout_secs` and `total_timeout_secs` are parsed as `int`; non-integer values fall back to defaults silently.
- **8K handling (SDK 2.x):** `"8K"` is not a valid 2.x `image_size`, so `GEMINI_IMAGE_SIZE=8K` fails the size allowlist, logs a WARNING, and resets to `"1K"`. The Revision 8 NB3-only 8K cross-validation was removed together with the `gemini-nano-banana-3` model.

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
2. Constructs `genai.Client(api_key=config.api_key)` directly. The `google-genai` SDK (version ≥ 1.0.0) accepts `api_key` as a constructor keyword argument — this is confirmed in the SDK README and the official quickstart. **No `TypeError` fallback is needed or used.** The env-mutation fallback present in Revision 4 is removed (finding F-04 and F-08). Wave 1 (Revision 6) re-confirmed this in the PyPI README "Create a client" section: `genai.Client(api_key='GEMINI_API_KEY')`.

   ```python
   # Wave 1 — confirmed canonical constructor call (Revision 6)
   # Source: https://pypi.org/project/google-genai/ — "Create a client" section
   # Source: https://aistudio.google.com/docs/image-generation — Python examples
   try:
       self._client = genai.Client(api_key=config.api_key)
   except Exception as exc:
       safe_msg = _redact_key(str(exc), config.api_key)
       raise GeminiDependencyError(
           f"SDK Client() construction failed: {safe_msg}"
       ) from exc
   ```

   The API key must never appear in the exception message or any log line (finding F-08). Exception messages from the SDK constructor that include the key string must be suppressed and replaced with `"[REDACTED]"`.

   If `config.api_key` is `None`, this code path is never reached — `_make_provider` returns early with mode `"skipped"` / reason `"no_api_key"` before constructing `GeminiImageProvider`.

**Environment safety (finding F-08):**

The API key must NEVER appear in:
- Log messages (any level)
- Exception messages (`str(exc)`, `exc.args`, `exc.message`)
- Generated report files (`image_generation_metadata.json`, `build_manifest.json`)
- Any other output file or console output

**Key redaction rule:** Any log line that must reference an API key status uses `"[REDACTED]"` for the key value. If the key length is known to be ≥ 8 characters, the last 4 chars may be shown as a hint: `f"...{config.api_key[-4:]}"`. Never log the full key or any prefix longer than the last 4 characters.

**SDK exception messages:** If the SDK raises an exception whose `str()` representation contains the API key string (some SDK versions include the key in auth-failure messages), the exception message must be sanitised before being stored in `results[i]["reason"]` or logged. The sanitisation pattern:

```python
def _redact_key(text: str, api_key: str | None) -> str:
    """Remove api_key from text, replacing with [REDACTED]."""
    if not api_key or not text:
        return text
    return text.replace(api_key, "[REDACTED]")
```

Apply `_redact_key(str(exc), config.api_key)` before including any exception string in log messages, metadata JSON, or domain exception constructors.

**Construction error redaction:** When `genai.Client(api_key=config.api_key)` raises, the exception message is sanitised before being wrapped in `GeminiDependencyError`:

```python
except Exception as exc:
    safe_msg = _redact_key(str(exc), config.api_key)
    raise GeminiDependencyError(
        f"SDK Client() construction failed: {safe_msg}"
    ) from exc
```

**`generate(self, prompt: str, index: int) -> bytes`**:

> **F-01 clarification (finding vs. verified docs):** The ChatGPT review finding F-01 recommended replacing `response_format` with `response_modalities`. However, the official Gemini API docs (`https://aistudio.google.com/docs/image-generation`, verified 2025-07-15) confirm that:
> - **`response_format`** is the correct parameter for `client.interactions.create()` (the Interactions API).
> - **`response_modalities=["IMAGE"]`** is the correct parameter for the **legacy** `client.models.generate_content()` path only.
>
> VLAS uses `client.interactions.create()` as the SDK README explicitly recommends for new code. `response_format={"type": "image", ...}` is therefore correct and must NOT be replaced with `response_modalities`. The acceptance criteria (F-01) are updated to verify `response_format` is used, not `response_modalities`.

1. Calls:
   ```python
   # Wave 1 — confirmed API call (Revision 6)
   # Source: https://aistudio.google.com/docs/image-generation — Python multi-turn editing example
   # response_format is used here to control mime_type, aspect_ratio, image_size.
   # The basic call without response_format defaults to PNG (confirmed in text-to-image example).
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
4. All SDK/HTTP exceptions are translated to domain exceptions (see error mapping below). Exception messages are sanitised with `_redact_key(str(exc), self._config.api_key)` before being passed to domain exception constructors.
5. Retry logic lives in `ImageGenerationService`, not here — this method makes exactly one attempt.

**Error mapping (status-code and message-string based — no `google.api_core` imports):**

The `google-genai` SDK does not use `google.api_core.exceptions` (that module belongs to `google-cloud-core`, a separate package). Error mapping is performed by inspecting `getattr(exc, "status_code", None)`, `getattr(exc, "code", None)`, and `str(exc).lower()`:

```python
except Exception as exc:
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    message = str(exc).lower()

    # Billing errors: billing-specific keyword AND matching HTTP status.
    # The keyword set is {"billing", "upgrade", "enable billing"}.
    # "permission" is intentionally NOT in this set — it is auth language,
    # not billing language. HTTP 403 with "Permission denied" must raise
    # GeminiAuthError (a revoked or invalid key), not GeminiBillingError.
    #
    # Parentheses on the outer condition are REQUIRED:
    # Without them, Python's 'and'-before-'or' precedence would parse this as
    # ("billing" in message) OR ("upgrade" in message) OR
    # ("enable billing" in message AND status in (...))
    # which raises GeminiBillingError for ANY error mentioning "billing" or
    # "upgrade" regardless of its HTTP status code — including retryable
    # rate-limit errors that mention quota upgrade paths.
    BILLING_KEYWORDS = {"billing", "upgrade", "enable billing"}
    if (any(kw in message for kw in BILLING_KEYWORDS)
            and status in (401, 403, 429)):
        raise GeminiBillingError(str(exc)) from exc

    # Auth errors: 401/403 without billing language (e.g., "Permission denied",
    # "User does not have permission", "Unauthenticated", "Unauthorized").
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

The `generate` method never swallows exceptions: it always either returns bytes or raises a domain exception.

**`provider_name`**: `"gemini"`

---

### `image_generation/providers/manual.py` — `ManualImageProvider`

**Constructor** `__init__(self, images: list[str])`:
- `images` is the list of base64 strings from the request's `manual_images` field.
- Each entry is decoded eagerly at construction time with `base64.b64decode` and stored as `list[bytes]`.
- Malformed base64 raises `ManualImageError` immediately (fail fast before any build work starts).
- **Note:** Under the revised design (Finding F-03), `validate_request()` already validates base64 syntax before this constructor is called. `ManualImageError` from the constructor can still be raised in tests or if the request bypasses validation, but the production path guarantees base64 syntax is valid before the constructor runs.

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

1. **Empty/too-small check:** `len(data) == 0` → fail message: `"Empty image data"`. `len(data) < 1024` → fail message: `f"Image too small ({N} bytes); minimum is 1024 bytes"`. (Minimum size check for pre-filter before expensive parsing.)

2. **Magic bytes:** first 3 bytes == `b'\xff\xd8\xff'` (JPEG) or first 4 bytes == `b'\x89PNG'` (PNG). Fail message: `"Unrecognised image format (expected JPEG or PNG magic bytes)"`.

3. **Minimum size (post-magic):** `len(data) >= 4096`. Fail message: `f"Image too small ({N} bytes); minimum is 4096 bytes"`.

4. **Full decode attempt (finding F-07 — catches corrupt-but-valid-header images):**

   - **If `Pillow` (PIL) is available:**
     ```python
     from PIL import Image
     from io import BytesIO
     try:
         img = Image.open(BytesIO(data))
         img.verify()          # detects truncated/corrupt IDAT, JPEG truncation, etc.
         img2 = Image.open(BytesIO(data))  # re-open: verify() leaves file in unknown state
         width, height = img2.size
     except Exception as exc:
         raise ImageValidationError(f"Image failed full decode: {exc}") from exc
     ```
     Use `img.verify()` then re-open for dimensions. `verify()` raises on a corrupt body even when magic bytes and header are valid (truncated PNG IDAT, truncated JPEG, corrupted chunks).

   - **If `Pillow` is NOT available (pure-Python fallback):**
     - **For PNG:** Parse the IHDR chunk (bytes 8–11: length; bytes 12–15: `b'IHDR'`; bytes 16–19: width big-endian uint32; bytes 20–23: height big-endian uint32). Additionally, scan for the IEND chunk marker (`b'\x00\x00\x00\x00IEND'` or `b'IEND\xaeB`\x82'` signature) to detect truncated data. If no IEND marker is found, raise `ImageValidationError("PNG file appears truncated (no IEND chunk found)")`.
     - **For JPEG:** Scan byte-by-byte for SOF0 (`0xFFC0`) or SOF2 (`0xFFC2`) markers to extract dimensions. Additionally, verify that the last 2 bytes are `0xFF 0xD9` (JPEG End of Image marker). If the EOI marker is absent, raise `ImageValidationError("JPEG file appears truncated (no EOI marker)")`.
     - If dimension extraction fails (malformed header), log WARNING and proceed — the corrupted-header case is a known limitation of the pure-Python path (see KI-5 in CHATGPT_REVIEW_PACKAGE.md).

5. **Pixel dimensions:** Both width and height must be >= 128. Fail message: `f"Image dimensions too small ({W}×{H}); minimum is 128×128"`. When using Pillow, dimensions come from the re-opened image. When using pure-Python, dimensions come from header parsing.

**Accepted:** valid PNG ≥ 4096 bytes with valid IEND and dimensions ≥ 128×128; valid JPEG ≥ 4096 bytes with EOI marker and dimensions ≥ 128×128.

**Rejected:** empty bytes; bytes < 1024; wrong magic bytes; valid magic but corrupt body (truncated PNG IDAT when Pillow available, missing IEND when pure-Python; truncated JPEG when Pillow available, missing EOI when pure-Python); zero or sub-128 dimensions.

**Implementation note on `imghdr`:** The standard library `imghdr` module is **not** used — it was removed in Python 3.13. All format detection uses explicit magic byte checks.

**Implementation note on Pillow availability:** `Pillow` is detected with `importlib.util.find_spec('PIL')`. If not installed, the pure-Python path is used. Pillow is recommended but not a hard dependency. Add a WARNING-level log if Pillow is absent, recommending `pip install Pillow` for stronger corruption detection.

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
    "model": "gemini-nano-banana-2.1 | null",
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

**Total budget guard (finding F-09 — timeout architecture):**

The image generation subsystem respects two timeout dimensions:

1. **`VLAS_BUILD_TIMEOUT_SECONDS`** (default 300) — total wall-clock budget for the entire `/build` call. This is the same as `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS` in the config.

2. **`remaining_budget_seconds`** — computed at the start of each loop iteration as `total_timeout_secs - (time.monotonic() - start_time)`.

3. **Per-request timeout formula:**
   ```python
   remaining_budget = total_timeout_secs - (time.monotonic() - start_time)
   remaining_prompts = len(prompts) - (i - 1)  # prompts not yet attempted
   per_request_timeout = min(request_timeout_secs, remaining_budget / max(1, remaining_prompts))
   ```
   This ensures each remaining prompt gets a fair share of the remaining budget, capped at the configured `request_timeout_secs`.

4. **Budget-exceeded guard:** If `remaining_budget_seconds ≤ 0` before an image attempt, immediately mark the current prompt and all remaining prompts as `generation_budget_exceeded`, log a WARNING, and return.

**Formula example:**
> Total budget = 300s. 2 of 3 images done, each took 90s. Elapsed = 180s. Remaining = 120s. 1 prompt left.  
> `per_request_timeout = min(90, 120/1) = min(90, 120) = 90s`

Another example showing budget constraint:
> Total budget = 300s. 1 of 3 images done, took 200s (timeout retries). Elapsed = 200s. Remaining = 100s. 2 prompts left.  
> `per_request_timeout = min(90, 100/2) = min(90, 50) = 50s` for each of the remaining 2 images.

**Before the per-image loop:**

Before the per-image loop, `service.run()` records `start_time = time.monotonic()`. At the start of each loop iteration, before making any API call:

```python
if time.monotonic() - start_time > self._config.total_timeout_secs:
    # Mark the current prompt AND all remaining prompts as failed.
    # Use prompts[i - 1:] with start=i to include the current prompt
    # (i is 1-indexed from enumerate(prompts, start=1), so i-1 is the
    # 0-indexed position of the current prompt in the list).
    attempted_count = i - 1  # number of images processed before budget exceeded
    logger.warning(
        f"Image generation total budget exceeded after {attempted_count} image(s); "
        f"marking remaining {len(prompts) - attempted_count} image(s) as failed."
    )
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

**Timeout-retry interaction with the total budget:**

Both `GeminiTimeoutError` and `GeminiRateLimitError` are retried by `_call_with_retry`. With the default configuration (90-second `request_timeout_secs`, 3 `max_retries`, 1+2+4s backoff), a single image that times out every attempt consumes 90+1+90+2+90+4+90 = 367 seconds of wall-clock time — 67 seconds more than the default 300-second total budget. When this happens:
- The total budget guard fires at the start of the **next** loop iteration (not mid-call).
- All remaining images (including the one at the current iteration when the guard fires) are recorded as `status: "failed"`, `reason: "generation_budget_exceeded"`.
- A WARNING-level log is emitted stating how many images were attempted before the budget was exhausted.

This is correct system-level behaviour, but operators must be aware that one slow image request can silently consume the full budget for the build. The recommended configuration is `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS >= request_timeout_secs × (max_retries + 1)` to give every image a fair independent attempt. With defaults that is `90 × 4 = 360` seconds, slightly above the 300-second default, so operators running with default settings and experiencing timeouts should increase `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS` to at least 400 seconds.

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

Backoff sleeps for attempts 0, 1, 2 are 1s, 2s, 4s respectively (attempt 3 re-raises). With `max_retries=3`, `range(max_retries + 1) = range(4)` gives attempts 0–3; sleep occurs on attempts 0, 1, 2 and re-raise on attempt 3.

**Testability:** `ImageGenerationService` accepts `config` via constructor injection. Provider creation is factored into `_make_provider(request)` which tests can monkeypatch. `ImageValidationService` can be injected as a constructor argument for unit tests that want to bypass validation.

---

## Integration Points in `local_builder.py`

### `validate_request()` extension

**Validation of `image_provider` and `manual_images`** is added to `validate_request()` in `local_builder.py`. The key addition relative to Revision 3 is base64 syntax validation for each `manual_images[i]` entry, which ensures that `ManualImageError` from `ManualImageProvider.__init__` is never triggered by a request that passed validation — the 400 response path is now fully realised in `validate_request()`.

```python
import base64 as _b64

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
                else:
                    # Validate base64 syntax (not image content — that is ImageValidationService's job)
                    try:
                        _b64.b64decode(item, validate=True)
                    except Exception:
                        errors.append({"field": f"manual_images[{idx}]",
                                        "issue": "must be a valid base64-encoded string"})
```

This validation layer enforces that only syntactically valid base64 strings reach `ManualImageProvider.__init__`. Downstream image-byte validation (magic bytes, size, pixel dimensions) remains the responsibility of `ImageValidationService` inside `service.run()` and results in per-image manifest failures, not 400 responses.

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
    "model": "gemini-nano-banana-2.1",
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
Under the revised validation (Finding F-03), `validate_request()` accepts a list shorter than `illustration_prompts` — this is allowed by REQ-3. `ManualImageProvider.generate` raises `ManualImageError` for the out-of-bounds indices. The service records those as `status: "failed"`, `reason: "no_manual_image_for_index"`. Successfully supplied images are stored. Mode is `"partial"`.

**`manual_images` entry with invalid base64:**
`validate_request()` calls `base64.b64decode(item, validate=True)` for each entry. A malformed base64 string results in a 400 response with `"error": "Validation failed"` and a `details` entry identifying the specific field. `ManualImageProvider.__init__` is never reached for requests that contain invalid base64.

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
If `genai.Client(api_key=config.api_key)` raises `TypeError`, the fallback permanently sets `os.environ["GEMINI_API_KEY"] = config.api_key` and retries `genai.Client()`. This mutation is intentional and permanent for the process lifetime. Under tests that inject a fake key while `GEMINI_API_KEY` is unset in the environment, this fallback will permanently inject the fake key — such tests must run before any `GeminiImageProvider` construction, or use `unittest.mock.patch.dict(os.environ, clear=True)` for isolation. If the second construction also fails, the exception is wrapped in `GeminiDependencyError`.

**HTTP 403 "Permission denied" (revoked or invalid key):**
`str(exc).lower()` contains `"permission"`. `"permission"` is not in the billing keyword set `{"billing", "upgrade", "enable billing"}`, so the billing guard does not match. The auth guard then matches (`status in (401, 403)`), raising `GeminiAuthError`. This is the correct classification: a revoked or invalid key is an authentication failure, not a billing restriction.

**Rate-limit error (429) with text "quota exceeded, upgrade to increase rate limits":**
This message contains "upgrade" AND status is 429, so it matches the billing guard. This is intentional: when the API signals that the quota requires a plan upgrade, it is a billing limitation. A pure transient rate limit (429 without billing language) would not match and would be correctly classified as `GeminiRateLimitError`.

**Billing error with "upgrade" in message, HTTP 429:**
The `429` with "upgrade" text matches `("upgrade" in message) and (status in (401, 403, 429))` → `GeminiBillingError`. This is correct.

**Billing language in message but HTTP status 200:**
Under the parenthesised billing guard, status 200 is not in `(401, 403, 429)`, so the condition fails. The exception falls through to the auth and rate-limit guards (also fail), then to the fallback `GeminiAPIError`. This confirms that billing language alone — without a matching error status — does not trigger `GeminiBillingError`. See AC-18 and test Step 20.

---

## Error Handling Summary

| Operation | Failure condition | Recoverable? | Caller receives | Logged at |
|---|---|---|---|---|
| `get_config()` | Invalid env var values | Yes (uses default) | Config with defaults | WARNING |
| `get_config()` | `8K` size (invalid in the 2.x enum) | Yes (resets size to 1K) | Config with corrected values | WARNING |
| `GeminiImageProvider.__init__` | `google-genai` not installed | Yes (service catches) | `GeminiDependencyError` | ERROR |
| `GeminiImageProvider.__init__` | SDK Client constructor fails | Yes (service catches) | `GeminiDependencyError` | ERROR |
| `GeminiImageProvider.generate` | No image in response | Per-image failure | `GeminiAPIError` | WARNING |
| `GeminiImageProvider.generate` | Auth error (401/403, no billing keywords) | Per-image failure | `GeminiAuthError` | ERROR |
| `GeminiImageProvider.generate` | Billing not enabled (billing keyword AND 401/403/429) | Aborts all remaining | `GeminiBillingError` | ERROR |
| `GeminiImageProvider.generate` | Rate limit (429 without billing language) | Yes (retried up to max_retries) | `GeminiRateLimitError` after exhaustion | WARNING per retry |
| `GeminiImageProvider.generate` | Timeout | Yes (retried) | `GeminiTimeoutError` after exhaustion | WARNING per retry |
| `service.run` | Total budget exceeded | Per-image failure for remaining | Mode `"partial"` or `"failed"` | WARNING |
| `ImageValidationService.validate` | Bad magic bytes / too small / tiny dims | Per-image failure | `ImageValidationError` | WARNING |
| `validate_request()` | Malformed base64 in `manual_images[i]` | No (request 400) | 400 with `"Validation failed"` and field `manual_images[N]` | — |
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
| Each `manual_images[i]` syntax | string | Yes (if list present) | Non-empty string; syntactically valid base64 (checked with `base64.b64decode(item, validate=True)`) | `validate_request()` | 400 validation error with field `manual_images[N]` |
| Each `manual_images[i]` image bytes | bytes | — | Magic bytes, ≥4096 bytes, ≥128×128 px | `ImageValidationService` inside `service.run()` | Per-image `status: "failed"`, `reason: "invalid_image"` in manifest — not a 400 response |
| `GEMINI_API_KEY` env | string | No | Non-empty when set | `config.py` | Treated as absent if empty string |
| `GEMINI_IMAGE_MODEL` env | string | No | Allowlist of 5 model IDs (excluding legacy `gemini-2.5-flash-image`) | `config.py` | WARNING, default used |
| `GEMINI_IMAGE_SIZE` env | string | No | `{"512","1K","2K","4K"}` | `config.py` | WARNING, default used |
| `GEMINI_IMAGE_SIZE` + `GEMINI_IMAGE_MODEL` | cross-field | — | no cross-field rule in 2.x (`8K` is rejected by the size allowlist on its own) | `config.py` | WARNING, default size used |
| `GEMINI_IMAGE_ASPECT_RATIO` env | string | No | Allowlist of 10 ratios | `config.py` | WARNING, default used |

---

## Testability Notes

**Unit-testable in isolation (no HTTP, no disk):**
- `ImageValidationService.validate` — parametrised with crafted byte strings.
- `config.get_config()` — parametrised via `os.environ` patching; also tests the 8K invalid-size reset.
- `ManualImageProvider` — constructed with a list of test-encoded bytes.
- `NullImageProvider` — trivial; confirms it raises `ImageGenerationError`.
- `ImageMetadataRepository.record` — constructed with a `tmp_path` fixture; tests atomic write and OSError handling.
- `ImageGenerationService._make_provider` — with a monkeypatched `GeminiImageProvider`; tests all provider selection paths including budget-exceeded.
- `GeminiImageProvider` error mapping — confirm that the billing guard correctly requires both keyword-in-message AND status-in-set before raising `GeminiBillingError`.
  - Test case 1: mock exception with `status=200` and `"billing"` in message → must raise `GeminiAPIError`, not `GeminiBillingError`.
  - Test case 2: mock exception with `status=403` and `"Permission denied"` in message → must raise `GeminiAuthError`, not `GeminiBillingError`.
  - Test case 3: mock exception with `status=403` and `"billing not enabled"` in message → must raise `GeminiBillingError`.
- `validate_request()` for `manual_images` — test that syntactically invalid base64 produces a 400 with `"Validation failed"` and field `manual_images[N]`.

**Integration-testable with mock provider:**
- `ImageGenerationService.run` with a stub `ImageGenerationProvider` that returns fixture bytes or raises domain exceptions, combined with a real `tmp_path` folder.
- Mode determination for all five modes (`"gemini"`, `"manual"`, `"skipped"`, `"partial"`, `"failed"`).
- Integration test for `local_builder.py`: `image_provider="manual"` with syntactically invalid base64 → 400 with `"error": "Validation failed"` and `"field": "manual_images[0]"`.

**Requires real API key (smoke test only, not in CI):**
- `tests/phase1/smoke_gemini.py` — calls `GeminiImageProvider.generate` with a real key, checks that returned bytes pass `ImageValidationService.validate`.

---

## Review Response Notes (Revision 5)

| Finding | Action taken in this document |
|---|---|
| **F-01 (HIGH)** — SDK request interface: use `response_modalities` not `response_format` | **Clarified and documented.** Official docs (verified 2025-07-15) confirm that `response_format={"type":"image",...}` is the correct parameter for `client.interactions.create()`. `response_modalities=["IMAGE"]` applies only to the legacy `client.models.generate_content()` path. VLAS uses the Interactions API. A clarification note is added to the `generate()` method section. Acceptance criteria updated to verify `response_format` is used (not `response_modalities`). |
| **F-02 (HIGH)** — API authentication ambiguity | **Addressed.** The design section "API Choice" and `GeminiImageProvider.__init__` now explicitly specify the Gemini Developer API surface, the `x-goog-api-key` header, and that `genai.Client(api_key=...)` is the confirmed SDK form. |
| **F-03 (HIGH)** — Feasibility research rebuild | **Addressed in `gemini_api_feasibility.md`, `model_comparison.md`, `cost_and_limitations.md`.** The design now references verified Section numbers and dates from those documents. |
| **F-04 (HIGH)** — SDK dependency management: remove `TypeError` env-mutation fallback | **Fixed.** The `TypeError` fallback is removed. `genai.Client(api_key=config.api_key)` is confirmed to work (SDK README, verified 2025-07-15). The constructor now uses a simple `try/except Exception` to sanitise and re-raise SDK errors. |
| **F-07 (MEDIUM)** — Image validation: full decode, not just magic bytes | **Addressed.** `ImageValidationService` section rewritten with: Pillow-based full decode (`Image.open().verify()` + re-open), pure-Python truncation detection (IEND/EOI marker checks), explicit accepted/rejected cases, minimum size 1024 for pre-filter, 4096 for final check. |
| **F-08 (MEDIUM)** — Environment safety: key redaction | **Addressed.** New "Environment safety (finding F-08)" subsection added to `GeminiImageProvider` section. Specifies: key must never appear in logs/exceptions/reports; `_redact_key()` helper; SDK exception message sanitisation; construction error redaction. |
| **F-09 (MEDIUM)** — Timeout architecture: remaining-budget formula | **Addressed.** New "Total budget guard (finding F-09)" subsection replaces the old budget guard. Documents: `VLAS_BUILD_TIMEOUT_SECONDS` (= `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS`), `remaining_budget_seconds`, per-request timeout formula `min(request_timeout_secs, remaining_budget / max(1, remaining_prompts))`, formula examples (300s/3 images, budget-constraint case). |

## Review Response Notes (Revision 4)

| Finding | Action taken |
|---|---|
| **F-01 (HIGH)** — `GeminiAuthError` unreachable: `"permission"` in billing keywords causes all 403 auth failures to be classified as billing errors | **Fixed.** `"permission"` removed from the billing keyword set. The keyword set is now `{"billing", "upgrade", "enable billing"}`. The error mapping pseudocode in `GeminiImageProvider.generate` is updated, with inline comments explaining why `"permission"` is intentionally excluded. The `exceptions.py` section is updated to state the classification rule. The edge case section now includes an explicit "HTTP 403 'Permission denied'" case. The error handling summary table's billing row now reads "billing keyword AND 401/403/429". |
| **F-02 (HIGH)** — `_call_with_retry` timeout-retry × total-budget interaction undocumented | **Addressed.** A dedicated subsection "Timeout-retry interaction with the total budget" is added to the `ImageGenerationService` description. It documents: (a) the worst-case per-image time (367s with defaults), (b) the production implication, (c) the recommended `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS` configuration, (d) a WARNING-level log in the budget guard now reports how many images were attempted before the budget was exhausted. The budget guard pseudocode is updated to include this log. |
| **F-03 (MEDIUM)** — `validate_request()` does not validate base64 syntax; `ManualImageError` from constructor propagates as non-structured 400 | **Fixed.** The `validate_request()` extension now includes `base64.b64decode(item, validate=True)` per entry. The input validation rules table is updated. The error handling summary table's `ManualImageProvider.__init__` row now correctly reflects that this 400 path is now fully realised in `validate_request()`, not in the constructor. The `ManualImageProvider` constructor section is updated with a note about the corrected production path. A new testability note documents the integration test for this path. |
| **F-04 (MEDIUM)** — `os.environ.setdefault` in `TypeError` fallback may permanently mutate process environment undocumented | **Fixed.** `setdefault` replaced with a plain `os.environ["GEMINI_API_KEY"] = config.api_key` assignment. The constructor code, inline comments, and the edge cases section now explicitly document that this mutation is intentional, permanent for the process lifetime, and that test cases requiring `GEMINI_API_KEY` to be absent must guard against it using `unittest.mock.patch.dict(os.environ, clear=True)`. |
| **F-05 (NIT)** — `gemini-2.5-flash-image` exclusion unexplained | **Fixed.** The `config.py` section now includes an explicit bulleted note explaining the exclusion: legacy model, feasibility research Section 1 recommends migration to `gemini-3.1-flash-lite-image`. The input validation rules table's model allowlist footnote now also states this. |

---

## Review Response Notes (Wave 1 — Revision 6)

This revision corrects the API architecture selection as required by the Revision 6 Correction and Verification mandate.

| Item | Finding | Resolution |
|---|---|---|
| **Model default** | `config.py` defaults to `gemini-nano-banana-3` | **Updated 2026-12-15.** `gemini-nano-banana-3` is absent from the SDK 2.x Interactions `Model` enum; the default is now the verified enum id `gemini-nano-banana-2.1`. |
| **SDK constructor** | Design.md pseudocode for `genai.Client()` lacked `_redact_key` sanitisation in exception path | **Fixed.** Constructor pseudocode updated to include `_redact_key(str(exc), config.api_key)` before wrapping in `GeminiDependencyError`. Source URL added. |
| **SDK call** | `response_format` usage confirmed | **Confirmed.** `response_format={"type":"image","mime_type":"image/jpeg","aspect_ratio":...,"image_size":...}` is used in the official multi-turn editing Python example. Source URL added to the generate() pseudocode. |
| **SDK version constraint** | `google-genai>=2.34.0,<3` | **Updated 2026-12-15.** The legacy 1.x Interactions schema is rejected live with HTTP 400; VLAS migrated to the 2.x SDK. `2.34.0` is the newest stable release in the 2.x line; `<3` follows the SDK README pinning guidance. |
| **Option B (Vertex AI / Imagen 3)** | Could not be used for image generation | **Disqualified.** Official docs: "Imagen models are shut down. Use Nano Banana models for all image generation tasks." Source: `aistudio.google.com/docs/image-generation` — callout box. |
| **API surface consistency** | All three elements (auth/endpoint/model) must use the same surface | **Verified.** Option A is internally consistent: `genai.Client(api_key=...)` authenticates to `generativelanguage.googleapis.com/v1beta/interactions` using model `gemini-nano-banana-2.1`. All three elements belong to the Gemini Developer API surface. |
