# Phase 1 — Gemini Image Generation Integration: Requirements

**Project:** Visual Learning Automation Studio (VLAS)
**Phase:** 1 — Gemini Image Generation
**Base branch:** phase1-gemini worktree (built on Phase 0 corrections)
**Date:** 2025-07
**Revision:** 6 — Wave 1 decision (Option A: Gemini Developer API, `genai.Client(api_key=...)`) — **updated 2026-12-15 for the SDK 2.x migration: pin `google-genai>=2.34.0,<3`, default model `gemini-nano-banana-2.1`**

---

## Summary

Extend VLAS with an optional image generation capability powered by the Google Gemini API (Nano Banana model family). The integration must be entirely optional: when no API key is configured, the system behaves exactly as it does today. When a key is present, educational illustration images are generated from the prompts already produced by the Ollama Qwen3 pipeline, stored in the build output folder, and embedded in the HTML output. Manual image upload must remain available as a fallback. All existing API contracts, test suites, and rendering behaviours are preserved.

---

## Functional Requirements

### REQ-1 — Gemini is optional; no-key path is unchanged

When the `GEMINI_API_KEY` environment variable is not set, the build pipeline must complete without any image generation API calls, without raising an exception, and without altering `rendering_mode`. The response body and `build_manifest.json` must be byte-for-byte compatible with the current Phase 0 contract when no image provider is requested.

### REQ-2 — `image_provider` request field

The `/build` request body accepts a new optional field `image_provider` with allowed values `"gemini"`, `"manual"`, and `"none"`. Omitting the field or supplying `"none"` preserves the existing build behaviour completely — no images are generated and no new keys appear in the response.

### REQ-3 — `manual_images` request field

When `image_provider` is `"manual"`, the request body must include a `manual_images` field containing a list of base64-encoded PNG or JPEG image strings. Each entry maps positionally to the corresponding entry in `content.illustration_prompts`. Excess images beyond the number of prompts are ignored. Fewer images than prompts results in the remaining prompts being left without an image (non-fatal, recorded in manifest). Each item is validated as syntactically correct base64 inside `validate_request()` using `base64.b64decode(item, validate=True)` — an item that fails this check is rejected with a 400 validation error (see REQ-3a).

### REQ-3a — Base64 syntax validation for `manual_images`

`validate_request()` validates each `manual_images[i]` entry for base64 syntax using `base64.b64decode(item, validate=True)`. An entry that fails this check produces a 400 response with `"error": "Validation failed"` and a `details` entry with `"field": "manual_images[N]"` and `"issue": "must be a valid base64-encoded string"`. Image-byte validation (magic bytes, minimum size, pixel dimensions) is performed separately by `ImageValidationService` inside `service.run()` and results in a per-image `status: "failed"` entry in the manifest rather than a 400 response.

### REQ-4 — Gemini image generation flow

When `image_provider` is `"gemini"` and `GEMINI_API_KEY` is set and the account has billing enabled (Tier 1+), the service calls the Gemini Interactions API once per illustration prompt, using the model `gemini-nano-banana-2.1` by default (verified 2.x Interactions model enum). Generated image bytes are decoded from the base64 response and saved to disk as `illustration_<N>.jpg` files inside the build output folder.

### REQ-5 — Default model, resolution, and cross-validation

The default model is `gemini-nano-banana-2.1` (verified in the SDK 2.x Interactions `Model` enum; `gemini-nano-banana-3` is absent from that enum). The default resolution is `1K`. The default aspect ratio is `4:3`. Both can be overridden via environment variables `GEMINI_IMAGE_MODEL`, `GEMINI_IMAGE_SIZE`, and `GEMINI_IMAGE_ASPECT_RATIO` respectively, with the values validated against the SDK 2.x enums. The model allowlist contains five values: `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, `gemini-3-pro-image`, `nano-banana-pro-preview`. `gemini-2.5-flash-image` remains excluded as a legacy model. Valid `image_size` values are `512`, `1K`, `2K`, `4K`; `8K` is not a valid 2.x value and is rejected with a WARNING-level log and a reset to `1K`.

### REQ-6 — Retry, timeout, and total budget

Each Gemini API call uses exponential backoff starting at 1 second, doubling on each attempt, capped at 60 seconds, with a maximum of 3 retries. The per-request timeout is 90 seconds. A `429 RESOURCE_EXHAUSTED` response without billing language triggers a retry (rate-limit path). Any other non-retryable error triggers immediate failure of that individual image (see REQ-9). Additionally, `service.run()` enforces a total wall-clock budget of `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS` (default 300 seconds). When the budget is exceeded, all remaining images — including the image whose loop iteration triggered the check — are recorded as `status: "failed"`, `reason: "generation_budget_exceeded"`, and the method returns immediately.

**Timeout retry and total budget interaction:** Both `GeminiTimeoutError` and `GeminiRateLimitError` trigger retries with the same `2**attempt` backoff formula. With the default configuration (90-second timeout, 3 retries, 1+2+4 seconds backoff), the worst-case wall-clock time for a single image that times out every attempt is 90+1+90+2+90+4+90 = 367 seconds, which exceeds the default 300-second total budget. When this happens, the total budget guard fires and marks all remaining images (including any image not yet attempted when the budget is consumed) as `status: "failed"`, `reason: "generation_budget_exceeded"`. Operators must be aware that a single hanging image request can consume the entire generation budget for a build. The recommended configuration is `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS >= request_timeout_secs × (max_retries + 1)` to give every image at least one full attempt. When the total budget guard fires, a WARNING-level log is emitted that states how many images were attempted before the budget was exhausted, allowing operators to distinguish a misconfigured budget from an API availability issue.

### REQ-7 — Partial image failure must not degrade `rendering_mode`

If one or more image generation calls fail but the core pipeline (SVG, HTML, PNG, PDF) succeeds, `rendering_mode` remains whatever the core pipeline determines: `"full"` if SVG + PNG + PDF are all present, `"degraded"` if any core artifact is missing. Image generation failures are recorded in the manifest `image_generation` key and in `warnings` but must not change `rendering_mode` from `"full"` to `"degraded"`.

### REQ-8 — Free-tier / billing-not-enabled graceful fallback

When `GEMINI_API_KEY` is set but the account has no billing enabled (the API returns a billing-related error on the first call), the service must:
1. Log the exact message: `"Image generation not available: Gemini API requires a paid tier"`.
2. Record all image entries in the manifest as `status: "skipped"`, `reason: "api_billing_required"`.
3. Continue the build to completion without images.
4. Set `image_generation_mode` in the response to `"skipped"` and `image_generation_reason` to `"api_billing_required"`.
5. Not raise an unhandled exception or return an HTTP error response.

Billing errors are detected by the presence of genuinely billing-specific keywords (`"billing"`, `"upgrade"`, `"enable billing"`) in the error message **combined with** a matching HTTP status code (401, 403, or 429). The word `"permission"` alone is not a billing indicator — it appears in ordinary authentication-failure messages (e.g., "Permission denied" for a revoked key returning HTTP 403). `validate_request()` does not check for billing keywords; this classification is performed only inside `GeminiImageProvider.generate`.

### REQ-9 — Individual image failure isolation

A failure generating any single illustration image must not abort generation of the remaining images. Each image is attempted independently. Failed images are recorded with status `"failed"` and an error message in the manifest. Successfully generated images are embedded in the HTML normally.

### REQ-10 — No hardcoded secrets

`GEMINI_API_KEY` and any other credentials must be read exclusively from environment variables. They must never appear in source code, log output, build manifests, HTML output, or any generated file.

### REQ-11 — `image_generation_mode` in `/build` response

The `/build` JSON response gains a new top-level field `image_generation_mode` with one of these values:

- `"gemini"` — Gemini API was used and all images succeeded.
- `"manual"` — Manual images were supplied and all were accepted.
- `"skipped"` — The generation system did not engage: `image_provider` was absent or `"none"`, the API key was missing, a billing error was returned, or the `google-genai` dependency was absent. No per-image API call was attempted. See REQ-20 for the companion `image_generation_reason` field.
- `"partial"` — The generation loop ran but produced a mix of successes and failures (at least one `"ok"` and at least one `"failed"` or `"skipped"` per-image result).
- `"failed"` — The generation loop ran but every individual image call failed (generic errors — network, timeout, validation — not a pre-flight billing or key-missing stop). No images were produced despite the system making API calls.

This field is omitted entirely when `image_provider` is `"none"` or omitted in the request, preserving backward compatibility.

**Mapping rule:** The distinction between `"skipped"` and `"failed"` is whether the per-image loop executed. `"skipped"` is set only by `_make_provider` before the loop starts (pre-flight) or by the `GeminiBillingError` early-exit inside the loop (which also prevents remaining calls). `"failed"` is set by the mode-determination step after the loop when `results` contains only `"failed"` entries and the loop did run.

### REQ-12 — `illustration_images` in `/build` response `files` list

When images are generated or accepted (Gemini or manual), the filenames of successfully stored image files are appended to the `files` array in the `/build` response. No change to `files` occurs when no images are produced.

### REQ-13 — `image_generation` key in `build_manifest.json`

`build_manifest.json` gains a new optional `image_generation` object with the following fields:
- `mode` — same values as `image_generation_mode` (including `"failed"`).
- `model` — the Gemini model ID used, or `null` for manual/skipped/failed.
- `images` — list of per-image result objects, each containing: `index` (int), `prompt` (string), `filename` (string or null), `status` (`"ok"` / `"failed"` / `"skipped"`), `reason` (string or null), `size_bytes` (int or null).

This key is omitted from the manifest when `image_provider` is `"none"` or omitted in the request.

### REQ-14 — `image_generation_metadata.json` in output folder

After any image generation run (Gemini or manual, partial or complete), a file `image_generation_metadata.json` is written to the build output folder. It contains the same content as `manifest["image_generation"]` plus a `timestamp` field. It is always present when any image generation was attempted, even if all images failed.

### REQ-15 — HTML embedding of illustration images

`make_html()` is extended to embed generated illustration images as `<img>` tags inside the "Illustration prompts" section. When an image file exists for a prompt, the section renders `<figure><img src="illustration_<N>.jpg" ...><figcaption>[prompt text]</figcaption></figure>`. When no image file exists for a prompt (skipped, failed, or no image_provider), the section renders the existing text-prompt card, identical to current behaviour. The `_render_illustration` helper explicitly handles the case where a prompt index is not present in `image_filenames` (because that image failed) by falling back to the text card — this is correct and expected behaviour, not an error.

### REQ-16 — Manual upload fallback always available

The `ManualImageProvider` path is available regardless of whether `GEMINI_API_KEY` is set. Supplying `image_provider: "manual"` with valid `manual_images` always produces stored image files and HTML embedding.

### REQ-17 — `/build` and `/health` contracts unchanged for existing callers

Requests that do not include `image_provider` receive responses identical in structure to Phase 0. No existing field is removed or renamed. The `/health` endpoint is unchanged.

### REQ-18 — Existing test suites pass without modification

- `test_outputs.py` passes without any changes to its test code. Zero failures, zero errors.
- `test_regression.py` passes without any changes to its test code. Zero failures, zero errors.
- `automation/tests/test_full_cycle.py` passes without any changes to its test code. All `assert_pass` calls print `PASS`, exit code 0.

### REQ-19 — Exact log message strings are interface contracts

The following log message strings are acceptance-tested with substring matching and must be emitted exactly as written, defined as named constants in `image_generation/constants.py`:

- `MSG_NO_API_KEY = "Image generation disabled: GEMINI_API_KEY environment variable is not set"`
- `MSG_BILLING_REQUIRED = "Image generation not available: Gemini API requires a paid tier"`

Both constants are referenced from `service.py` and from the acceptance criteria. No implementation may use a paraphrase of these strings.

A third constant `MSG_DEPENDENCY_MISSING = "google-genai package not installed — run: pip install google-genai"` is defined for consistency, but it is **not part of automated acceptance testing** because triggering the import-failure path in a standard CI environment requires uninstalling the package at test time, which is impractical. `MSG_DEPENDENCY_MISSING` is defined so that `service.py` references a canonical string rather than an inline literal. Any team that wishes to test it may use `unittest.mock.patch('builtins.__import__')` to simulate the missing-package path.

### REQ-20 — `image_generation_reason` field in response

When `image_generation_mode` is `"skipped"` due to a non-request-level cause (key absent, billing error, dependency missing), the `/build` JSON response includes a companion field `image_generation_reason` with one of: `"no_api_key"`, `"api_billing_required"`, `"dependency_missing"`. This field is omitted when mode is `"gemini"`, `"manual"`, `"partial"`, or `"failed"` — those modes are self-explanatory and need no supplemental reason.

---

## Non-Functional Requirements

### REQ-NF-1 — Dependency isolation

The `google-genai` Python package is an optional dependency. Its absence must not cause an `ImportError` at module load time. The import is deferred to the `GeminiImageProvider` constructor. If `google-genai` is not installed when `GeminiImageProvider` is instantiated, a `GeminiDependencyError` (a domain exception) is raised immediately with a clear install instruction. No `google.api_core` or `google-cloud-core` classes are imported anywhere in the `image_generation` package — exception mapping is performed via HTTP status codes and message string inspection on the raw exception, not by catching `google.api_core` class instances.

### REQ-NF-2 — No paid side-effects in tests

All automated tests that exercise the Gemini provider use mocks. No test must make a real Gemini API call. A separate smoke-test script (`tests/phase1/smoke_gemini.py`) is provided for manual validation against a real key.

### REQ-NF-3 — Image validation before storage

Before writing any image bytes to disk, the system validates: magic bytes (JPEG `FF D8 FF` or PNG `89 50 4E 47`), minimum file size (4,096 bytes), and minimum pixel dimensions (128 × 128). Images that fail validation are rejected with status `"failed"` and reason `"invalid_image"`. Dimension parsing uses pure-Python JPEG SOF marker and PNG IHDR byte parsing — the standard library `imghdr` module is not used (removed in Python 3.13).

### REQ-NF-4 — Deterministic asset naming

Images are named `illustration_1.jpg`, `illustration_2.jpg`, etc. (1-indexed, matching prompt order). JPEG is the default format. PNG is used only when the API returns `image/png`. The extension reflects the actual MIME type of the returned bytes.

### REQ-NF-5 — SynthID watermark acknowledgement

Generated images carry Google's invisible SynthID watermark. This is documented in the README and known limitations. No attempt is made to strip or detect it.

### REQ-NF-6 — SDK version constraint

The `google-genai` Python package must be pinned to `>=2.34.0,<3`. The server rejects the legacy 1.x Interactions schema (live HTTP 400, 2026-12-15), so the lower bound is the newest stable release in the 2.x line, `2.34.0` (source: `https://pypi.org/pypi/google-genai/json`, re-checked 2026-12-15). The upper bound `<3` follows the SDK README guidance to pin below 3.0.0 (3.x flips the default API version and HTTP client). The SDK requires Python >= 3.11. The SDK is imported as `from google import genai`. This version constraint must appear in `requirements.txt` as:

```
# Optional: required for Gemini image generation (image_provider=gemini)
google-genai>=2.34.0,<3
```

The `api_key` constructor kwarg (`genai.Client(api_key=...)`) is confirmed to work in `google-genai>=2.0.0`. No `TypeError` fallback and no `os.environ` mutation for the API key is needed or permitted.

### REQ-NF-7 — API key never in logs, exceptions, or output files

The Gemini API key must never appear in:
- Application log messages (any log level)
- Exception messages (`str(exc)`, `exc.args`)
- Generated files (`image_generation_metadata.json`, `build_manifest.json`, `index.html`)
- Any other console or file output

Any code path that might include the key string must apply the `_redact_key(text, api_key)` sanitisation before logging or raising. Exception messages from the SDK that include the key must be sanitised before being re-raised as domain exceptions.

---

## Acceptance Criteria

See `acceptance_criteria.md` for the complete, testable list.

---

## Out of Scope

- Multi-turn iterative image editing (Gemini multi-turn Interactions API).
- Image upsampling beyond the requested resolution.
- Vertex AI / service-account authentication path.
- SVG-layered image output from Nano Banana 3.
- Storing images in cloud storage (S3, GCS) — local disk only in Phase 1.
- A UI for configuring image generation settings.
- Automatic model fallback if the primary model is unavailable.
- Image generation for topics processed before Phase 1 is deployed (no back-fill).
- Charged usage caps or billing enforcement within VLAS — the Gemini API enforces its own limits.
- Phase 2 features (batch generation, caching, gallery view).

---

## Assumptions

1. The Gemini API model IDs documented in `gemini_api_feasibility.md` are accurate as of research date 2025-07; the SDK 2.x migration (2026-12-15) restricts configurable models to the verified 2.x enum ids.
2. The `google-genai` SDK encapsulates the Interactions API endpoint internally. No direct HTTPS calls to `generativelanguage.googleapis.com` are made by VLAS code.
3. The `google-genai` Python SDK is installable in the target environment via `pip install google-genai`.
4. The existing `local_builder.py` server remains the deployment unit; no containerisation or new server process is introduced in Phase 1.
5. The `illustration_prompts` list in the content payload is the source of all image generation prompts; no additional prompt engineering step is required beyond the text already produced by Ollama.

---

## Review Response Notes (Revision 5)

| Finding | Action |
|---|---|
| **F-04 (HIGH)** — SDK version constraint | **Addressed.** REQ-NF-6 added: `google-genai>=2.34.0,<3` version constraint, confirmed `api_key` kwarg support, no `TypeError`/env-mutation fallback. |
| **F-08 (MEDIUM)** — API key redaction | **Addressed.** REQ-NF-7 added: key must never appear in logs, exceptions, or any generated file. |

## Review Response Notes (Revision 4)

| Finding | Action |
|---|---|
| **F-01 (HIGH)** — `"permission"` in billing keywords causes `GeminiAuthError` to be unreachable for 403 auth failures | **Addressed.** `"permission"` removed from the billing keyword set. REQ-8 updated to explicitly document that `"permission"` is auth language, not billing language, and to state the correct keyword set (`"billing"`, `"upgrade"`, `"enable billing"`). |
| **F-02 (HIGH)** — Timeout-retry × total-budget interaction undocumented | **Addressed.** REQ-6 extended with an explicit paragraph documenting the worst-case wall-clock time (367s with defaults), the production implication (one hanging image can consume the entire budget), the recommended configuration rule, and the requirement for a WARNING-level log when the total budget guard fires. |
| **F-03 (MEDIUM)** — `validate_request()` does not check base64 syntax; `ManualImageError` from constructor propagates as non-structured 400 | **Addressed.** REQ-3 updated to require base64 syntax validation inside `validate_request()` using `base64.b64decode(item, validate=True)`. REQ-3a added as a standalone requirement documenting this boundary (base64 syntax → 400 from `validate_request`; image bytes → per-image failure from `ImageValidationService`). The error handling table in design.md will reflect this corrected path. |
| **F-04 (MEDIUM)** — `os.environ.setdefault` in `TypeError` fallback may not behave as intended and permanently mutates process environment undocumented | **Addressed** in design.md (see that document's review response). No requirements change needed — this is a design/implementation concern, not a requirements-level decision. |
| **F-05 (NIT)** — `gemini-2.5-flash-image` exclusion from allowlist unexplained | **Addressed.** REQ-5 updated with an explicit sentence explaining the exclusion: legacy model, feasibility research Section 1 recommends migration to `gemini-3.1-flash-lite-image`. |

## Review Response Notes (Wave 1 — Revision 6)

| Item | Verification | Outcome |
|---|---|---|
| **API surface selection (Option A vs B)** | Official docs confirm Imagen is shut down; Nano Banana models are available on Developer API | **Option A selected and confirmed.** No requirements changes needed. |
| **Default model `gemini-nano-banana-2.1`** | `gemini-nano-banana-3` is absent from the SDK 2.x Interactions `Model` enum; `gemini-nano-banana-2.1` is present | **Updated 2026-12-15 (SDK 2.x migration).** Default model changed to `gemini-nano-banana-2.1`. |
| **SDK version `google-genai>=2.34.0,<3`** | Legacy 1.x Interactions schema rejected live with HTTP 400; `2.34.0` is the newest stable 2.x release (`pypi.org/pypi/google-genai/json`) | **Updated 2026-12-15.** Pin migrated to the 2.x SDK line. |
| **`GEMINI_API_KEY` env var** | SDK README "Create a client": `genai.Client(api_key='GEMINI_API_KEY')` — API key name confirmed | **Correct. No change.** |
| **`GEMINI_IMAGE_MODEL` default** | `gemini-nano-banana-2.1` verified in the 2.x model enum | **Updated 2026-12-15.** Default is `gemini-nano-banana-2.1`. |
| **`GEMINI_IMAGE_SIZE` default `1K`** | `1K` confirmed supported on all Nano Banana models | **Correct. No change.** |
| **`GEMINI_IMAGE_ASPECT_RATIO` default `4:3`** | `4:3` confirmed in supported aspect ratio set | **Correct. No change.** |
| **`response_format` parameter** | Confirmed used in multi-turn Python example for format/size control | **Correct. No change.** |
| **8K cross-validation** | `8K` is not a value in the 2.x `image_size` enum (`512`, `1K`, `2K`, `4K`) | **Updated 2026-12-15.** Cross-validation removed; `8K` is rejected by the size allowlist. |
