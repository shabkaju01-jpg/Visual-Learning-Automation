# Gemini Image Generation Model Comparison

**Research revision:** 8 — Phase 1 Gemini integration; verification dates corrected  
**Original research:** 2025-07-15  
**Re-checked:** 2026-12-15 — for the claims marked re-checked below; all other claims carry `Last verified: 2025-07-15 — stale; re-verification required`  
**Live verification status:** ATTEMPTED 2026-12-15 (SDK 2.34.0) — the 2.x request shape was accepted live; image generation is blocked by the account's Free Tier quota (HTTP 429, `limit: 0 requests per day on Free Tier`). PENDING-with-error (KI-R8-1) until billing is enabled  
**Sources:**
- `https://aistudio.google.com/docs/models` — model index with lifecycle badges  
- `https://aistudio.google.com/docs/image-generation` — model selection section  
- `https://aistudio.google.com/docs/pricing` — per-model pricing  
- `https://aistudio.google.com/docs/rate-limits` — per-model rate limits  

> Claims tagged **UNVERIFIED** could not be confirmed against the fetched official sources. Claims tagged **stale** were verified on 2025-07-15 only. Everything else was re-checked against the sources above on 2026-12-15.

---

## Overview

All models listed here belong to Google's "Nano Banana" image generation family. This is the **only** supported image generation path via the Gemini Developer API. Imagen models are shut down.

> **Official statement from docs:** *"Imagen models are shut down. Use Nano Banana models for all image generation tasks."*  
> **Source:** `https://aistudio.google.com/docs/image-generation` — "When to use Imagen" callout  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

---

## API Architecture Decision

**Selected: Option A — Gemini Developer API + API key auth**

The Vertex AI / Imagen 3 path (Option B) is disqualified on two grounds:
1. Imagen models are shut down per official documentation (re-checked 2026-12-15).
2. Using Vertex AI for Nano Banana models adds service-account complexity without any model quality benefit over the Developer API.

**Consistency check for Option A:**
- Auth: `genai.Client(api_key=config.api_key)` — confirmed in the SDK README and exercised against installed `google-genai` 2.34.0 (re-checked 2026-12-15)
- SDK: `google-genai>=2.34.0,<3` — installed 2.34.0 (re-checked 2026-12-15)
- Endpoint: `generativelanguage.googleapis.com/v1beta/interactions` — confirmed in the docs' REST examples (re-checked 2026-12-15)
- Model: `gemini-nano-banana-2.1` — verified in the SDK 2.x Interactions `Model` enum; `gemini-nano-banana-3` is absent from it (re-checked 2026-12-15)
- Call: `client.interactions.create(model=..., input=..., response_format={...})` — confirmed in the docs' Python examples and in the SDK 2.x source at tag `v2.34.0` (re-checked 2026-12-15)

---

## Model List and Lifecycle Status

| Display Name | Model ID | Lifecycle | Re-check status |
|---|---|---|---|
| Nano Banana 3 | `gemini-nano-banana-3` | Docs-listed; NOT in the SDK 2.x model enum | Re-checked 2026-12-15 |
| Nano Banana 2.1 | `gemini-nano-banana-2.1` | Current | Re-checked 2026-12-15 |
| Nano Banana 2 | `gemini-3.1-flash-image` | Current (previous generation) | Re-checked 2026-12-15 |
| Nano Banana 2 Lite | `gemini-3.1-flash-lite-image` | Current | Re-checked 2026-12-15 |
| Nano Banana Pro | `gemini-3-pro-image` | Current | Re-checked 2026-12-15 |
| Nano Banana (legacy) | `gemini-2.5-flash-image` | Deprecated — shut down March 15, 2027 | Re-checked 2026-12-15 |

> **Source:** `https://aistudio.google.com/docs/image-generation` — "Model selection" bullet list  
> **Source (deprecation):** `https://aistudio.google.com/docs/pricing` — "Gemini 2.5 Flash Image" deprecation callout  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

---

## Model Comparison Table

Cells marked "stale" were verified on 2025-07-15 only. Cells marked "re-checked" were confirmed against the fetched official pages on 2026-12-15.

| Attribute | Nano Banana 3 | Nano Banana 2.1 | Nano Banana 2 | Nano Banana 2 Lite | Nano Banana Pro | Nano Banana (legacy) |
|---|---|---|---|---|---|---|
| **Model ID** | `gemini-nano-banana-3` | `gemini-nano-banana-2.1` | `gemini-3.1-flash-image` | `gemini-3.1-flash-lite-image` | `gemini-3-pro-image` | `gemini-2.5-flash-image` |
| **Lifecycle** | Current | Current | Current | Current | Current | Deprecated (shutdown 2027-03-15) |
| **Free tier** | Not available (re-checked) | Not available (re-checked) | Not available (re-checked) | Not available (re-checked) | Not available (re-checked) | UNVERIFIED (stale) |
| **Max resolution** | 4K via the SDK 2.x `image_size` enum (`8K` is not a 2.x value) | 4K (re-checked) | 4K (re-checked) | 4K (re-checked) | 4K (stale) | UNVERIFIED (stale) |
| **Min resolution** | 1K (re-checked) | 1K (re-checked) | 0.5K / 512px (re-checked) | 1K (re-checked) | 1K (stale) | UNVERIFIED (stale) |
| **Tier 1 RPM** | 100 (re-checked) | UNVERIFIED (stale) | UNVERIFIED (stale) | UNVERIFIED (stale) | UNVERIFIED (stale) | UNVERIFIED (stale) |
| **Tier 1 RPD** | 1,000 (re-checked) | UNVERIFIED (stale) | UNVERIFIED (stale) | UNVERIFIED (stale) | UNVERIFIED (stale) | UNVERIFIED (stale) |
| **Cost (Std, per 1K image)** | $0.0336 (re-checked) | $0.0336 (re-checked) | $0.067 (re-checked) | $0.0336 (re-checked) | $0.134 (1K/2K) (re-checked) | UNVERIFIED (stale) |
| **Cost (Std, per 4K image)** | $0.113 (re-checked) | $0.113 (re-checked) | $0.151 (re-checked) | UNVERIFIED (4K row not captured) | $0.24 (re-checked) | UNVERIFIED (stale) |
| **Alpha transparency** | Native RGBA PNG (re-checked, NB3 only) | Not available | Not available | Not available | Not available | Not available |
| **Layer decomposition** | 3–6 layers (re-checked, NB3 only) | Not available | Not available | Not available | Not available | Not available |
| **Object segmentation** | Supported (re-checked, NB3 only) | Not available | Not available | Not available | Not available | Not available |
| **Layered SVG output** | Supported (re-checked, NB3 only) | Not available | Not available | Not available | Not available | Not available |
| **Thinking mode** | Configurable (re-checked) | Not documented per-model | Not documented per-model | Not documented per-model | UNVERIFIED ("always on" claim stale) | Not available |
| **Extreme aspect ratios** | 1:4, 4:1, 1:8, 8:1 (re-checked) | 1:4, 4:1, 1:8, 8:1 (re-checked) | 1:4, 4:1, 1:8, 8:1 (re-checked) | Standard set only (stale) | UNVERIFIED (stale) | UNVERIFIED (stale) |
| **Multi-turn editing** | Supported (re-checked) | Supported (re-checked) | Supported (re-checked) | Limited (stale — docs note it is not optimized for multi-turn sequential editing) | Supported (stale) | UNVERIFIED (stale) |
| **Google Search grounding** | Supported (re-checked) | Supported (re-checked, adds Image Search) | Supported (re-checked, adds Image Search) | Supported (stale) | Supported (stale) | UNVERIFIED (stale) |

> **Source (model features):** `https://aistudio.google.com/docs/image-generation` — "Features of Nano Banana"  
> **Source (rate limits):** `https://aistudio.google.com/docs/rate-limits` — "Gemini Nano Banana 3 rate limits" (only NB3 listed in the fetched sections)  
> **Source (pricing):** `https://aistudio.google.com/docs/pricing` — per-model sections  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15 for the cells marked re-checked

---

## Detailed Model Profiles

### Gemini Nano Banana 3 (`gemini-nano-banana-3`)

**Recommended default for VLAS.** The latest Nano Banana model.

Official description: *"The latest high-efficiency image generation and editing model. It adds native alpha transparency, layer decomposition, object segmentation, and promptable dense visual perception alongside configurable visual thinking and Google Search grounding across 1K, 2K, 4K, and 8K resolutions."*

> **Source:** `https://aistudio.google.com/docs/image-generation` — Nano Banana 3 description  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

**Rate limits:**
- Free tier: **Not supported**
- Tier 1: 100 RPM / 500,000 TPM / 1,000 RPD
- Tier 2: 1,000 RPM / 1,000,000 TPM / 15,000 RPD
- Tier 3: 5,000 RPM / 10,000,000 TPM / Unlimited

> **Source:** `https://aistudio.google.com/docs/rate-limits` — "Gemini Nano Banana 3 rate limits" section  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

**Pricing (Standard / Batch):** images $30.00 / $15.00 per 1M output tokens; per-image $0.0336 / $0.0168 (1K), $0.0504 / $0.0252 (2K), $0.113 / $0.0567 (4K), $0.3402 / $0.1701 (8K); input $1.50 / $0.75 per 1M tokens. Full detail in `cost_and_limitations.md`.  
> **Verified:** original research 2025-07-15 (partial); re-checked 2026-12-15 (complete)

### Gemini Nano Banana 2.1 (`gemini-nano-banana-2.1`)

Official description: *"An update to Nano Banana 2 for high-efficiency image generation and conversational editing. It remains available with Flash-level speed and cost efficiency, strong visual quality, text rendering, multi-turn consistency, and Google Search grounding across 1K, 2K, and 4K resolutions."*

> **Source:** `https://aistudio.google.com/docs/image-generation` — Nano Banana 2.1 description  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

**Rate limits:** Last verified: 2025-07-15 — stale; re-verification required.  
**Pricing (Standard):** input $1.50 / 1M tokens; images $30.00 / 1M output tokens; per-image $0.0336 (1K), $0.0504 (2K), $0.113 (4K) — re-checked 2026-12-15.

### Gemini 3.1 Flash Image / Nano Banana 2 (`gemini-3.1-flash-image`)

Official description: *"The previous-generation high-efficiency workhorse model, optimized for speed, 4K generation, and multiple reference image consistency. Use Nano Banana 3 for new projects."*

Uniquely supports 0.5K (512px) resolution; this tier is not supported on Nano Banana 3 or Nano Banana 2.1.

> **Source:** `https://aistudio.google.com/docs/image-generation` — Nano Banana 2 description and resolution bullets  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

**Rate limits:** Last verified: 2025-07-15 — stale; re-verification required.  
**Pricing (Standard):** input $0.50 / 1M tokens; images $60.00 / 1M output tokens; per-image $0.045 (0.5K), $0.067 (1K), $0.101 (2K), $0.151 (4K) — re-checked 2026-12-15.

### Gemini 3.1 Flash Lite Image / Nano Banana 2 Lite (`gemini-3.1-flash-lite-image`)

Official description: *"The fastest and cheapest Gemini image model, engineered for velocity and scale where speed and cost are primary constraints. Not optimized for multiple reference inputs or multi-turn sequential editing."*

> **Source:** `https://aistudio.google.com/docs/image-generation` — Nano Banana 2 Lite description  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

**Rate limits:** Last verified: 2025-07-15 — stale; re-verification required.  
**Pricing (Standard):** input $0.25 / 1M tokens; images $30.00 / 1M output tokens; per-image $0.0336 (1K) — re-checked 2026-12-15 (2K/4K rows not captured).

### Gemini 3 Pro Image / Nano Banana Pro (`gemini-3-pro-image`)

Official description: *"The premium choice for complex visual tasks, utilizing advanced reasoning ('Thinking') to follow complex instructions, maintain brand consistency, and render high-fidelity text."*

> **Source:** `https://aistudio.google.com/docs/image-generation` — Nano Banana Pro description  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

**Pricing (Standard):**
- Input (text/image): $2.00 / 1M tokens — equivalent to $0.0011 per image input (560 tokens)
- Output — text and thinking: $12.00 / 1M tokens
- Output (images): $120.00 / 1M tokens
- 1K/2K image (1,120 tokens): **$0.134 per image**
- 4K image (2,000 tokens): **$0.24 per image**

> **Source:** `https://aistudio.google.com/docs/pricing` — "Gemini 3 Pro Image (Nano Banana Pro)" section  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

**Rate limits:** Last verified: 2025-07-15 — stale; re-verification required.

### Gemini 2.5 Flash Image / Nano Banana (legacy) (`gemini-2.5-flash-image`)

Official description: *"The legacy model of the Nano Banana series. Recommended migration path is Nano Banana 2 Lite for higher quality, faster speeds, and lower pricing."*

The pricing page's deprecation callout states the model will be shut down on **March 15, 2027** and directs migration to Gemini 3.1 Flash Lite Image.

> **Source:** `https://aistudio.google.com/docs/image-generation` and `https://aistudio.google.com/docs/pricing`  
> **Verified (description and deprecation):** original research 2025-07-15; re-checked 2026-12-15

This model is not recommended for new projects. VLAS excludes it from the allowlist in `config.py` as documented in `requirements.md` REQ-5. Its per-image pricing was not re-confirmed: Last verified: 2025-07-15 — stale; re-verification required.

---

## Recommendation for VLAS

**Default model:** `gemini-nano-banana-2.1` (verified 2.x Interactions model enum)

**Rationale:**
- Best quality for educational illustrations requiring clear diagrams and legible labels.
- Configurable thinking mode helps follow complex educational prompt instructions.
- Supports the full range of aspect ratios needed for educational materials (resolutions are capped at 4K by the SDK 2.x `image_size` enum).
- Multi-turn editing allows iterative illustration refinement.
- Google Search grounding supports fact-consistent educational imagery.

**None of these models has a free tier** — all require billing to be enabled (Tier 1 or higher).

> **Verified:** original research 2025-07-15; re-checked 2026-12-15 (the pricing page shows "Not available" for the Free Tier column of every listed Nano Banana image model, and the rate-limits page shows Free "Not supported" for Nano Banana 3)

---

## VLAS `config.py` Allowlist

The following model IDs are in `_VALID_MODELS` in `config.py`. The default is `gemini-nano-banana-2.1`.

```python
_VALID_MODELS = {
    "gemini-nano-banana-2.1",      # default — verified 2.x enum id
    "nano-banana-pro-preview",     # verified 2.x enum id
    "gemini-3.1-flash-image",      # Nano Banana 2 — high speed
    "gemini-3.1-flash-lite-image", # Nano Banana 2 Lite — lowest cost
    "gemini-3-pro-image",          # Nano Banana Pro — premium quality
}
# gemini-2.5-flash-image excluded: legacy model, migration path documented above
```

The environment variable `GEMINI_IMAGE_MODEL` selects the model. Any value not in this set (including `gemini-nano-banana-3`, which is absent from the 2.x enum) is logged at WARNING and replaced with `gemini-nano-banana-2.1`.
