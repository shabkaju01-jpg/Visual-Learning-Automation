# Gemini Image Generation Model Comparison

**Researched:** 2025-07  
**Sources:** https://aistudio.google.com/docs/models, https://aistudio.google.com/docs/image-generation, https://aistudio.google.com/docs/pricing

---

## Overview

All models listed here belong to Google's "Nano Banana" image generation family, which is the **only** supported image generation path via the Gemini Developer API as of this research date.

> **Imagen 3 is shut down.** The official documentation states: *"Imagen models are shut down. Use Nano Banana models for all image generation tasks."*  
> Source: https://aistudio.google.com/docs/image-generation

> **Gemini 2.0 Flash experimental image gen (`gemini-2.0-flash-exp`):** This model's earlier `responseModalities: ["IMAGE"]` experimental path is superseded by the dedicated Interactions API and Nano Banana model series. It is not in the current stable model list for image generation.

---

## Model Comparison Table

| Attribute | Nano Banana 3 | Nano Banana 2.1 | Nano Banana 2 | Nano Banana 2 Lite | Nano Banana Pro |
|---|---|---|---|---|---|
| **Model ID** | `gemini-nano-banana-3` | `gemini-nano-banana-2.1` | `gemini-3.1-flash-image` | `gemini-3.1-flash-lite-image` | `gemini-3-pro-image` |
| **Status** | Stable — latest | Stable | Stable | Stable | Stable |
| **Quality tier** | Highest | High | Medium-High | Medium | Highest (Thinking) |
| **Speed** | Fast | Fast | Fast | Fastest | Slower (uses Thinking) |
| **Free tier** | ❌ No | ❌ No | ❌ No | ❌ No | ❌ No |
| **Cost (Standard, 1K output)** | $0.0336/image | $0.0336/image | $0.067/image | $0.0336/image | see below |
| **Max resolution** | 8K (8192×8192) | 4K (4096×4096) | 4K (4096×4096) | 4K (4096×4096) | 4K (4096×4096) |
| **Min resolution** | 1K | 1K | 0.5K (512px) | 1K | 1K |
| **Aspect ratios** | All incl. 1:4, 4:1, 1:8, 8:1 | All incl. 1:4, 4:1 | All incl. 1:4, 4:1 | Standard set | Standard set |
| **Google Search grounding** | ✅ Web + Image | ✅ Web + Image | ✅ Web + Image | ✅ | ✅ |
| **Alpha transparency** | ✅ Native RGBA PNG | ❌ | ❌ | ❌ | ❌ |
| **Layer decomposition** | ✅ 3–6 layers | ❌ | ❌ | ❌ | ❌ |
| **Object segmentation** | ✅ | ❌ | ❌ | ❌ | ❌ |
| **Layered SVG output** | ✅ | ❌ | ❌ | ❌ | ❌ |
| **Direct upsampling** | ✅ 1–14 images to 8K | ❌ | ❌ | ❌ | ❌ |
| **Thinking mode** | ✅ Configurable | ❌ | ❌ | ❌ | ✅ (always on) |
| **Multi-turn editing** | ✅ | ✅ | ✅ | Limited | ✅ |
| **Up to 14 reference images** | ✅ | ✅ | ✅ | ❌ | ✅ |
| **Recommended for** | New projects, complex compositions, transparency needs | Quality + speed balance, production | Speed + 4K, high throughput | Highest volume, budget-constrained | Brand consistency, complex instructions |

---

## Detailed Model Profiles

### Gemini Nano Banana 3 (`gemini-nano-banana-3`)

**Recommended default for VLAS.**

The latest and most capable image generation model. Features configurable visual thinking, native alpha transparency, layer decomposition, object segmentation, and direct upsampling. Supports all aspect ratios including extreme ratios (1:4, 4:1, 1:8, 8:1). Supports 1K through 8K resolution output.

**Pricing (Standard tier):**
- Input: $1.50 / 1M tokens (text/image/video)
- Output (text + thinking): $7.50 / 1M tokens
- Output (images): $30.00 / 1M tokens
  - 1K image (1024×1024): ~$0.0336 per image (1,120 output tokens)
  - 2K image (2048×2048): ~$0.0504 per image (1,680 output tokens)
  - 4K image (4096×4096): ~$0.113 per image (3,780 output tokens)
  - 8K image (8192×8192): ~$0.3402 per image (11,340 output tokens)

**Rate limits:**
- Free tier: **Not supported**
- Tier 1 (paid): 100 RPM / 500,000 TPM / 1,000 RPD
- Tier 2: 1,000 RPM / 1,000,000 TPM / 15,000 RPD
- Tier 3: 5,000 RPM / 10,000,000 TPM / Unlimited RPD

> Source: https://aistudio.google.com/docs/pricing and https://aistudio.google.com/docs/rate-limits

---

### Gemini Nano Banana 2.1 (`gemini-nano-banana-2.1`)

An update to Nano Banana 2 with improved visual quality, text rendering, and multi-turn consistency. Flash-level speed and cost efficiency. Supports 1K, 2K, and 4K resolution.

**Pricing (Standard tier):**
- Input: $1.50 / 1M tokens
- Output (images): $30.00 / 1M tokens
  - 1K image: ~$0.0336 per image
  - 2K image: ~$0.0504 per image
  - 4K image: ~$0.113 per image

**Rate limits:** Same structure as Nano Banana 3; Free tier not available.

> Source: https://aistudio.google.com/docs/pricing

---

### Gemini 3.1 Flash Image / Nano Banana 2 (`gemini-3.1-flash-image`)

Previous-generation high-efficiency model, optimized for speed and 4K generation. Still a strong choice for high-throughput production use. Uniquely supports the smaller 0.5K (512px) resolution option.

**Pricing (Standard tier):**
- Input: $0.50 / 1M tokens (text/image)
- Output (images): $60.00 / 1M tokens
  - 0.5K image (512px): ~$0.045 per image (747 output tokens)
  - 1K image: ~$0.067 per image (1,120 output tokens)
  - 2K image: ~$0.101 per image (1,680 output tokens)
  - 4K image: ~$0.151 per image (2,520 output tokens)

> Note: The per-image output price for this model is higher per token ($60/M vs $30/M for Nano Banana 3) but lower total tokens per image, making it comparable or slightly cheaper per image at 1K.

**Rate limits:** Free tier not available.

> Source: https://aistudio.google.com/docs/pricing

---

### Gemini 3.1 Flash Lite Image / Nano Banana 2 Lite (`gemini-3.1-flash-lite-image`)

Ultra-low latency and cost-effective. Best suited for high-volume interactive use. Not optimized for multiple reference image inputs or multi-turn sequential editing.

**Pricing (Standard tier):**
- Input: $0.25 / 1M tokens (text/image/video)
- Output (images): $30.00 / 1M tokens
  - 1K image: ~$0.0336 per image

**Rate limits:** Free tier not available.

> Source: https://aistudio.google.com/docs/pricing

---

### Gemini 3 Pro Image / Nano Banana Pro (`gemini-3-pro-image`)

Premium model that uses advanced "Thinking" reasoning for complex visual instructions, brand consistency, and high-fidelity text rendering in images. Slower due to reasoning overhead.

**Pricing (Standard tier):**
- Output images up to 2048×2048px (2K): ~$0.134 per image
- Output images up to 4096×4096px (4K): ~$0.24 per image

> Source: https://aistudio.google.com/docs/pricing (lines around 3894–3895)

---

### Gemini 2.5 Flash Image / Legacy Nano Banana (`gemini-2.5-flash-image`)

Legacy model. Google's recommended migration path is to Nano Banana 2 Lite for higher quality, faster speeds, and lower pricing. Not recommended for new projects.

**Pricing (Standard tier):** $0.039 per image (Standard), $0.0195 (Batch)

> Source: https://aistudio.google.com/docs/pricing

---

## Recommendation for VLAS

**Default model:** `gemini-nano-banana-3`

**Rationale:**
- Best quality for educational illustrations, which require clear diagrams, legible labels, and accurate visual concepts.
- Configurable thinking mode helps follow complex educational prompt instructions.
- Same per-image cost as Nano Banana 2.1 and 2 Lite at 1K resolution.
- Supports the full range of aspect ratios and resolutions relevant for educational materials (16:9 for slides, 4:3 for diagrams, 1:1 for icons).
- Multi-turn editing allows iterative refinement of illustrations.

**Fallback order** (if Nano Banana 3 is unavailable):
1. `gemini-nano-banana-2.1` — same quality tier, slightly lower capabilities
2. `gemini-3.1-flash-image` — good quality, fastest for 4K output
3. `gemini-3.1-flash-lite-image` — budget option for high volume

**Note:** None of these models is free — all require billing to be enabled. See `cost_and_limitations.md` for the full implications.
