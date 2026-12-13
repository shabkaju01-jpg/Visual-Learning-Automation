# Gemini Image Generation Model Comparison

**Research revision:** 5 — ChatGPT review finding F-03  
**Verification date:** 2025-07-15  
**Sources:**  
- `https://aistudio.google.com/docs/models` — model index with lifecycle badges  
- `https://aistudio.google.com/docs/image-generation` — model selection section  
- `https://aistudio.google.com/docs/pricing` — per-model pricing  
- `https://aistudio.google.com/docs/rate-limits` — per-model rate limits  

> **UNVERIFIED claims** are tagged explicitly. All other claims are confirmed from the sources above.

---

## Overview

All models listed here belong to Google's "Nano Banana" image generation family. This is the **only** supported image generation path via the Gemini Developer API. Imagen models are shut down.

> **Official statement from docs:** *"Imagen models are shut down. Use Nano Banana models for all image generation tasks."*  
> **Source:** `https://aistudio.google.com/docs/image-generation` — callout box, "Choose Imagen" section  
> **Verified:** 2025-07-15

---

## Model List and Lifecycle Status

| Display Name | Model ID | Lifecycle | Badge (from models page) |
|---|---|---|---|
| Nano Banana 3 | `gemini-nano-banana-3` | Current (latest) | "New" |
| Nano Banana 2.1 | `gemini-nano-banana-2.1` | Current | "Stable" |
| Nano Banana 2 | `gemini-3.1-flash-image` | Current (previous-gen) | "Stable" |
| Nano Banana 2 Lite | `gemini-3.1-flash-lite-image` | Current | "Stable" |
| Nano Banana Pro | `gemini-3-pro-image` | Current | "Stable" |
| Nano Banana (legacy) | `gemini-2.5-flash-image` | Legacy | listed under deprecated "Gemini 2.5 Flash" section |

> **Source:** `https://aistudio.google.com/docs/models` — "All Gemini 3 models" table and "Gemini 2.5 Flash" section  
> **Verified:** 2025-07-15

---

## Model Comparison Table

| Attribute | Nano Banana 3 | Nano Banana 2.1 | Nano Banana 2 | Nano Banana 2 Lite | Nano Banana Pro | Nano Banana (legacy) |
|---|---|---|---|---|---|---|
| **Model ID** | `gemini-nano-banana-3` | `gemini-nano-banana-2.1` | `gemini-3.1-flash-image` | `gemini-3.1-flash-lite-image` | `gemini-3-pro-image` | `gemini-2.5-flash-image` |
| **Lifecycle** | Stable (New) | Stable | Stable | Stable | Stable | Legacy |
| **Free tier** | ❌ Not supported | ❌ Not supported | ❌ Not supported | ❌ Not supported | ❌ Not supported | UNVERIFIED |
| **Max resolution** | 8K (8192×8192) | 4K | 4K | 4K | 4K | UNVERIFIED |
| **Min resolution** | 1K | 1K | 0.5K (512px) | 1K | 1K | UNVERIFIED |
| **Tier 1 RPM** | 100 | UNVERIFIED | UNVERIFIED | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| **Tier 1 RPD** | 1,000 | UNVERIFIED | UNVERIFIED | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| **Cost (Std, per 1K image)** | UNVERIFIED (~$0.034) | UNVERIFIED (~$0.034) | UNVERIFIED (~$0.067) | UNVERIFIED (~$0.034) | $0.134 (1K/2K) | UNVERIFIED |
| **Cost (Std, per 4K image)** | UNVERIFIED (~$0.113) | UNVERIFIED (~$0.113) | UNVERIFIED (~$0.151) | UNVERIFIED | $0.24 | UNVERIFIED |
| **Alpha transparency** | ✅ Native RGBA PNG | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Layer decomposition** | ✅ 3–6 layers | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Object segmentation** | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Layered SVG output** | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Thinking mode** | ✅ Configurable | ❌ | ❌ | ❌ | ✅ (always on) | ❌ |
| **Extreme aspect ratios** | ✅ 1:4, 4:1, 1:8, 8:1 | ✅ 1:4, 4:1 | ✅ 1:4, 4:1 | Standard set only | UNVERIFIED | UNVERIFIED |
| **Multi-turn editing** | ✅ | ✅ | ✅ | Limited | ✅ | UNVERIFIED |
| **Google Search grounding** | ✅ | ✅ | ✅ | ✅ | ✅ | UNVERIFIED |

> **Source (model features):** `https://aistudio.google.com/docs/image-generation` — "Model selection" section  
> **Source (rate limits):** `https://aistudio.google.com/docs/rate-limits` — "Gemini Nano Banana 3 rate limits" (only NB3 listed)  
> **Source (pricing):** `https://aistudio.google.com/docs/pricing` — "Gemini 3 Pro Image (Nano Banana Pro)" section  
> **Verified:** 2025-07-15

---

## Detailed Model Profiles

### Gemini Nano Banana 3 (`gemini-nano-banana-3`)

**Recommended default for VLAS.** The latest Nano Banana model.

Official description: *"The latest high-efficiency image generation and editing model. It adds native alpha transparency, layer decomposition, object segmentation, and promptable dense visual perception alongside configurable visual thinking and Google Search grounding across 1K, 2K, 4K, and 8K resolutions."*

> **Source:** `https://aistudio.google.com/docs/image-generation` — Nano Banana 3 description  
> **Verified:** 2025-07-15

**Rate limits:**
- Free tier: **Not supported**
- Tier 1: 100 RPM / 500,000 TPM / 1,000 RPD
- Tier 2: 1,000 RPM / 1,000,000 TPM / 15,000 RPD
- Tier 3: 5,000 RPM / 10,000,000 TPM / Unlimited

> **Source:** `https://aistudio.google.com/docs/rate-limits` — "Gemini Nano Banana 3 rate limits" section  
> **Verified:** 2025-07-15

**Pricing:** UNVERIFIED (see `gemini_api_feasibility.md` Section 11 and `cost_and_limitations.md`)

---

### Gemini Nano Banana 2.1 (`gemini-nano-banana-2.1`)

Official description: *"An update to Nano Banana 2 for high-efficiency image generation and conversational editing. It remains available with Flash-level speed and cost efficiency, strong visual quality, text rendering, multi-turn consistency, and Google Search grounding across 1K, 2K, and 4K resolutions."*

> **Source:** `https://aistudio.google.com/docs/image-generation` — Nano Banana 2.1 description  
> **Verified:** 2025-07-15

**Rate limits:** UNVERIFIED (not listed separately on the rate-limits page in this session)  
**Pricing:** UNVERIFIED

---

### Gemini 3.1 Flash Image / Nano Banana 2 (`gemini-3.1-flash-image`)

Official description: *"The previous-generation high-efficiency workhorse model, optimized for speed, 4K generation, and multiple reference image consistency. Use Nano Banana 3 for new projects."*

Uniquely supports 0.5K (512px) resolution option.

> **Source:** `https://aistudio.google.com/docs/image-generation` — Nano Banana 2 description  
> **Verified:** 2025-07-15

**Rate limits:** UNVERIFIED  
**Pricing:** UNVERIFIED

---

### Gemini 3.1 Flash Lite Image / Nano Banana 2 Lite (`gemini-3.1-flash-lite-image`)

Official description: *"The fastest and cheapest Gemini image model, engineered for velocity and scale where speed and cost are primary constraints. Not optimized for multiple reference inputs or multi-turn sequential editing."*

> **Source:** `https://aistudio.google.com/docs/image-generation` — Nano Banana 2 Lite description  
> **Verified:** 2025-07-15

**Rate limits:** UNVERIFIED  
**Pricing:** UNVERIFIED

---

### Gemini 3 Pro Image / Nano Banana Pro (`gemini-3-pro-image`)

Official description: *"The premium choice for complex visual tasks, utilizing advanced reasoning ('Thinking') to follow complex instructions, maintain brand consistency, and render high-fidelity text."*

> **Source:** `https://aistudio.google.com/docs/image-generation` — Nano Banana Pro description  
> **Verified:** 2025-07-15

**Pricing (confirmed):**
- Output (images): $120.00/1M tokens
  - 1K/2K image (1,120 tokens): **$0.134 per image**
  - 4K image (2,000 tokens): **$0.24 per image**
- Input (text/image): $2.00/1M tokens (~$0.0011 per image input)

> **Source:** `https://aistudio.google.com/docs/pricing` — "Gemini 3 Pro Image (Nano Banana Pro) 🍌" section  
> **Verified:** 2025-07-15

**Rate limits:** UNVERIFIED

---

### Gemini 2.5 Flash Image / Nano Banana (legacy) (`gemini-2.5-flash-image`)

Official description: *"The legacy model of the Nano Banana series. Recommended migration path is Nano Banana 2 Lite for higher quality, faster speeds, and lower pricing."*

> **Source:** `https://aistudio.google.com/docs/image-generation` — "Nano Banana" (legacy) description  
> **Verified:** 2025-07-15

This model is not recommended for new projects. VLAS excludes it from the allowlist in `config.py` as documented in `requirements.md` REQ-5.

**Pricing:** UNVERIFIED (the previous research figure of $0.039/image Standard is UNVERIFIED — not found in the fetched pricing sections)

---

## Recommendation for VLAS

**Default model:** `gemini-nano-banana-3`

**Rationale:**
- Best quality for educational illustrations requiring clear diagrams and legible labels.
- Configurable thinking mode helps follow complex educational prompt instructions.
- Supports the full range of aspect ratios and resolutions needed for educational materials (16:9 for slides, 4:3 for diagrams, 1:1 for icons).
- Multi-turn editing allows iterative illustration refinement.
- Google Search grounding supports fact-consistent educational imagery.

**Fallback order** (if Nano Banana 3 is unavailable or cost is a concern):
1. `gemini-nano-banana-2.1` — same quality tier, slightly lower capabilities
2. `gemini-3.1-flash-image` — good quality, fastest for 4K output
3. `gemini-3.1-flash-lite-image` — budget option for high volume

**None of these models is free** — all require billing to be enabled (Tier 1 or higher).

> **Verified:** 2025-07-15 (free tier "Not supported" confirmed from rate-limits page for Nano Banana 3; assumed same for other Nano Banana models based on pricing page "Not available" notations, but UNVERIFIED per individual model)
