# Phase 1 — Gemini Image Generation Integration: Acceptance Criteria

**Project:** Visual Learning Automation Studio (VLAS)
**Phase:** 1 — Gemini Image Generation
**Date:** 2025-07
**Revision:** 3 — addresses design review findings N-01 through N-05 (Revision 2 review)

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

## AC-15 — 8K / model cross-validation in config

**Test action:** Set `GEMINI_IMAGE_MODEL=gemini-3.1-flash-lite-image` and `GEMINI_IMAGE_SIZE=8K`, then start the service and POST `/build` with `"image_provider": "gemini"` (mock provider).

**Expected results:**
1. Application logs contain a WARNING-level message mentioning `8K` and that `image_size` has been reset to `4K`.
2. The mock provider receives a `response_format` dict with `"image_size": "4K"` (not `"8K"`).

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

## Review Response Notes (Revision 3)

| Finding | Action taken in this document |
|---|---|
| **N-01 (HIGH)** — Operator-precedence bug in billing-error guard | AC-18 added: explicitly tests that billing classification requires both keyword AND status code, not keyword alone. |
| **N-02 (HIGH)** — Off-by-one index in budget-guard pseudocode | AC-9 and AC-11 (via test_service.py Step 21) cover budget-exceeded behaviour. The service tests include a case for budget exceeded on the first iteration to verify no prompts are silently dropped. |
| **N-03 (MEDIUM)** — `manifest["image_generation"]` assigned before `manifest` exists | AC-5 item 6, AC-1 item 6, and AC-17 item 4 all verify `build_manifest.json` contains the `image_generation` key, which implicitly tests that Edit B in Step 13 is correctly placed. |
| **N-04 (MEDIUM)** — `"skipped"` mode overloaded | AC-17 added: explicitly tests the `"failed"` mode (all images fail generically, loop ran) and verifies it is distinct from `"skipped"` and that no `image_generation_reason` key is present. |
| **N-05 (NIT)** — `MSG_DEPENDENCY_MISSING` untested with no documented rationale | No AC change — this is documented in REQ-19. AC-16 tests that the dependency-missing path does not cause import failures, but the exact log string from `MSG_DEPENDENCY_MISSING` is not acceptance-tested. |
