# Phase 1 — Gemini Image Generation Integration: Phase Summary

**Project:** Visual Learning Automation Studio (VLAS)
**Phase:** 1 — Gemini Image Generation
**Branch:** phase1-gemini (worktree)
**Date:** 2025-07
**Spec revision:** 4

---

## 1. What Phase 1 Delivers

Phase 1 adds an optional, provider-based image generation capability to VLAS. When a Gemini API key is present and billing is enabled, the pipeline generates educational illustration images from prompts already produced by the Ollama Qwen3 content pipeline and embeds them in the HTML output. When no key is present or when image generation is explicitly disabled, the system behaves exactly as it did after Phase 0.

### Delivered capabilities

| Capability | Delivery |
|---|---|
| Provider abstraction (`ImageGenerationProvider` Protocol) | `image_generation/providers/base.py` |
| Gemini API integration (`GeminiImageProvider`) | `image_generation/providers/gemini.py` |
| Manual image upload fallback (`ManualImageProvider`) | `image_generation/providers/manual.py` |
| No-op provider (`NullImageProvider`) | `image_generation/providers/null_provider.py` |
| Orchestration with retry and total-budget guard (`ImageGenerationService`) | `image_generation/service.py` |
| Image byte validation — magic bytes, size, dimensions (`ImageValidationService`) | `image_generation/validation.py` |
| Metadata persistence (`ImageMetadataRepository`) | `image_generation/metadata.py` |
| Configuration from environment variables with cross-validation (`ImageGenerationConfig`) | `image_generation/config.py` |
| Acceptance-tested log message constants | `image_generation/constants.py` |
| Domain exception hierarchy | `image_generation/exceptions.py` |
| `validate_request()` extension — `image_provider`, `manual_images`, base64 syntax | `local_builder.py` |
| `build()` integration — image generation call + manifest injection | `local_builder.py` |
| `make_html()` extension — `<img>` embedding with text-card fallback | `local_builder.py` |
| Phase 1 unit and integration test suite | `tests/phase1/` |
| Gemini API feasibility documentation | `docs/phase1/gemini_api_feasibility.md` |
| Model comparison | `docs/phase1/model_comparison.md` |
| Cost and limitations | `docs/phase1/cost_and_limitations.md` |

---

## 2. Provider Architecture

The image generation subsystem is a self-contained Python package at `image_generation/` in the worktree root. It is called by `local_builder.py` after the Mermaid SVG step and before `make_html()`.

```
image_generation/
    __init__.py               # re-exports ImageGenerationService
    config.py                 # reads env vars → ImageGenerationConfig (frozen dataclass)
    constants.py              # acceptance-tested log message constants
    exceptions.py             # domain exception hierarchy
    validation.py             # ImageValidationService — magic bytes, size, dimensions
    metadata.py               # ImageMetadataRepository — writes image_generation_metadata.json
    service.py                # ImageGenerationService — orchestrator
    providers/
        __init__.py           # re-exports all four providers
        base.py               # ImageGenerationProvider Protocol
        gemini.py             # GeminiImageProvider
        manual.py             # ManualImageProvider
        null_provider.py      # NullImageProvider
```

### Provider selection (in `service._make_provider`)

```
image_provider field absent or "none"  →  short-circuit return (no provider constructed)
image_provider = "manual"              →  ManualImageProvider(request["manual_images"])
image_provider = "gemini", key absent  →  skipped/no_api_key (no provider constructed)
image_provider = "gemini", key present →  GeminiImageProvider(config)
```

The short-circuit on `None`/`"none"` means zero new code runs for callers that do not request image generation. This is the backward-compatibility guarantee.

---

## 3. Gemini Integration

`GeminiImageProvider` wraps the `google-genai` SDK. It calls `client.interactions.create()` once per illustration prompt. Each call uses the configured model (default `gemini-nano-banana-2.1`), image size (default `1K` / 1024×1024), and aspect ratio (default `4:3`).

The retry and total-budget logic lives in `ImageGenerationService._call_with_retry()` and the per-image loop in `service.run()`. The provider itself makes exactly one attempt per `generate()` call.

---

## 4. Manual Fallback

`ManualImageProvider` accepts a list of base64-encoded image strings supplied in the `/build` request body under `manual_images`. It decodes them at construction time and returns bytes by index. Manual images go through the same `ImageValidationService` checks as Gemini-generated images. The `validate_request()` function validates base64 syntax before the provider is constructed, so malformed entries produce a 400 response rather than a mid-build exception.

---

## 5. NullImageProvider

`NullImageProvider.generate()` always raises `ImageGenerationError("Image generation is disabled")`. It exists as a named type for test code that needs a type-uniform provider reference. The service does not construct it in any production path.

---

## 6. `local_builder.py` Integration (Wave 4 Changes)

Three changes were made to `local_builder.py`:

**`validate_request()` extension:** Validates the new optional `image_provider` field (`"gemini"`, `"manual"`, `"none"`) and the `manual_images` list, including per-item base64 syntax validation using `base64.b64decode(item, validate=True)`.

**`build()` integration — two edits:**
- Edit A (after Mermaid SVG, before `make_html()`): conditionally imports and calls `ImageGenerationService.run()`. Adds `image_generation_mode` and `image_generation_reason` to the response dict. Extends `r["files"]` with generated image filenames.
- Edit B (after the `manifest` dict is constructed): adds `manifest["image_generation"]` from the service result. Must appear after the `manifest` dict is built to avoid `NameError`.

**`make_html()` extension:** Accepts an optional `image_filenames` parameter. The new `_render_illustration()` helper renders either an `<img>` tag inside a `<figure>` (when a file is available for that prompt index) or the existing text-prompt card (when no file is available). The fallback is correct and expected behaviour for partially-failed runs.

---

## 7. Architecture Decisions

### SDK over direct HTTPS

The `google-genai` Python SDK is used rather than direct HTTPS calls to `generativelanguage.googleapis.com`. The SDK handles authentication, the `Api-Revision` header, serialisation, and error mapping automatically. Direct HTTPS would require VLAS to maintain all of that itself with no benefit.

### Protocol over ABC

`ImageGenerationProvider` is a `typing.Protocol` with `runtime_checkable`, not an abstract base class. Protocol (structural subtyping) lets each provider be developed and tested in isolation without an import chain through the base module.

### Lazy import of `google-genai`

`from google import genai` is deferred to `GeminiImageProvider.__init__`. No `google.genai` import at module level anywhere in the package. This means the entire `image_generation` package imports cleanly whether or not `google-genai` is installed. If it is not installed, `GeminiDependencyError` is raised only when `GeminiImageProvider` is instantiated.

### Frozen dataclass for config

`ImageGenerationConfig` is a frozen dataclass populated once at startup from environment variables. It is passed explicitly into `ImageGenerationService`. Tests inject a custom config rather than patching environment variables at the global level.

### No `google.api_core` or `google-cloud-core`

Error mapping in `GeminiImageProvider.generate()` is performed by inspecting `status_code` attributes and message strings on the raw exception. `google.api_core.exceptions` belongs to the `google-cloud-core` package, which is a separate optional dependency not required by `google-genai`. Importing it would couple VLAS to an additional transitive dependency with no benefit.

---

## 8. Provider Selection Rationale

The five-model allowlist in `config.py` covers all currently stable Gemini image generation models documented in the feasibility research as of 2025-07:

- `gemini-nano-banana-2.1` — default; verified 2.x Interactions model enum id
- `gemini-nano-banana-3` — docs-listed but absent from the SDK 2.x model enum; not configurable
- `nano-banana-pro-preview` — verified 2.x Interactions model enum id
- `gemini-nano-banana-2.1` — good quality/speed balance
- `gemini-3.1-flash-image` — previous-generation workhorse
- `gemini-3.1-flash-lite-image` — fastest and cheapest; migration target from the legacy model
- `gemini-3-pro-image` — premium quality with Thinking capability

`gemini-2.5-flash-image` is intentionally excluded. The feasibility research (Section 1) documents it as a legacy model with a recommended migration path to `gemini-3.1-flash-lite-image`.

---

## 9. Known Limitations

| Ref | Description |
|---|---|
| KI-1 | `os.environ` is permanently mutated when the `google-genai` SDK does not accept `api_key` as a constructor keyword argument. The `TypeError` fallback sets `GEMINI_API_KEY` in the process environment. Test cases that require the key to be absent must run before any `GeminiImageProvider` construction, or use `unittest.mock.patch.dict(os.environ, clear=True)`. |
| KI-2 | The total generation budget (`GEMINI_IMAGE_TOTAL_TIMEOUT_SECS`, default 300 s) can be exhausted by a single slow or timing-out image request. With default settings, one image that times out on every retry attempt consumes 90+1+90+2+90+4+90 = 367 s, exceeding the 300 s budget. All remaining images are marked `failed` with reason `generation_budget_exceeded`. Operators should set `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS` ≥ `request_timeout_secs × (max_retries + 1)` = 360 s or higher. |
| KI-3 | `gemini-2.5-flash-image` is excluded from the model allowlist. It is a legacy model; the feasibility research recommends migration to `gemini-3.1-flash-lite-image`. Supplying it via `GEMINI_IMAGE_MODEL` will trigger a WARNING and fall back to `gemini-nano-banana-2.1`. |
| KI-4 | The standard library `imghdr` module is not used in `ImageValidationService`. It was removed in Python 3.13. Dimension parsing uses pure-Python JPEG SOF marker scanning and PNG IHDR byte parsing instead. If the image header is malformed or truncated, dimension extraction fails silently with a WARNING log, and the size/magic-byte checks are still applied. |
| KI-5 | JPEG dimension parsing uses only SOF0 (baseline) and SOF2 (progressive) markers. Progressive JPEGs with rare marker layouts may not have their dimensions extracted. The file still passes validation if magic bytes and size checks pass; a WARNING is logged. |
| KI-6 | Generated images carry Google's invisible SynthID watermark. No attempt is made to detect or strip it. This is documented in `README.md` and `docs/phase1/cost_and_limitations.md`. |
| KI-7 | The `illustration_image` check in `_render_illustration()` uses `index - 1` lookup in `image_filenames`. A run where only some images succeeded produces a partial `index.html` with `<img>` tags for successful images and text-card fallbacks for failed ones. This is by design and matches the Phase 1 requirements. |
