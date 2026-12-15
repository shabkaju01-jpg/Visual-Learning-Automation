# Phase 1 — Implementation Review

**Project:** Visual Learning Automation Studio (VLAS)
**Phase:** 1 — Gemini Image Generation
**Review date:** 2025-07
**Spec revision:** 4

This document is a component-by-component technical review of the Phase 1 implementation. Each section covers the design intent, actual implementation, observed deviations, and known concerns.

---

## 1. `image_generation/config.py`

### Design intent
Reads environment variables at startup into a frozen `ImageGenerationConfig` dataclass. Validates all fields against allowlists (2.x model ids; sizes `512/1K/2K/4K`). Returns a cached instance via `get_config()` using `functools.lru_cache`.

### Implementation
- `ImageGenerationConfig` is defined as `@dataclass(frozen=True)` with seven fields: `api_key`, `model`, `image_size`, `aspect_ratio`, `max_retries`, `request_timeout_secs`, `total_timeout_secs`.
- `_load_config()` reads each env var, validates against the declared allowsets, and logs WARNING on invalid values.
- `get_config()` wraps `_load_config()` with `@lru_cache(maxsize=1)`.
- API key is never logged — any log line uses `"[REDACTED]"` (the key is only read; it is not passed to any log statement).

### Model allowlist (five entries)
```python
_VALID_MODELS = {
    "gemini-nano-banana-2.1",
    "gemini-3.1-flash-image",
    "gemini-3.1-flash-lite-image",
    "gemini-3-pro-image",
    "nano-banana-pro-preview",
}
# All five ids verified in the SDK 2.x Interactions Model enum (2026-12-15).
# gemini-nano-banana-3 excluded: absent from the 2.x enum.
# gemini-2.5-flash-image excluded: legacy model, see feasibility research §1.
```

### 8K handling (SDK 2.x)
```python
# "8K" is not a value in the 2.x image_size enum (512, 1K, 2K, 4K);
# GEMINI_IMAGE_SIZE=8K fails the size allowlist and resets to "1K".
```

### Notes
- `get_config()` cache means tests that inject env-var changes after the first call will get a stale config. Tests that need a specific config should pass an `ImageGenerationConfig` directly to `ImageGenerationService` rather than patching env vars and relying on `get_config()`.
- The `total_timeout_secs` field (default 300) is correctly included; the design required it and all references use it.

---

## 2. `image_generation/exceptions.py`

### Design intent
Domain exception hierarchy. All exceptions inherit from `ImageGenerationError`. No business logic; each class has a one-line docstring.

### Implementation
Defined exceptions:

| Exception | Inherits from | Purpose |
|---|---|---|
| `ImageGenerationError` | `Exception` | Base class; never raised directly |
| `GeminiDependencyError` | `ImageGenerationError` | `google-genai` not installed or Client() fails |
| `GeminiAuthError` | `ImageGenerationError` | API key rejected (401/403, no billing keywords) |
| `GeminiBillingError` | `ImageGenerationError` | Billing not enabled (billing keyword + 401/403/429) |
| `GeminiRateLimitError` | `ImageGenerationError` | Transient 429 (retryable, no billing keywords) |
| `GeminiTimeoutError` | `ImageGenerationError` | Request timeout |
| `GeminiAPIError` | `ImageGenerationError` | Any other non-retryable API error; carries `status_code` and `message` |
| `GeminiResponseError` | `ImageGenerationError` | Structurally unexpected response |
| `ImageValidationError` | `ImageGenerationError` | Magic bytes / size / dimension check failed |
| `ManualImageError` | `ImageGenerationError` | Malformed base64 or out-of-bounds index |
| `ProviderNotAvailableError` | `ImageGenerationError` | Provider could not be constructed |

### Notes
- `GeminiAPIError.__init__(self, message: str, status_code=None)` stores `self.message` and `self.status_code` in addition to passing `message` to `super()`. This allows callers to inspect both attributes.
- `GeminiResponseError` and `ProviderNotAvailableError` are defined but are not currently raised in production code. They are available for future use without a breaking change to the exception hierarchy.

---

## 3. `image_generation/constants.py`

### Design intent
Named module-level constants for the two acceptance-tested log message strings, plus `MSG_DEPENDENCY_MISSING` for canonical reference. No imports, no other logic.

### Implementation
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

### Notes
- `MSG_NO_API_KEY` and `MSG_BILLING_REQUIRED` are acceptance-tested interface contracts. Any change to their wording breaks acceptance tests.
- `MSG_DEPENDENCY_MISSING` is defined for `service.py` reference but is not part of automated acceptance testing (documented in REQ-19).

---

## 4. `image_generation/providers/gemini.py`

### Design intent
Wraps the `google-genai` SDK. Lazy import at construction time. Maps SDK exceptions to domain exceptions by inspecting status codes and message strings. No `google.api_core` imports.

### Implementation — constructor
1. `from google import genai` deferred to `__init__` body. `ImportError` → `GeminiDependencyError`.
2. Attempts `genai.Client(api_key=config.api_key)`. `TypeError` fallback: sets `os.environ["GEMINI_API_KEY"] = config.api_key` and calls `genai.Client()`. Secondary construction failure → `GeminiDependencyError`.
3. Stores `model`, `image_size`, `aspect_ratio` from config.

### Implementation — `generate()`
1. Calls `self._client.interactions.create(model, input, response_format={...})`.
2. Guards for `interaction.output_image is None` or `interaction.output_image.data is None` → `GeminiAPIError("API returned no image data...")`.
3. Decodes `base64.b64decode(interaction.output_image.data)` and returns bytes.
4. All exceptions go through `_map_exception()`.

### Implementation — `_map_exception()` (billing guard)
```python
_BILLING_KEYWORDS = {"billing", "upgrade", "enable billing"}

# "permission" intentionally NOT in _BILLING_KEYWORDS
if (any(kw in message for kw in _BILLING_KEYWORDS)
        and status in (401, 403, 429)):
    raise GeminiBillingError(str(exc)) from exc
```
The outer parentheses enforce AND semantics. Without them, Python's `and`-before-`or` precedence would trigger `GeminiBillingError` on any error mentioning "billing" or "upgrade" regardless of HTTP status.

### Known concerns
- **KI-1 (os.environ mutation):** The `TypeError` fallback uses a plain assignment `os.environ["GEMINI_API_KEY"] = config.api_key`, which permanently mutates the process environment. Tests requiring the key to be absent must use `unittest.mock.patch.dict(os.environ, clear=True)`.
- `GeminiAPIError` is raised on `status_code=200` with billing keywords (verified in `test_gemini_provider.py::TestGeminiProviderBillingError::test_billing_not_enabled_403_raises_billing_error` and the complementary 200-status test).

---

## 5. `image_generation/providers/manual.py`

### Design intent
Accepts a list of base64 strings from the request, decodes them at construction, and returns bytes by index. Malformed input → `ManualImageError`.

### Implementation
- Constructor: iterates `images`, calls `base64.b64decode(item)` on each. `Exception` → `ManualImageError`.
- `generate(prompt, index)`: returns `self._images[index - 1]`. `IndexError` (out-of-bounds) → `ManualImageError`.
- `provider_name`: returns `"manual"`.

### Notes
- In the production path, `validate_request()` has already validated base64 syntax using `base64.b64decode(item, validate=True)` before the constructor runs. The constructor-level decode therefore acts as a second safety net for tests or direct use.
- The design notes that `validate=True` in validation is stricter than the plain `base64.b64decode` in the constructor, but both would catch the same malformed input in practice.

---

## 6. `image_generation/providers/null_provider.py`

### Design intent
Named type for test code needing a type-uniform provider reference. `generate()` always fails. Not used in any production path.

### Implementation
- `generate(prompt, index)`: raises `ImageGenerationError("Image generation is disabled")`.
- `provider_name`: returns `"null"`.

### Notes
The service does not construct `NullImageProvider` in its normal `"none"` / absent short-circuit path — it exits before constructing any provider. `NullImageProvider` is used only in `tests/phase1/test_image_service.py::TestNullImageProviderPath` to verify that the Protocol is satisfied and the exception is raised correctly.

---

## 7. `image_generation/validation.py`

### Design intent
Stateless `ImageValidationService` with class method `validate(data: bytes)`. Three checks: magic bytes, minimum size (4096 bytes), minimum dimensions (128×128). Pure-Python only — `imghdr` not used.

### Implementation — dimension parsing
- **JPEG:** scans for SOF0 (`0xFFC0`) and SOF2 (`0xFFC2`) markers. Extracts height (bytes +5/+6) and width (bytes +7/+8) from the SOF segment.
- **PNG:** reads bytes 16–19 (width, big-endian uint32) and 20–23 (height, big-endian uint32) from the IHDR chunk.
- Both use `struct.unpack_from`. Extraction failure (e.g., malformed header) is caught, a WARNING is logged, and the dimension check is skipped.

### Known concerns
- **KI-4 (`imghdr` not used):** This is by design; `imghdr` was removed in Python 3.13. The pure-Python implementation works on all supported versions.
- **KI-5 (dimension extraction failure):** If the JPEG or PNG header is malformed or truncated, `dims` is `None`, a WARNING is logged, and the check is skipped. The file still passes or fails on the magic-byte and size checks. This is the documented trade-off.

---

## 8. `image_generation/metadata.py`

### Design intent
Writes `image_generation_metadata.json` atomically (write-then-rename). Returns the assembled dict on success so `ImageGenerationService` can embed it in `build_manifest.json`. Returns `None` on disk failure.

### Implementation
1. Assembles `metadata` dict: `timestamp` (ISO-8601 UTC), `mode`, `model`, `images`.
2. Writes to `image_generation_metadata.json.tmp`.
3. Calls `os.replace(tmp, dest)` — atomic rename on POSIX; near-atomic on Windows.
4. `OSError` → WARNING log, cleanup of temp file, return `None`.
5. Returns the assembled `metadata` dict on success.

### Notes
- Using `os.replace` rather than `Path.rename` ensures cross-filesystem atomicity on most platforms. On Windows it is not strictly atomic (the destination is replaced without a true rename lock), but it is the best available option in stdlib.
- The temp file cleanup in the `except` block uses a nested try/except to avoid masking the original error.

---

## 9. `image_generation/service.py`

### Design intent
Orchestrates image generation for a single build. Provider selection, per-image retry with backoff, total-budget guard, mode determination, and metadata persistence.

### Implementation — `_make_provider()`
```
image_provider absent or "none"  →  return early dict (no provider constructed)
"manual"                          →  ManualImageProvider(request["manual_images"])
"gemini", no api_key              →  return early skipped/no_api_key dict
"gemini", key present             →  GeminiImageProvider(config)
GeminiDependencyError             →  caught, log MSG_DEPENDENCY_MISSING, return skipped/dependency_missing
```

### Implementation — total-budget guard
```python
start_time = time.monotonic()
for i, prompt in enumerate(prompts, start=1):
    if time.monotonic() - start_time > self._config.total_timeout_secs:
        attempted_count = i - 1
        # prompts[i - 1:] captures current (unattempted) + all remaining
        for remaining_i, remaining_prompt in enumerate(prompts[i - 1:], start=i):
            results.append({...status: "failed", reason: "generation_budget_exceeded"...})
        break
```
The `i - 1` slice index correctly captures the current (not-yet-attempted) prompt. Using `i` would silently drop it.

### Implementation — mode determination
```
all results "ok"              →  provider.provider_name ("gemini" or "manual")
mix of "ok" and "failed"/"skipped"  →  "partial"
all results "failed" (loop ran)     →  "failed"
empty prompts list                  →  "skipped"
pre-flight exits (_make_provider)   →  "skipped" (returned directly)
```

### Implementation — `_call_with_retry()`
Retries `GeminiRateLimitError` and `GeminiTimeoutError` with `time.sleep(min(2**attempt, 60))`. Non-retryable exceptions (`GeminiBillingError`, `GeminiAuthError`, `GeminiAPIError`, `ManualImageError`) re-raise immediately. Max retries default is 3; with `range(max_retries + 1) = range(4)`, attempts 0–3 with sleep on 0, 1, 2 and re-raise on 3.

### Known concerns
- **KI-2 (budget exhaustion):** With default settings, one image that times out every retry attempt consumes 367 s, exceeding the 300 s default budget. All remaining images are marked `failed/generation_budget_exceeded`.
- `image_generation_reason` is set only when mode is `"skipped"`. The key is absent for `"gemini"`, `"manual"`, `"partial"`, `"failed"` modes — this is by design for backward compatibility.

---

## 10. `local_builder.py` — Wave 4 Changes

### `validate_request()` extension

Added after the existing `illustration_prompts` validation block:

```python
image_provider = p.get("image_provider")
if image_provider is not None:
    if image_provider not in ("gemini", "manual", "none"):
        errors.append({"field": "image_provider",
                        "issue": "must be 'gemini', 'manual', or 'none'"})
    if image_provider == "manual":
        mi = p.get("manual_images")
        # presence, type, length checks ...
        # per-item base64 syntax check:
        try:
            _b64.b64decode(item, validate=True)
        except Exception:
            errors.append({"field": f"manual_images[{idx}]",
                            "issue": "must be a valid base64-encoded string"})
```

Base64 syntax validation ensures `ManualImageProvider.__init__` never receives a malformed item through the production HTTP path.

### `build()` Edit A — image generation call

Placed after the Mermaid SVG block and before `make_html()`:
```python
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
```

### `build()` Edit B — manifest injection

Placed after the `manifest` dict is fully assembled:
```python
if image_result and image_result.get("manifest_data"):
    manifest["image_generation"] = image_result["manifest_data"]
```

**Critical ordering:** Edit B must be after the `manifest = {...}` dict is built. Placing it before causes `NameError: name 'manifest' is not defined`.

### `make_html()` extension

- Added `image_filenames: list[str] | None = None` parameter.
- Implemented `_render_illustration(prompt, index, image_filenames)` module-level helper.
- When `image_filenames` has an entry at `index - 1`, renders `<figure><img src="..."><figcaption>...</figcaption></figure>`.
- When no entry is available (failed image, partial run, or no image provider), falls back to the existing text-prompt card. The fallback is correct and expected behaviour.
