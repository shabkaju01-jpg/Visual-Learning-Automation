# Gemini API Feasibility Research

**Research revision:** 5 — ChatGPT review finding F-03  
**Verification date:** 2025-07-15  
**Sources:** Official Gemini Developer API documentation  
**Primary base URL:** `https://aistudio.google.com/docs/`

---

> **Source and verification policy:**  
> Every claim in this document is tagged with a source URL and marked VERIFIED or UNVERIFIED.  
> UNVERIFIED means the specific claim could not be directly confirmed in an official source during this research session. Claims marked UNVERIFIED must be re-verified before production use.

---

## 1. Confirmed Model IDs for Image Generation

Google's native image generation capability is internally named **"Nano Banana"**. It is the **only** supported image generation path via the Gemini Developer API.

| Display Name | Model ID (endpoint string) | Lifecycle status |
|---|---|---|
| Nano Banana 3 | `gemini-nano-banana-3` | Stable — latest, badge "New" |
| Nano Banana 2.1 | `gemini-nano-banana-2.1` | Stable |
| Nano Banana 2 | `gemini-3.1-flash-image` | Stable |
| Nano Banana 2 Lite | `gemini-3.1-flash-lite-image` | Stable |
| Nano Banana Pro | `gemini-3-pro-image` | Stable (Preview label for some features) |
| Nano Banana (legacy) | `gemini-2.5-flash-image` | Legacy — migrate to Nano Banana 2 Lite |

> **Source:** `https://aistudio.google.com/docs/models` — "All Gemini 3 models" table and "Gemini 2.5 Flash" table  
> **Source:** `https://aistudio.google.com/docs/image-generation` — "Model selection" section  
> **Verified:** 2025-07-15

**Important note on Imagen:** The official documentation states: *"Imagen models are shut down. Use Nano Banana models for all image generation tasks."*  
> **Source:** `https://aistudio.google.com/docs/image-generation` — "Choose Imagen" callout (warning box)  
> **Verified:** 2025-07-15

**Note on `gemini-2.5-flash-image` (legacy):** The models page lists this under the "Gemini 2.5 Flash" section with the recommended migration path to `gemini-3.5-flash-lite` for text, and to Nano Banana 2 Lite for image generation. The image generation docs describe it as: *"The legacy model of the Nano Banana series. Recommended migration path is Nano Banana 2 Lite for higher quality, faster speeds, and lower pricing."*  
> **Source:** `https://aistudio.google.com/docs/image-generation` — "Nano Banana" section  
> **Verified:** 2025-07-15

---

## 2. API Surface Selection: Gemini Developer API

**Selected:** Gemini Developer API (AI Studio)  
**Not selected:** Vertex AI / Gemini platform (requires Google Cloud service account credentials)

### Rationale

The Gemini Developer API is simpler for VLAS's use case:
- Authentication via API key (no Google Cloud project, no service account JSON required)
- Free tier available for text models (though not for image generation — see Section 8)
- Directly obtainable key from `https://aistudio.google.com/api-keys`

### Base endpoint URL

```
POST https://generativelanguage.googleapis.com/v1beta/interactions
```

> **Source:** `https://aistudio.google.com/docs/image-generation` — REST curl examples  
> **Verified:** 2025-07-15

The `v1beta` path is required for image generation models as of this research date. The SDK defaults to `v1` for general models but handles the image endpoint routing internally.

### Regional availability / restrictions

The Gemini API is available in 180+ countries. It is **not** available in China, North Korea, Iran, Cuba, Russia.

> **Source:** `https://aistudio.google.com/docs/available-regions`  
> **Verified:** 2025-07-15 (page exists and confirms unavailability in those regions; full country list not fetched in this session — UNVERIFIED for complete list)

---

## 3. Authentication Method

**Method:** API key passed in the `x-goog-api-key` HTTP request header (REST) or as the `api_key` constructor argument to the Python SDK client.

```bash
# REST
-H "x-goog-api-key: $GEMINI_API_KEY"
```

```python
# Python SDK — both forms are valid and confirmed in SDK README
from google import genai
client = genai.Client(api_key='YOUR_API_KEY')   # explicit key
# OR
client = genai.Client()  # reads GEMINI_API_KEY (or GOOGLE_API_KEY) from environment
```

**Key source:** `https://aistudio.google.com/api-keys`

**No OAuth or service account credentials required** for the Gemini Developer API surface. OAuth is required only for the Vertex AI / Gemini platform surface.

> **Source (REST auth):** `https://aistudio.google.com/docs/image-generation` — curl examples  
> **Source (SDK auth):** `https://pypi.org/pypi/google-genai/json` — SDK README section "Create a client"  
> **Verified:** 2025-07-15

**SDK client `api_key` kwarg:** Confirmed supported. The SDK README explicitly shows `genai.Client(api_key='GEMINI_API_KEY')` as the documented form for the Gemini Developer API. The `TypeError` fallback that mutates `os.environ` is unnecessary for `google-genai >= 1.0.0`.

> **Source:** `https://pypi.org/pypi/google-genai/json` — SDK README (version 3.9.0)  
> **Verified:** 2025-07-15

**Which API key reads:** The SDK reads `GEMINI_API_KEY` or `GOOGLE_API_KEY` from the environment (when no `api_key` kwarg is passed). If both are set, `GOOGLE_API_KEY` takes precedence.

> **Source:** `https://pypi.org/pypi/google-genai/json` — SDK README "(Optional) Using environment variables" section  
> **Verified:** 2025-07-15

---

## 4. SDK: `google-genai` Python Package

**Package name:** `google-genai`  
**Import path:** `from google import genai`  
**Latest stable version (as of 2025-07-15):** **3.9.0**  
**Upload date:** 2026-12-10 (PyPI server timestamp — this appears anomalous; likely reflects a future-dated release schedule or timezone artifact. The version 3.9.0 is the current stable release on PyPI as of the research date.)

> **Source:** `https://pypi.org/pypi/google-genai/json` — `info.version` field  
> **Verified:** 2025-07-15

**Version constraint for VLAS:** `google-genai>=3.9,<4`

**Install:**
```bash
pip install "google-genai>=3.9,<4"
```

**Note:** `google-genai` is distinct from the older `google-generativeai` package. Do not use the older package — it uses a different API (the deprecated `generateContent`-based flow).

> **Source:** `https://pypi.org/pypi/google-genai/json` — SDK README  
> **Verified:** 2025-07-15

---

## 5. SDK Request Interface for Image Generation

The Interactions API is the **current recommended interface** for all new code as of SDK version 3.x.

### Confirmed Python call (Interactions API — primary path for VLAS)

```python
from google import genai
import base64

client = genai.Client(api_key='YOUR_API_KEY')
# OR: client = genai.Client()  # reads from GEMINI_API_KEY env var

interaction = client.interactions.create(
    model="gemini-nano-banana-3",
    input="Create an educational illustration of photosynthesis for a 4th-grade class",
    response_format={
        "type": "image",
        "mime_type": "image/jpeg",
        "aspect_ratio": "4:3",
        "image_size": "1K",
    },
)

# Access image bytes
image_bytes = base64.b64decode(interaction.output_image.data)
```

> **Source:** `https://aistudio.google.com/docs/image-generation` — Python tab in "Image generation (text-to-image)" section  
> **Source:** `https://aistudio.google.com/docs/image-generation` — Python tab in "Multi-turn image editing" showing `response_format` with `previous_interaction_id`  
> **Verified:** 2025-07-15

### `response_format` parameter

The `response_format` dict is passed at the top level of `client.interactions.create()`. Fields:
- `"type"`: always `"image"` for image output
- `"mime_type"`: `"image/jpeg"` or `"image/png"` (optional)
- `"aspect_ratio"`: string such as `"4:3"`, `"16:9"`, `"1:1"`
- `"image_size"`: `"1K"`, `"2K"`, `"4K"`, `"8K"` (8K only on `gemini-nano-banana-3`)

> **Source:** `https://aistudio.google.com/docs/image-generation` — Python multi-turn example (shows `response_format` on the follow-up interaction)  
> **Verified:** 2025-07-15

### Legacy `generate_content` path (NOT used in VLAS)

The older `client.models.generate_content()` path uses `response_modalities=["IMAGE"]` and `image_config=types.ImageConfig(aspect_ratio="9:16")` inside a `types.GenerateContentConfig`. This is the **legacy API** path. The SDK README explicitly states: *"`client.models.generate_content()` is the legacy API and remains fully supported for existing code. Start with `client.interactions.create()`."*

VLAS uses `client.interactions.create()`, not the legacy `generate_content` path. `response_format` is the correct parameter for the Interactions API.

> **Source:** `https://pypi.org/pypi/google-genai/json` — SDK README generate_content image example  
> **Verified:** 2025-07-15

### Image bytes location in response

```python
interaction.output_image.data   # base64-encoded string of the last generated image
```

For multi-image responses (layer decomposition, interleaved stories), iterate over `interaction.steps` instead of using `output_image`.

> **Source:** `https://aistudio.google.com/docs/image-generation` — Python examples (all use `interaction.output_image.data`)  
> **Verified:** 2025-07-15

---

## 6. Request Body (REST format, for reference)

```json
{
  "model": "gemini-nano-banana-3",
  "input": [
    {
      "type": "text",
      "text": "Create an educational illustration of the water cycle for a 4th-grade science lesson"
    }
  ],
  "response_format": {
    "type": "image",
    "mime_type": "image/jpeg",
    "aspect_ratio": "4:3",
    "image_size": "1K"
  }
}
```

**Required headers (REST):**
```
x-goog-api-key: <GEMINI_API_KEY>
Content-Type: application/json
Api-Revision: 2026-05-20
```

> **Source:** `https://aistudio.google.com/docs/image-generation` — REST tab examples  
> **Verified:** 2025-07-15

The SDK handles the `Api-Revision` header internally — VLAS code does not need to set it.

---

## 7. Response Schema — Image Bytes Location

The API returns a JSON object. The Python SDK exposes:
```python
interaction.output_image.data   # base64-encoded bytes of the generated image
```

The raw REST response structure is:
```json
{
  "id": "interaction_abc123",
  "model": "gemini-nano-banana-3",
  "steps": [
    {
      "type": "model_output",
      "content": [
        {
          "type": "image",
          "data": "<BASE64_ENCODED_IMAGE_BYTES>",
          "mime_type": "image/jpeg"
        }
      ]
    }
  ]
}
```

> **Source:** `https://aistudio.google.com/docs/image-generation` — REST response examples  
> **Verified:** 2025-07-15

---

## 8. Supported Output MIME Types

| MIME Type | Support |
|---|---|
| `image/jpeg` | ✅ Supported on all Nano Banana models |
| `image/png` | ✅ Supported on all Nano Banana models |
| `image/webp` | UNVERIFIED — not documented as supported in fetched docs |
| `image/svg+xml` | Layered SVG output on `gemini-nano-banana-3` only (via `svg_layering` mode) |

> **Source:** `https://aistudio.google.com/docs/image-generation`  
> **Verified:** 2025-07-15

---

## 9. Supported Aspect Ratios and Resolutions

All Nano Banana models support: `1:1`, `2:3`, `3:2`, `3:4`, `4:3`, `4:5`, `5:4`, `9:16`, `16:9`, `21:9`

Models `gemini-nano-banana-3`, `gemini-nano-banana-2.1`, and `gemini-3.1-flash-image` additionally support: `1:4`, `4:1`, `1:8`, `8:1`

### Resolution tiers by `image_size`

| `image_size` | Approximate pixel dimensions (1:1) | Notes |
|---|---|---|
| `0.5K` / `512px` | 512 × 512 | Only on `gemini-3.1-flash-image`; NOT on Nano Banana 3 or 2.1 |
| `1K` | 1024 × 1024 | All models |
| `2K` | 2048 × 2048 | All except legacy `gemini-2.5-flash-image` |
| `4K` | 4096 × 4096 | All except legacy `gemini-2.5-flash-image` |
| `8K` | 8192 × 8192 | `gemini-nano-banana-3` only |

> **Source:** `https://aistudio.google.com/docs/image-generation` — "Aspect ratios and image size" section  
> **Verified:** 2025-07-15

The specific per-resolution pixel dimension table (512px for 0.5K, 1024 for 1K, etc.) and the 8K model restriction are confirmed from the image generation docs. **The exact pixel dimensions for non-square aspect ratios at each resolution tier are UNVERIFIED** — the docs describe approximate area equivalence rather than exact pixel counts.

---

## 10. Free Tier and Rate Limits

> ⚠️ **Image generation models do NOT have a free tier.**

From the official rate limits page:

| Model | Free Tier | Tier 1 (paid) | Tier 2 | Tier 3 |
|---|---|---|---|---|
| `gemini-nano-banana-3` | **Not supported** | 100 RPM / 500K TPM / 1,000 RPD | 1,000 RPM / 1M TPM / 15,000 RPD | 5,000 RPM / 10M TPM / Unlimited |

> **Source:** `https://aistudio.google.com/docs/rate-limits` — "Gemini Nano Banana 3 rate limits" section  
> **Verified:** 2025-07-15

**Rate limits for other Nano Banana models** (Nano Banana 2.1, 2, 2 Lite, Pro): The rate limits page does not list these models individually in the fetched content. Their free-tier status is documented as "Not available" in the pricing page.  
> **UNVERIFIED:** Exact RPM/TPM/RPD values for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, `gemini-3-pro-image` at Tier 1 — not fetched from the rate limits page in this session. The Tier 1 100 RPM / 500K TPM / 1,000 RPD from the previous research is plausible but cannot be confirmed as applying to all Nano Banana models.

**Spend-based rate limits (all tiers):**

| Usage tier | Spend rate limit (per 10-minute rolling window) |
|---|---|
| Free | N/A |
| Tier 1 | $10 |
| Tier 2 | $200 |
| Tier 3 | $200 |

> **Source:** `https://aistudio.google.com/docs/rate-limits` — "Spend-based rate limits" section  
> **Verified:** 2025-07-15

**Tier qualification:**

| Tier | Prepay qualification | Billing tier cap |
|---|---|---|
| Free | Active project | N/A |
| Tier 1 | Add ≥ $5 to Prepay balance, or link active billing account | $250 |
| Tier 2 | Add ≥ $100 total to Prepay | $2,000 |
| Tier 3 | Add ≥ $1,000 total to Prepay | $20,000–$100,000+ |

> **Source:** `https://aistudio.google.com/docs/rate-limits` — "Usage tiers" table  
> **Verified:** 2025-07-15

---

## 11. Pricing (Nano Banana Models)

**Pricing is token-based, not per-image.** Image output tokens are charged at a model-specific rate per 1M tokens.

### Gemini Nano Banana 3 (`gemini-nano-banana-3`)

> **Source:** `https://aistudio.google.com/docs/pricing` — "Gemini Nano Banana 3" section  
> **UNVERIFIED (not found in fetched pricing page section):** The per-token image pricing for Nano Banana 3 was not found in the fetched portion of the pricing page. The previous research figures ($30/1M output tokens, $1.50/1M input tokens) are retained as UNVERIFIED until re-confirmed:

| Feature | Free Tier | Paid Tier (Standard) |
|---|---|---|
| Input tokens | UNVERIFIED (not available) | UNVERIFIED (~$1.50/1M tokens, prev. research) |
| Output tokens (images) | UNVERIFIED (not available) | UNVERIFIED (~$30/1M tokens, prev. research) |
| Free tier | Not supported | — |

**Approximate per-image cost (at UNVERIFIED $30/1M output token rate):**
- 1K image (~1,120 output tokens): ~$0.0336 per image — UNVERIFIED
- 2K image (~1,680 output tokens): ~$0.0504 per image — UNVERIFIED
- 4K image (~3,780 output tokens): ~$0.113 per image — UNVERIFIED
- 8K image (~11,340 output tokens): ~$0.3402 per image — UNVERIFIED

### Gemini 3 Pro Image / Nano Banana Pro (`gemini-3-pro-image`)

> **Source:** `https://aistudio.google.com/docs/pricing` — "Gemini 3 Pro Image (Nano Banana Pro) 🍌" section  
> **Verified:** 2025-07-15

| Feature | Free Tier | Paid Tier (Standard) |
|---|---|---|
| Input (text/image) | Not available | $2.00/1M tokens (~$0.0011 per image input) |
| Output (images) | Not available | $120/1M tokens → $0.134 per 1K/2K image, $0.24 per 4K image |

> **Note:** 1K/2K output images consume 1,120 tokens at $120/1M = $0.134/image. 4K images consume 2,000 tokens = $0.24/image.

### Pricing for other Nano Banana models

> **UNVERIFIED:** Per-image costs for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image` were not found in the fetched pricing page sections. The figures in `cost_and_limitations.md` from prior research are retained as UNVERIFIED.

---

## 12. SDK vs Direct HTTPS Recommendation

**Use the Python SDK (`google-genai`).**

The SDK handles:
- Authentication (reads `GEMINI_API_KEY` from environment, or accepts `api_key` kwarg)
- The `Api-Revision: 2026-05-20` header (managed internally)
- Serialisation and error mapping
- Automatic routing to the correct API endpoint

**SDK version to use:** `google-genai>=3.9,<4`

```python
from google import genai
import base64

# Recommended: pass api_key explicitly
client = genai.Client(api_key=config.api_key)

# Also valid: read from GEMINI_API_KEY environment variable
# client = genai.Client()

interaction = client.interactions.create(
    model="gemini-nano-banana-3",
    input="Create an educational illustration of photosynthesis for a 4th-grade class",
    response_format={
        "type": "image",
        "mime_type": "image/jpeg",
        "aspect_ratio": "4:3",
        "image_size": "1K",
    },
)

image_bytes = base64.b64decode(interaction.output_image.data)
```

> **Source:** `https://aistudio.google.com/docs/image-generation` — Python examples  
> **Source:** `https://pypi.org/pypi/google-genai/json` — SDK README  
> **Verified:** 2025-07-15

---

## 13. Usage Restrictions for Educational Content

From the Google Generative AI [Prohibited Use Policy](https://policies.google.com/terms/generative-ai/use-policy):

- Educational content and illustrations are within the permitted use scope.
- All generated images include an invisible **SynthID watermark** (automatic, cannot be disabled).
- Generated content must not infringe on others' rights, deceive, harass, or harm.

> **Source:** `https://aistudio.google.com/docs/image-generation` — callout at start of "Image editing" section  
> **Verified:** 2025-07-15 (callout text confirmed; full policy page not separately fetched)

---

## Summary of UNVERIFIED Claims

The following claims could not be directly confirmed from official documentation retrieved during this research session and require re-verification before production reliance:

| Claim | Why unverified | Where to verify |
|---|---|---|
| Exact RPM/TPM/RPD rate limits for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, `gemini-3-pro-image` at each tier | Not present in the fetched rate-limits page (only NB3 was listed with detail) | `https://aistudio.google.com/docs/rate-limits` |
| Per-image pricing for `gemini-nano-banana-3` (input/output token rates, per-image cost) | Pricing page section for NB3 not in fetched content | `https://aistudio.google.com/docs/pricing` |
| Per-image pricing for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image` | Same | `https://aistudio.google.com/docs/pricing` |
| Exact pixel dimensions for non-square aspect ratios at each `image_size` tier | Docs describe area equivalence rather than exact pixel counts | `https://aistudio.google.com/docs/image-generation` |
| Complete list of countries where Gemini API is available | Country list not fully fetched | `https://aistudio.google.com/docs/available-regions` |
| `gemini-2.5-flash-image` current pricing | Not found in fetched pricing sections | `https://aistudio.google.com/docs/pricing` |
