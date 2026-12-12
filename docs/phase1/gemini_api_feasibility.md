# Gemini API Feasibility Research

**Researched:** 2025-07  
**Sources:** Official Gemini Developer API documentation at `https://aistudio.google.com/docs/`

---

## 1. Confirmed Model IDs for Image Generation

Google's native image generation capability is internally named **"Nano Banana"** (the marketing name for the Gemini image generation family). **Imagen models are shut down and are no longer available via the Gemini API** — Nano Banana models are the only option.

| Display Name | Model ID (endpoint string) | Status |
|---|---|---|
| Gemini Nano Banana 3 | `gemini-nano-banana-3` | Stable — latest, recommended for new projects |
| Gemini Nano Banana 2.1 | `gemini-nano-banana-2.1` | Stable — good quality/speed balance |
| Gemini 3.1 Flash Image (Nano Banana 2) | `gemini-3.1-flash-image` | Stable — previous-gen workhorse |
| Gemini 3.1 Flash Lite Image (Nano Banana 2 Lite) | `gemini-3.1-flash-lite-image` | Stable — fastest / cheapest |
| Gemini 3 Pro Image (Nano Banana Pro) | `gemini-3-pro-image` | Stable — premium quality with Thinking |
| Gemini 2.5 Flash Image (legacy Nano Banana) | `gemini-2.5-flash-image` | Legacy — migrate to 2 Lite |

> **Source:** https://aistudio.google.com/docs/image-generation and https://aistudio.google.com/docs/models

> **Important note on Imagen 3:** The original Imagen 3 model (`imagen-3.0-generate-002`) and all Imagen models have been **shut down** and are no longer accessible via the Gemini API. All official documentation now directs developers to use Nano Banana models exclusively.

> **Important note on Gemini 2.0 Flash experimental:** As of this research date, the previously available `gemini-2.0-flash-exp` with image generation (via `responseModalities: ["IMAGE"]` in generateContent) is superseded by the dedicated Nano Banana series. The dedicated image generation endpoint using the Interactions API is now the documented approach.

---

## 2. Exact API Endpoint URL and HTTP Method

**Primary endpoint for image generation (Interactions API):**

```
POST https://generativelanguage.googleapis.com/v1beta/interactions
```

**Required headers:**
```
x-goog-api-key: <GEMINI_API_KEY>
Content-Type: application/json
Api-Revision: 2026-05-20
```

> **Source:** REST examples throughout https://aistudio.google.com/docs/image-generation

The older `generateContent` endpoint (`POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`) works for text-focused models. The image generation models exclusively use the **Interactions API** endpoint above.

---

## 3. Authentication Method

Authentication is via an **API key passed in the `x-goog-api-key` HTTP request header**.

```bash
-H "x-goog-api-key: $GEMINI_API_KEY"
```

The API key is obtained from https://aistudio.google.com/api-keys and should be stored in an environment variable — never hardcoded in source or logs.

There is no OAuth requirement for the Gemini Developer API (it differs from Vertex AI, which requires service account credentials).

> **Source:** https://aistudio.google.com/docs/quickstart

---

## 4. Request Body Schema for Image Generation

### Minimal text-to-image request (REST)

```json
{
  "model": "gemini-nano-banana-3",
  "input": [
    {
      "type": "text",
      "text": "Create an educational illustration of the water cycle for a 4th-grade science lesson"
    }
  ]
}
```

### Request with explicit output format control

```json
{
  "model": "gemini-nano-banana-3",
  "input": [
    {
      "type": "text",
      "text": "Create an educational illustration of the water cycle"
    }
  ],
  "response_format": {
    "type": "image",
    "mime_type": "image/jpeg",
    "aspect_ratio": "16:9",
    "image_size": "2K"
  }
}
```

### Image editing request (image + text input)

```json
{
  "model": "gemini-nano-banana-3",
  "input": [
    {
      "type": "text",
      "text": "Add labels to identify each stage of the cycle"
    },
    {
      "type": "image",
      "mime_type": "image/jpeg",
      "data": "<BASE64_ENCODED_IMAGE_BYTES>"
    }
  ]
}
```

### Multi-turn follow-up (reference previous interaction)

```json
{
  "model": "gemini-nano-banana-3",
  "input": "Now make the labels larger and in bold font",
  "previous_interaction_id": "<INTERACTION_ID_FROM_PRIOR_RESPONSE>",
  "response_format": {
    "type": "image",
    "mime_type": "image/jpeg",
    "aspect_ratio": "16:9",
    "image_size": "2K"
  }
}
```

**`response_format` fields:**
- `type` — always `"image"` for image output
- `mime_type` — `"image/jpeg"` or `"image/png"` (optional; defaults chosen by model)
- `aspect_ratio` — string like `"1:1"`, `"16:9"`, `"4:3"` (see Section 7)
- `image_size` — `"1K"`, `"2K"`, `"4K"`, `"8K"` (8K only on `gemini-nano-banana-3`)
- `background` — `"auto"` (default), `"transparent"`, or `"opaque"` (Nano Banana 3 only, requires `v1beta` API version)

> **Source:** https://aistudio.google.com/docs/image-generation REST examples

---

## 5. Response Schema — Where Image Bytes Live

The API returns a JSON object. Generated image bytes live at:

```
response.steps[].content[].data
```

where the matching `content` block has `"type": "image"`.

**Example response (abbreviated):**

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

**To extract with `jq`:**
```bash
jq -r '[.steps[] | select(.type == "model_output") | .content[] | select(.type == "image")][0].data' \
  response.json | base64 -d > output.jpg
```

**SDK convenience property:** The Python and JavaScript SDKs expose `interaction.output_image.data` as a shortcut to the last generated image block's base64 data. For multi-image responses (layer decomposition, interleaved stories), you must iterate over `interaction.steps`.

> **Source:** https://aistudio.google.com/docs/image-generation (REST and Python examples)

---

## 6. Supported Output MIME Types

| MIME Type | Support |
|---|---|
| `image/jpeg` | ✅ Supported on all Nano Banana models |
| `image/png` | ✅ Supported on all Nano Banana models |
| `image/webp` | ❌ Not documented as supported |
| `image/svg+xml` | ✅ Layered SVG output on `gemini-nano-banana-3` only (via `svg_layering` mode) |

**Default MIME type behavior:**
- When `response_format.mime_type` is omitted and `background` is `"auto"` or omitted: the model chooses JPEG (opaque) or PNG (transparent) based on prompt context.
- When `background` is `"transparent"`: defaults to PNG.
- When `background` is `"opaque"`: defaults to JPEG.

> **Source:** https://aistudio.google.com/docs/image-generation (Native alpha transparency section)

---

## 7. Supported Aspect Ratios and Resolutions

All Nano Banana models support: `1:1`, `2:3`, `3:2`, `3:4`, `4:3`, `4:5`, `5:4`, `9:16`, `16:9`, `21:9`

Models `gemini-nano-banana-3`, `gemini-nano-banana-2.1`, and `gemini-3.1-flash-image` additionally support: `1:4`, `4:1`, `1:8`, `8:1`

### Resolution tiers by image size

| `image_size` | Approximate pixel dimensions (1:1) | Notes |
|---|---|---|
| `0.5K` / `512px` | 512 × 512 | Only on `gemini-3.1-flash-image`; NOT on Nano Banana 3 or 2.1 |
| `1K` | 1024 × 1024 | All models |
| `2K` | 2048 × 2048 | All except legacy `gemini-2.5-flash-image` |
| `4K` | 4096 × 4096 | All except legacy `gemini-2.5-flash-image` |
| `8K` | 8192 × 8192 | `gemini-nano-banana-3` only |

`gemini-nano-banana-3` defines resolution tiers by pixel area rather than strict UHD dimensions, so `16:9` at `8K` outputs approximately 10880 × 6120 (~66.6 MP, area-equivalent to 8192 × 8192).

**Default resolution when `image_size` is omitted:** The model selects a default (typically 1K for most prompts).

> **Source:** https://aistudio.google.com/docs/image-generation (Aspect ratios and image size section)

---

## 8. Free Tier Eligibility and Rate Limits

> ⚠️ **Critical finding: Image generation models do NOT have a free tier.**

From the official rate limits page (https://aistudio.google.com/docs/rate-limits):

| Model | Free Tier | Tier 1 (paid) | Tier 2 | Tier 3 |
|---|---|---|---|---|
| `gemini-nano-banana-3` | **Not supported** | 100 RPM / 500K TPM / 1,000 RPD | 1,000 RPM / 1M TPM / 15,000 RPD | 5,000 RPM / 10M TPM / unlimited |

The other Nano Banana models (`gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, `gemini-3-pro-image`) are similarly marked as "Not available" on the Free tier in the pricing documentation.

**To use image generation, the project must have billing enabled (Tier 1 or higher).**

Tier 1 qualification: add at least $5 to a Prepay balance or link an active billing account.

> **Source:** https://aistudio.google.com/docs/rate-limits and https://aistudio.google.com/docs/pricing

---

## 9. Regional Availability

The Gemini API and Google AI Studio are available in **180+ countries and territories**. Notable regions where it is NOT available include China, North Korea, Iran, Cuba, and Russia (not listed in the official supported regions).

The full list covers all major markets including: Albania, Algeria, Argentina, Australia, Austria, Bangladesh, Brazil, Canada, Egypt, France, Germany, India, Indonesia, Japan, Kenya, Malaysia, Mexico, Nigeria, Pakistan, Philippines, Saudi Arabia, Singapore, South Africa, South Korea, Thailand, Turkey, UAE, UK, USA, Vietnam, and many more.

Regional availability applies to both Google AI Studio access and direct API calls.

> **Source:** https://aistudio.google.com/docs/available-regions

---

## 10. Usage Restrictions for Educational Content

From the Google Generative AI [Prohibited Use Policy](https://policies.google.com/terms/generative-ai/use-policy):

- Educational content and illustrations are explicitly within the permitted use scope.
- Generated images must not deceive, harass, or harm.
- Content that infringes on others' rights (copyright, likeness) is prohibited.
- All generated images include an invisible **SynthID watermark** applied by Google — this is automatic and cannot be disabled.

There are no special restrictions on educational content generation for VLAS's use case (generating educational illustrations from factual topic prompts). The use case is well within policy.

> **Source:** https://aistudio.google.com/docs/image-generation ("Make sure you have the necessary rights" callout)

---

## 11. SDK vs Direct HTTPS Recommendation

### Python SDK: `google-genai`

Install:
```bash
pip install -U google-genai
```

The SDK is the `google-genai` package (not the older `google-generativeai`). The module is imported as `from google import genai`.

The SDK **fully supports** image generation via the Interactions API:

```python
from google import genai
import base64

client = genai.Client()  # reads GEMINI_API_KEY from environment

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

with open("output.jpg", "wb") as f:
    f.write(base64.b64decode(interaction.output_image.data))
```

### Recommendation: Use the Python SDK

**Use the `google-genai` Python SDK** rather than direct HTTPS for the VLAS implementation.

Reasons:
1. The SDK handles authentication, serialization, retries, and error mapping automatically.
2. The convenience property `interaction.output_image.data` simplifies response handling.
3. All official code examples use the SDK.
4. The SDK is actively maintained alongside the API and version-pinned to compatible API revisions.
5. Direct HTTPS requires the `Api-Revision` header to be managed manually — the SDK handles this internally.

Direct HTTPS is acceptable if `google-genai` cannot be installed (e.g., restricted environment), but the SDK is the lower-maintenance choice for VLAS.

> **Source:** https://aistudio.google.com/docs/quickstart (SDK install section)
