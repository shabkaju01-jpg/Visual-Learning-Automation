# Phase 1 — Gemini Image Generation Integration: Acceptance Criteria

**Project:** Visual Learning Automation Studio (VLAS)
**Phase:** 1 — Gemini Image Generation
**Date:** 2025-07
**Revision:** 5 — addresses ChatGPT review findings F-01, F-06, F-07, F-08, F-09 (Revision 4 review)

Phase 1 is DONE when every criterion below is met. Each criterion is independently verifiable.

---

## AC-1 — Gemini path: images generated and embedded

**Precondition:** `GEMINI_API_KEY` is set to a valid key for a paid-tier account (Tier 1+).

**Test action:** POST `/build` with a standard content payload and `"image_provider": "gemini"`.

**Expected results:**
1. HTTP response is 200.
2. Response JSON contains `"image_generation_mode": "gemini"`.
3. Response `files` list contains at least one entry matching `illustration_N.jpg` or `illustration_N.png`.
4. The named files exist on disk in the build output folder and each file is larger than 4,096 bytes.
5. `index.html` in the output folder contains at least one `<img src="illustration_` tag.
6. `build_manifest.json` contains an `image_generation` key with `"mode": "gemini"` and at least one image entry with `"status": "ok"`.
7. `image_generation_metadata.json` exists in the output folder.

---

## AC-2 — Free-tier restricted: graceful fallback with clear message

**Precondition:** `GEMINI_API_KEY` is set to a valid key for a free-tier account (no billing enabled). The API will return a billing-related error.

**Test action:** POST `/build` with a standard content payload and `"image_provider": "gemini"`.

**Expected results:**
1. HTTP response is 200 (no server error).
2. Response JSON contains `"image_generation_mode": "skipped"`.
3. Response JSON contains `"image_generation_reason": "api_billing_required"`.
4. Response `files` list contains no `illustration_` entries.
5. `build_manifest.json` exists, contains `"image_generation"` with `"mode": "skipped"` and all image entries having `"status": "skipped"` and `"reason": "api_billing_required"`.
6. Application logs contain the exact substring: `"Image generation not available: Gemini API requires a paid tier"` (defined in `image_generation.constants.MSG_BILLING_REQUIRED`).
7. `image_generation_metadata.json` exists in the output folder.
8. `index.html` is generated and contains no broken `<img>` tags — illustration sections render as text-prompt cards.
9. `rendering_mode` in the response is not changed from what it would have been without image generation (i.e., `"full"` if SVG/PNG/PDF succeeded, `"degraded"` if any core artifact failed).

---

## AC-3 — No API key: build completes unchanged

**Precondition:** `GEMINI_API_KEY` is not set in the environment.

**Test action A:** POST `/build` with a standard content payload and NO `image_provider` field.

**Expected results:**
1. HTTP response is 200.
2. Response JSON is structurally identical to a Phase 0 response — no `image_generation_mode` key is present and no `image_generation_reason` key is present.
3. `build_manifest.json` does not contain an `image_generation` key.
4. No `illustration_` files exist in the output folder.
5. `rendering_mode` is determined solely by the core pipeline (SVG/PNG/PDF).

**Test action B:** POST `/build` with the same payload and `"image_provider": "gemini"`.

**Expected results:**
1. HTTP response is 200.
2. Response JSON contains `"image_generation_mode": "skipped"`.
3. Response JSON contains `"image_generation_reason": "no_api_key"`.
4. Application logs contain the exact substring: `"Image generation disabled: GEMINI_API_KEY environment variable is not set"` (defined in `image_generation.constants.MSG_NO_API_KEY`).
5. Build otherwise completes with the same artifacts as Test action A.

---

## AC-4 — `image_provider=none`: existing contract 100% unchanged

**Precondition:** Any environment (key set or not).

**Test action:** POST `/build` with a standard content payload and `"image_provider": "none"`.

**Expected results:**
1. HTTP response is 200.
2. Response JSON is structurally identical to a response from the same payload without any `image_provider` field.
3. No `image_generation_mode` key in the response.
4. No `image_generation_reason` key in the response.
5. No `image_generation` key in `build_manifest.json`.
6. No `illustration_` files in the output folder.
7. `rendering_mode`, `files`, `warnings`, and all other existing fields are unchanged.

---

## AC-5 — `image_provider=manual` + base64 PNG: images stored and embedded

**Precondition:** None (no API key required).

**Test action:** POST `/build` with a standard content payload, `"image_provider": "manual"`, and `"manual_images"` containing at least one valid base64-encoded PNG image string (must be a real PNG, ≥4096 bytes, ≥128×128 px to pass `ImageValidationService`).

**Expected results:**
1. HTTP response is 200.
2. Response JSON contains `"image_generation_mode": "manual"`.
3. Response `files` list contains `illustration_1.png` (or `.jpg` matching the MIME type).
4. `illustration_1.png` exists on disk in the output folder and is larger than 4,096 bytes.
5. `index.html` contains `<img src="illustration_1.png"` (or `.jpg`).
6. `build_manifest.json` contains `"image_generation"` with `"mode": "manual"` and the image entry having `"status": "ok"`.
7. `image_generation_metadata.json` exists in the output folder.

---

## AC-6 — `test_outputs.py` passes

**Test action:** `python -m pytest test_outputs.py -v` from the worktree root.

**Expected result:** All tests pass. Zero failures. Zero errors.

---

## AC-7 — `test_regression.py` passes

**Test action:** `python -m pytest test_regression.py -v` from the worktree root.

**Expected result:** All tests pass. Zero failures. Zero errors.

---

## AC-8 — `test_full_cycle.py` passes

**Test action:** `python automation/tests/test_full_cycle.py` from the worktree root.

**Expected result:** All `assert_pass` calls print `PASS`. Exit code 0. Zero failures.

---

## AC-9 — `image_generation_metadata.json` present after any image generation attempt

**Precondition:** Any call where `image_provider` is `"gemini"` or `"manual"` (even if all images fail).

**Test action:** POST `/build` with `"image_provider": "gemini"` where the mock or real provider fails for every prompt.

**Expected results:**
1. `image_generation_metadata.json` exists in the output folder.
2. The file contains valid JSON with `"mode"`, `"model"`, `"images"`, and `"timestamp"` keys.
3. Each entry in `"images"` has `"status": "failed"` or `"status": "skipped"`.

---

## AC-10 — Partial image failure does not change `rendering_mode`

**Precondition:** Environment where SVG, PNG, and PDF all generate successfully (full mode). `image_provider="gemini"`. Mock provider: first prompt succeeds, second fails.

**Test action:** POST `/build`.

**Expected results:**
1. HTTP response is 200.
2. `rendering_mode` in the response is `"full"` (same as it would be with no image generation).
3. `image_generation_mode` in the response is `"partial"`.
4. `illustration_1.jpg` exists in the output folder (the successful image).
5. `illustration_2.jpg` does not exist in the output folder.
6. The image entry for prompt 2 in `build_manifest.json["image_generation"]["images"]` has `"status": "failed"`.

---

## AC-11 — New Phase 1 unit tests pass

**Test action:** `python -m pytest tests/phase1/ -v` from the worktree root (excludes `smoke_gemini.py` — not in CI).

**Expected result:** All unit and integration tests in `tests/phase1/` pass. Zero failures. Zero errors. No real API calls are made.

---

## AC-12 — No hardcoded secrets

**Test action:** `git grep -r "AIza" .` and `git grep -r "GEMINI_API_KEY\s*=" .` (excluding `.env` and `README`).

**Expected result:** No matches in any source file (`.py`), template, or config file. `GEMINI_API_KEY` only appears as a string key in `config.py` where it is read from `os.environ`, and in documentation.

---

## AC-13 — Invalid `image_provider` value returns 400

**Test action:** POST `/build` with `"image_provider": "unsupported_provider"`.

**Expected results:**
1. HTTP response is 400.
2. Response JSON contains `"status": "error"` and `"error": "Validation failed"`.
3. `details` array contains an entry with `"field": "image_provider"`.

---

## AC-14 — Missing `manual_images` when `image_provider=manual` returns 400

**Test action:** POST `/build` with `"image_provider": "manual"` and no `manual_images` field.

**Expected results:**
1. HTTP response is 400.
2. Response JSON contains `"status": "error"` and `"error": "Validation failed"`.
3. `details` array contains an entry with `"field": "manual_images"`.

---

## AC-15 — invalid 8K image_size rejected in config (SDK 2.x)

**Test action:** Set `GEMINI_IMAGE_SIZE=8K`, then start the service and POST `/build` with `"image_provider": "gemini"` (mock provider).

**Expected results:**
1. Application logs contain a WARNING-level message mentioning `8K` and that `image_size` has been reset to `1K` (`8K` is not a value in the 2.x Interactions `image_size` enum; valid values are `512`, `1K`, `2K`, `4K`).
2. The mock provider receives a `response_format` dict with `"image_size": "1K"` (not `"8K"`). The `response_format` parameter is part of the `client.interactions.create()` Interactions API call — this is the correct parameter name for image configuration.

---

## AC-16 — `google.api_core` not imported

**Test action:** With `google-genai` installed but `google-cloud-core` not installed, import the `image_generation` package.

**Expected result:** No `ModuleNotFoundError` or `ImportError`. The package imports cleanly. `GeminiImageProvider` can be instantiated (with a fake key).

---

## AC-17 — All-failed generic errors produce `image_generation_mode: "failed"`, not `"skipped"`

**Precondition:** `GEMINI_API_KEY` is set. Mock provider raises `GeminiAPIError` (not `GeminiBillingError`) for every prompt.

**Test action:** POST `/build` with `"image_provider": "gemini"` and mock provider configured to fail all calls with `GeminiAPIError`.

**Expected results:**
1. HTTP response is 200.
2. Response JSON contains `"image_generation_mode": "failed"`.
3. Response JSON does **not** contain an `"image_generation_reason"` key (the per-image reason fields in the manifest carry the error details).
4. `build_manifest.json` contains `"image_generation"` with `"mode": "failed"` and all image entries having `"status": "failed"`.
5. `image_generation_metadata.json` exists in the output folder with `"mode": "failed"`.
6. `rendering_mode` in the response is unchanged from what the core pipeline would have produced (image-generation failures do not affect `rendering_mode`).

---

## AC-18 — Billing guard requires both keyword AND status code

**Precondition:** Unit test environment. `google-genai` mocked.

**Test action:** Configure mock SDK to raise an exception with `status_code=200` and `str(exc)` containing `"billing"`.

**Expected result:** `GeminiImageProvider.generate` raises `GeminiAPIError`, **not** `GeminiBillingError`. A billing error requires both billing-related language in the message and an HTTP status of 401, 403, or 429.

---

## AC-19 — SDK uses `response_format` (Interactions API) not `response_modalities` (legacy path)

**Precondition:** Unit test environment. `google-genai` mocked.

**Test action:** Construct a `GeminiImageProvider` with a fake config and mock SDK. Call `generate("test prompt", 1)`. Inspect the keyword arguments passed to the mock `client.interactions.create()`.

**Expected results:**
1. The mock is called with a `response_format` kwarg that is a dict with `"type": "image"`.
2. The mock is called with a `response_format` kwarg that includes `"mime_type"`, `"aspect_ratio"`, and `"image_size"` keys.
3. No `response_modalities` kwarg is passed to `client.interactions.create()`.
4. The call is on `self._client.interactions.create`, not `self._client.models.generate_content`.

**Rationale:** `response_format={"type":"image",...}` is the correct parameter for `client.interactions.create()` (Interactions API, confirmed from official docs 2025-07-15). `response_modalities=["IMAGE"]` applies only to the legacy `generate_content` path and must NOT be used with the Interactions API.

---

## AC-20 — API key never appears in exception messages, logs, or manifest

**Precondition:** Unit test environment. `google-genai` mocked.

**Test action:**
1. Construct a `GeminiImageProvider` with a known fake API key (e.g., `"FAKE_KEY_1234567890"`).
2. Configure the mock SDK to raise an exception whose `str()` contains the API key string.
3. Call `generate("test prompt", 1)`.
4. Capture all log output and the raised exception.

**Expected results:**
1. The raised domain exception's `str()`, `args`, and `message` (if present) do NOT contain the string `"FAKE_KEY_1234567890"`.
2. No log message at any level contains the string `"FAKE_KEY_1234567890"`.
3. After running a full failed generation and recording results, no entry in `image_generation_metadata.json` contains the key string.

---

## AC-21 — `ImageValidationService` rejects corrupt-but-valid-header PNG

**Precondition:** Pillow is installed (or pure-Python fallback with IEND check is active).

**Test action:** Construct a byte sequence that starts with valid PNG magic bytes (`\x89PNG`), is ≥ 4096 bytes, has a valid IHDR with dimensions ≥ 128×128, but has a truncated/corrupt IDAT chunk (and no IEND marker). Pass to `ImageValidationService.validate()`.

**Expected results:**
1. `ImageValidationError` is raised.
2. The error message contains "truncated" or "corrupt" or "IEND" (describing the structural defect).
3. The image is NOT accepted as valid.

---

## AC-22 — `ImageValidationService` rejects corrupt-but-valid-header JPEG

**Precondition:** Pillow is installed (or pure-Python fallback with EOI check is active).

**Test action:** Construct a byte sequence that starts with valid JPEG magic bytes (`\xff\xd8\xff`), is ≥ 4096 bytes, has a valid SOF marker with dimensions ≥ 128×128, but is truncated before the JPEG End of Image marker (`\xff\xd9`). Pass to `ImageValidationService.validate()`.

**Expected results:**
1. `ImageValidationError` is raised.
2. The error message contains "truncated" or "corrupt" or "EOI" (describing the structural defect).
3. The image is NOT accepted as valid.

---

## AC-23 — Budget exceeded before first image: all prompts appear in results

**Precondition:** Unit test environment. Mock service configuration with `total_timeout_secs=0` (or elapsed time already exceeds budget on first iteration).

**Test action:** Call `ImageGenerationService.run()` with `image_provider="gemini"`, API key set, and 3 prompts. Configure mock so that budget is exceeded before the first image attempt.

**Expected results:**
1. All 3 prompt entries appear in the results with `status: "failed"` and `reason: "generation_budget_exceeded"`.
2. Zero images are present in the returned `image_filenames` list.
3. A WARNING-level log is emitted stating `"after 0 image(s)"`.
4. No prompt is silently dropped from the results.

---

## AC-24 — Budget exceeded mid-sequence: remaining prompts recorded correctly

**Precondition:** Unit test environment. Mock provider succeeds for prompt 1, then budget is exceeded before prompt 2.

**Test action:** Call `ImageGenerationService.run()` with 3 prompts. First image succeeds, then remaining budget = 0.

**Expected results:**
1. Prompt 1 result: `status: "ok"`.
2. Prompts 2 and 3 results: `status: "failed"`, `reason: "generation_budget_exceeded"`.
3. `image_generation_mode` in result is `"partial"`.
4. WARNING-level log emitted stating `"after 1 image(s)"`.

---

## AC-25 — Per-request timeout respects remaining budget formula

**Precondition:** Unit test environment. Mock provider succeeds.

**Test action:** Configure `total_timeout_secs=120`, `request_timeout_secs=90`. Run with 3 prompts. After 1 prompt succeeds (60s elapsed), verify the timeout passed to the second provider call.

**Expected results:**
1. `remaining_budget = 120 - 60 = 60s`, `remaining_prompts = 2`.
2. Per-request timeout for prompt 2 = `min(90, 60/2) = min(90, 30) = 30s`.
3. The timeout value passed to the provider call reflects the formula result.

---

## AC-26 — Integration tests require live builder before PR merge

**Precondition:** `local_builder.py` is running on port 8765.

**Test action:** `python -m pytest tests/phase1/test_pipeline_integration.py -v` with the builder running.

**Expected results:**
1. Zero skipped tests (all 10 previously-skipped tests now run).
2. Zero failures.
3. Zero errors.

This criterion must be met before creating the PR. It is currently blocked by the missing live-builder environment. See tasks.md Step 25 for the integration-test pre-PR step.

---

## Review Response Notes (Revision 5)

| Finding | Action taken in this document |
|---|---|
| **F-01** — SDK interface | AC-19 added: verifies `response_format` (Interactions API path) is used, not `response_modalities` (legacy path). The finding's recommendation is clarified by official docs. |
| **F-06** — Integration testing plan | AC-26 added: requires live builder, zero skips, zero failures before PR. |
| **F-07** — Image validation (corrupt images) | AC-21 and AC-22 added: corrupt PNG (no IEND) and corrupt JPEG (no EOI) must be rejected. |
| **F-08** — Environment safety | AC-20 added: API key must not appear in exceptions, logs, or manifest after a failed generation. |
| **F-09** — Timeout architecture | AC-23, AC-24, AC-25 added: budget-exceeded-before-first, budget-exceeded-mid, per-image timeout formula. |

## Review Response Notes (Revision 3)

| Finding | Action taken in this document |
|---|---|
| **N-01 (HIGH)** — Operator-precedence bug in billing-error guard | AC-18 added: explicitly tests that billing classification requires both keyword AND status code, not keyword alone. |
| **N-02 (HIGH)** — Off-by-one index in budget-guard pseudocode | AC-9 and AC-11 (via test_service.py Step 21) cover budget-exceeded behaviour. The service tests include a case for budget exceeded on the first iteration to verify no prompts are silently dropped. |
| **N-03 (MEDIUM)** — `manifest["image_generation"]` assigned before `manifest` exists | AC-5 item 6, AC-1 item 6, and AC-17 item 4 all verify `build_manifest.json` contains the `image_generation` key, which implicitly tests that Edit B in Step 13 is correctly placed. |
| **N-04 (MEDIUM)** — `"skipped"` mode overloaded | AC-17 added: explicitly tests the `"failed"` mode (all images fail generically, loop ran) and verifies it is distinct from `"skipped"` and that no `image_generation_reason` key is present. |
| **N-05 (NIT)** — `MSG_DEPENDENCY_MISSING` untested with no documented rationale | No AC change — this is documented in REQ-19. AC-16 tests that the dependency-missing path does not cause import failures, but the exact log string from `MSG_DEPENDENCY_MISSING` is not acceptance-tested. |
