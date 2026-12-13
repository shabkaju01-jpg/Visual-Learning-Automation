# VLAS Phase 1 — ChatGPT Validation Brief

**Project:** Visual Learning Automation Studio (VLAS)
**Review scope:** Phase 1 — Gemini Image Generation Integration
**Reviewer:** External (ChatGPT)
**Date:** 2025-07
**Spec revision:** 4

---

## Context for the Reviewer

You are reviewing a completed implementation of Phase 1 of Visual Learning Automation Studio. VLAS is a local, offline-capable pipeline that converts a plain-text technical topic into an educational learning package (JSON, Markdown, Mermaid diagram, HTML, optionally SVG/PNG/PDF).

Phase 1 adds optional image generation to that pipeline. When a Gemini API key is present and billing is enabled, the pipeline generates educational illustration images from prompts produced by the existing Ollama Qwen3 content generation step. When no key is present, the system behaves exactly as it did before this phase.

---

## Phase 1 Scope

Phase 1 delivers:

1. A self-contained Python package `image_generation/` alongside the main `local_builder.py` server.
2. A provider abstraction (`ImageGenerationProvider` as a `typing.Protocol`) with three implementations: `GeminiImageProvider`, `ManualImageProvider`, and `NullImageProvider`.
3. An orchestrator (`ImageGenerationService`) with per-image retry, exponential backoff, and a total wall-clock budget guard.
4. Image byte validation (`ImageValidationService`) — magic bytes, minimum size, minimum pixel dimensions.
5. Metadata persistence (`ImageMetadataRepository`) — writes `image_generation_metadata.json` atomically.
6. Configuration from environment variables (`ImageGenerationConfig` frozen dataclass) with field allowlists and 8K/model cross-validation.
7. Named constants for acceptance-tested log message strings (`constants.py`).
8. Domain exception hierarchy (`exceptions.py`) rooted at `ImageGenerationError`.
9. Extensions to `local_builder.py`: `validate_request()` gains `image_provider` and `manual_images` validation (including per-item base64 syntax check), `build()` calls `ImageGenerationService.run()` and injects results into the response and manifest, and `make_html()` embeds `<img>` tags or falls back to text-prompt cards.
10. Phase 1 test suite: 67 tests total, 45 passed, 22 skipped (require live builder), 0 failed.

---

## Architecture Decisions

| Decision | Rationale |
|---|---|
| `google-genai` SDK over direct HTTPS | The SDK handles auth, `Api-Revision` header, serialisation, and error mapping automatically. Direct HTTPS provides no benefit for VLAS's use case. |
| `typing.Protocol` over ABC for `ImageGenerationProvider` | Structural subtyping lets providers be tested in isolation without an import chain through the base module. |
| Lazy `google-genai` import in `GeminiImageProvider.__init__` | The package imports cleanly whether or not `google-genai` is installed. The dependency is optional. |
| Frozen dataclass for `ImageGenerationConfig` | Immutable config is passed explicitly to `ImageGenerationService`. Tests inject config instead of patching global env vars. |
| No `google.api_core` or `google-cloud-core` imports | Exception mapping uses `status_code` attributes and message string inspection on the raw exception. `google.api_core` belongs to a separate transitive package not required by `google-genai`. |
| `imghdr` not used in `ImageValidationService` | `imghdr` was removed in Python 3.13. Pure-Python JPEG SOF scanning and PNG IHDR byte parsing are used instead. |

---

## Provider List

| Provider | Class | `provider_name` | Use case |
|---|---|---|---|
| Gemini | `GeminiImageProvider` | `"gemini"` | API-based generation; requires `GEMINI_API_KEY` and paid tier |
| Manual | `ManualImageProvider` | `"manual"` | Caller supplies base64 images in the request body |
| Null | `NullImageProvider` | `"null"` | Test-only; always raises `ImageGenerationError`; not used in production |

---

## Exception Hierarchy

```
ImageGenerationError (base)
├── GeminiDependencyError     # google-genai not installed
├── GeminiAuthError           # 401/403 without billing keywords
├── GeminiBillingError        # billing keyword + 401/403/429
├── GeminiRateLimitError      # 429 without billing keywords (retryable)
├── GeminiTimeoutError        # request timeout (retryable)
├── GeminiAPIError            # any other non-retryable API error
├── GeminiResponseError       # structurally unexpected response (defined, not raised)
├── ImageValidationError      # magic bytes / size / dimension check failed
├── ManualImageError          # malformed base64 or out-of-bounds index
└── ProviderNotAvailableError # provider could not be constructed (defined, not raised)
```

The billing classification rule: `GeminiBillingError` requires BOTH a billing-specific keyword (`"billing"`, `"upgrade"`, `"enable billing"`) in the exception message AND an HTTP status of 401, 403, or 429. The word `"permission"` is intentionally excluded from the billing keyword set — it appears in standard `HTTP 403 Permission denied` auth failures that must raise `GeminiAuthError`.

---

## Test Coverage Summary

| Test file | Tests | Focus |
|---|---|---|
| `tests/phase1/test_gemini_provider.py` | 16 passed | Provider — success, auth/billing/rate-limit/timeout error mapping, env isolation |
| `tests/phase1/test_image_service.py` | 16 passed | Service — all paths, partial failure, budget exceeded, short-circuit |
| `tests/phase1/test_image_validation.py` | 13 passed | Validation — JPEG/PNG pass, too small, wrong magic bytes |
| `tests/phase1/test_pipeline_integration.py` | 10 skipped | HTTP integration (requires live builder) |
| `tests/phase1/test_regression_phase1.py` | 12 skipped | Phase 0 contract regression (requires live builder) |
| `test_outputs.py` (Phase 0) | 22 passed | Output artifact validation |
| `test_regression.py` (Phase 0) | 33 passed | Builder endpoint regression |
| `automation/tests/test_full_cycle.py` | 18 PASS | Review cycle simulation |

No real Gemini API calls are made in any automated test.

---

## Known Issues

| ID | Summary | Severity |
|---|---|---|
| KI-1 | `os.environ` permanently mutated by `TypeError` fallback in `GeminiImageProvider.__init__`. Tests requiring key to be absent must use `patch.dict` isolation or run before any `GeminiImageProvider` construction. | Low (documented, by design) |
| KI-2 | Total generation budget (default 300 s) can be exhausted by a single image that times out every retry (worst case 367 s). Remaining images marked `failed/generation_budget_exceeded`. Operators must set `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS` ≥ 360 s. | Medium (operational concern) |
| KI-3 | `gemini-2.5-flash-image` excluded from allowlist (legacy model). Supplying it via env var falls back to default with a WARNING. | Low (by design) |
| KI-4 | `imghdr` not used — Python 3.13 compatibility. Pure-Python dimension parsing used instead. No runtime defect. | Info (by design) |
| KI-5 | JPEG dimension check passes on malformed headers — dimension extraction failure logs WARNING and skips the check. File may pass validation despite dimensions below 128×128 if the header is corrupted but magic bytes and size are valid. | Low (documented corner case) |
| KI-6 | SynthID watermark in all Gemini-generated images. Cannot be detected or stripped; Google policy. | Info (by design) |
| KI-7 | Single-threaded builder — inherited Phase 0 limitation. Phase 1 image generation adds longer potential queue wait times. | Low (known limitation, out of Phase 1 scope) |
| KI-8 | 22 skipped integration tests require live builder on port 8765. | Info (expected test environment constraint) |

---

## Files to Review

### Specifications

| File | Purpose |
|---|---|
| `.kiro/specs/phase1/requirements.md` | Functional and non-functional requirements (Revision 4) |
| `.kiro/specs/phase1/design.md` | Detailed component design, API choice, error handling, integration points |
| `.kiro/specs/phase1/tasks.md` | Implementation task list (Waves 3–5) |
| `.kiro/specs/phase1/acceptance_criteria.md` | 18 independently verifiable acceptance criteria |

### Implementation

| File | Purpose |
|---|---|
| `image_generation/__init__.py` | Package entry point; re-exports `ImageGenerationService` |
| `image_generation/config.py` | Environment variable reading; `ImageGenerationConfig` dataclass |
| `image_generation/constants.py` | Acceptance-tested log message constants |
| `image_generation/exceptions.py` | Domain exception hierarchy |
| `image_generation/validation.py` | `ImageValidationService` — image byte validation |
| `image_generation/metadata.py` | `ImageMetadataRepository` — atomic metadata write |
| `image_generation/service.py` | `ImageGenerationService` — orchestrator |
| `image_generation/providers/base.py` | `ImageGenerationProvider` Protocol |
| `image_generation/providers/gemini.py` | `GeminiImageProvider` — SDK wrapper |
| `image_generation/providers/manual.py` | `ManualImageProvider` — base64 upload |
| `image_generation/providers/null_provider.py` | `NullImageProvider` — test-only |
| `local_builder.py` | Main server — `validate_request()`, `build()`, `make_html()` Wave 4 edits |

### Tests

| File | Purpose |
|---|---|
| `tests/phase1/test_gemini_provider.py` | Provider unit tests |
| `tests/phase1/test_image_service.py` | Service unit tests |
| `tests/phase1/test_image_validation.py` | Validation unit tests |
| `tests/phase1/test_pipeline_integration.py` | HTTP integration tests (skipped without server) |
| `tests/phase1/test_regression_phase1.py` | Phase 0 contract regression (skipped without server) |

### Documentation

| File | Purpose |
|---|---|
| `docs/phase1/gemini_api_feasibility.md` | Gemini API research — models, endpoints, auth, pricing |
| `docs/phase1/model_comparison.md` | Model capability comparison |
| `docs/phase1/cost_and_limitations.md` | Pricing, rate limits, free tier, known constraints |
| `docs/phase1/phase_summary.md` | This phase's deliverables, architecture decisions, limitations |
| `docs/phase1/requirements_traceability.md` | REQ-N → implementation → test → status matrix |
| `docs/phase1/implementation_review.md` | Component-by-component technical review |
| `docs/phase1/test_execution_report.md` | Verbatim test output and pass/fail counts |
| `docs/phase1/known_issues.md` | KI-1 through KI-8 with resolution paths |

---

## Questions for the Reviewer

1. **Billing error classification (REQ-8, GeminiBillingError):** The billing keyword set is `{"billing", "upgrade", "enable billing"}`. `"permission"` is intentionally excluded. Are there other realistic HTTP 403 messages from the Gemini API that contain billing language but would not be caught by this set? Are there messages containing "upgrade" that are NOT billing-related and would be incorrectly classified?

2. **Total budget interaction (KI-2, REQ-6):** The worst-case wall-clock time for one image that times out every retry is 367 s, exceeding the 300 s default budget. The recommended operator setting is 360 s. Is this documented clearly enough for operators who are not reading the spec? Is there a better default?

3. **`os.environ` mutation (KI-1, `gemini.py` constructor):** The `TypeError` fallback permanently sets `GEMINI_API_KEY` in the process environment. This is intentional (the SDK needs it) but has test isolation implications. Is this the right trade-off, or should the fallback instead raise `GeminiDependencyError` with a message describing the SDK version incompatibility?

4. **Dimension check on malformed headers (KI-5):** The dimension check is skipped when header extraction fails, with a WARNING log. Should this be a hard failure instead (reject the image)? The current approach prioritises leniency (a corrupted header but valid magic bytes and size is accepted), which may allow invalid images through.

5. **22 skipped integration tests:** These tests cover the full HTTP path including Edit B (manifest injection), HTML embedding, and 400 validation responses. They require a live builder process. Is this acceptable for a Phase 1 deliverable, or should there be a CI-compatible in-process integration test approach?

6. **Model allowlist completeness:** The five-model allowlist is based on feasibility research dated 2025-07. If Google has released new models since that date, they will not be accepted by the config validator. Is the allowlist-with-warning approach (fall back to default for unknown models) the right design, or should unknown-but-plausible model IDs be passed through without validation?

7. **`image_generation_reason` absent for `"failed"` mode (REQ-20):** When all images fail generically (not billing, not key-missing), `image_generation_mode` is `"failed"` and `image_generation_reason` is omitted. The per-image `reason` fields in the manifest carry the error details. Is this distinction clear enough to API consumers? Would a top-level `image_generation_reason` on `"failed"` responses add value?
