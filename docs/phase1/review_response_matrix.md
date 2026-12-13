# Phase 1 — Review Response Matrix

**Review:** ChatGPT Revision 4 → Revision 5  
**Date:** 2025-07-15  

---

| Finding | Description | Files changed | Resolution summary | Status |
|---|---|---|---|---|
| F-01 | SDK request interface: reviewer recommended `response_modalities` over `response_format` | `design.md`, `acceptance_criteria.md` | Official docs (verified 2025-07-15) confirm `response_format={"type":"image",...}` is the correct parameter for `client.interactions.create()`. `response_modalities=["IMAGE"]` applies only to the legacy `generate_content` path. VLAS uses the Interactions API. F-01 clarification note added to `design.md`. AC-19 updated to verify `response_format` is used (not `response_modalities`). | RESOLVED |
| F-02 | API authentication ambiguity: unclear whether Gemini Developer API or Vertex AI, auth method unconfirmed | `gemini_api_feasibility.md` | Explicitly selected Gemini Developer API. Auth confirmed: `x-goog-api-key` header (REST) and `genai.Client(api_key=...)` (SDK). `api_key` kwarg confirmed from SDK README (version 3.9.0). `GEMINI_API_KEY` or `GOOGLE_API_KEY` env var also read automatically. | RESOLVED |
| F-03 | Feasibility research stale/unverified: model IDs, pricing, rate limits not from official sources with verification dates | `gemini_api_feasibility.md`, `model_comparison.md`, `cost_and_limitations.md` | All three documents completely rewritten. Source URLs and verification date (2025-07-15) added to every claim. UNVERIFIED markers added to 6 specific claim categories where the data was not in the fetched page sections (primarily NB3 per-token pricing and rate limits for non-NB3 Nano Banana models). Model IDs, lifecycle status, Interactions API endpoint, NB3 rate limits (Tier 1–3), spend-based limits, tier qualification, and Nano Banana Pro pricing confirmed. | RESOLVED |
| F-04 | SDK dependency management: no pinned version, unnecessary `TypeError`/`os.environ` fallback | `design.md`, `requirements.md`, `tasks.md` | SDK pinned to `google-genai>=3.9,<4` (3.9.0 is current stable as of 2025-07-15, source: pypi.org). `TypeError` fallback and `os.environ["GEMINI_API_KEY"]` mutation removed — `api_key` kwarg confirmed to work. REQ-NF-6 added to `requirements.md`. Dependency section in `tasks.md` updated with pinned version and install command. Step 7 updated to remove fallback. | RESOLVED |
| F-05 | Implementation evidence: review package contained only docs, not actual source/test files | `docs/phase1/CHATGPT_REVIEW_PACKAGE.md` | Added "Implementation Source Files" section listing all 12 `.py` files under `image_generation/` with sizes. Added "Test Files" section listing all test files with test counts and skip reasons. Added note that Revision 5 zip includes actual source and test files. | RESOLVED |
| F-06 | Integration testing: 22 skipped tests require live builder; builder not run before submission | `docs/phase1/CHATGPT_REVIEW_PACKAGE.md`, `acceptance_criteria.md`, `tasks.md` | AC-26 added: requires live builder on port 8765, zero skips, zero failures before PR merge. Step 25 added to `tasks.md` with explicit builder start and verification commands. CHATGPT_REVIEW_PACKAGE.md updated with skip-reason note and integration-test requirement. | RESOLVED |
| F-07 | Image validation: only magic bytes checked; corrupt-but-valid-header images not rejected | `design.md`, `acceptance_criteria.md` | `ImageValidationService` section in `design.md` rewritten: (1) Pillow-based full decode (`Image.open().verify()` + re-open) when available; (2) pure-Python IEND/EOI truncation detection when Pillow absent; (3) explicit accepted/rejected cases including corrupt-body images. AC-21 (corrupt PNG, no IEND) and AC-22 (corrupt JPEG, no EOI) added. Minimum size checks clarified (1024 bytes pre-filter, 4096 final). | RESOLVED |
| F-08 | Environment safety: API key could appear in SDK exception messages, logs, or manifest entries | `design.md`, `acceptance_criteria.md` | "Environment safety (finding F-08)" subsection added to `GeminiImageProvider` section in `design.md`. Specifies: (1) key must never appear in logs/exceptions/reports; (2) `_redact_key(text, api_key)` helper for sanitising SDK exception messages; (3) construction error redaction pattern. REQ-NF-7 added to `requirements.md`. AC-20 added: test verifies key string absent from all exceptions, logs, and manifest after a failed generation. | RESOLVED |
| F-09 | Timeout architecture: no per-request remaining-budget formula; total budget interaction unclear | `design.md`, `acceptance_criteria.md` | "Total budget guard (finding F-09)" subsection replaces the old budget guard section in `design.md`. Documents: (1) `VLAS_BUILD_TIMEOUT_SECONDS` = `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS`; (2) `remaining_budget_seconds` = `total_timeout_secs - elapsed`; (3) per-request timeout formula `min(request_timeout_secs, remaining_budget / max(1, remaining_prompts))`; (4) budget ≤ 0 → immediate mark-remaining-as-failed; (5) two worked examples (normal case and budget-constraint case). AC-23 (budget before first image), AC-24 (budget mid-sequence), AC-25 (per-image timeout formula) added. | RESOLVED |

---

## UNVERIFIED Claims Summary

The following claims from the feasibility research could not be directly confirmed from official documentation fetched during the 2025-07-15 session. They should be re-verified before production deployment:

| Claim | Research file | Where to verify |
|---|---|---|
| Nano Banana 3 output image token rate (~$30/1M) | `gemini_api_feasibility.md` §11, `cost_and_limitations.md` | `https://aistudio.google.com/docs/pricing` — Nano Banana 3 section |
| Nano Banana 3 input token rate (~$1.50/1M) | `gemini_api_feasibility.md` §11 | `https://aistudio.google.com/docs/pricing` |
| Nano Banana 3 per-image costs (1K ~$0.034, 2K ~$0.050, 4K ~$0.113, 8K ~$0.340) | `cost_and_limitations.md` | `https://aistudio.google.com/docs/pricing` |
| Rate limits for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, `gemini-3-pro-image` | `model_comparison.md`, `cost_and_limitations.md` | `https://aistudio.google.com/docs/rate-limits` |
| Per-image pricing for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image` | `model_comparison.md`, `cost_and_limitations.md` | `https://aistudio.google.com/docs/pricing` |
| `gemini-2.5-flash-image` current pricing (~$0.039/image) | `model_comparison.md`, `cost_and_limitations.md` | `https://aistudio.google.com/docs/pricing` |
| Exact pixel dimensions for non-square aspect ratios at each `image_size` tier | `gemini_api_feasibility.md` §9 | `https://aistudio.google.com/docs/image-generation` |
| Complete list of 180+ supported countries | `cost_and_limitations.md` | `https://aistudio.google.com/docs/available-regions` |
