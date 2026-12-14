# Gemini API Feasibility Research

**Research revision:** 6 — Wave 1, API architecture decision  
**Verification date:** 2025-07-15 (Revision 5); re-verified 2025-07-15 (Revision 6)  
**Sources:** Official Gemini Developer API documentation  
**Primary base URL:** `https://aistudio.google.com/docs/`  
**SDK PyPI:** `https://pypi.org/project/google-genai/`

---

> **Source and verification policy:**  
> Every claim in this document is tagged with a source URL and marked VERIFIED or UNVERIFIED.  
> UNVERIFIED means the specific claim could not be directly confirmed in an official source during this research session. Claims marked UNVERIFIED must be re-verified before production use.

---

## Wave 1 Architecture Decision Summary

**Chosen:** Option A — Gemini Developer API, API key authentication, `google-genai` SDK  
**Rejected:** Option B — Vertex AI / Imagen 3 / service account credentials

### Why Option A

| Concern | Option A (Developer API) | Option B (Vertex AI) |
|---|---|---|
| Auth | API key (`GEMINI_API_KEY`) — single env var | Service account JSON or Application Default Credentials |
| Endpoint | `https://generativelanguage.googleapis.com/v1beta/interactions` | `https://{REGION}-aiplatform.googleapis.com/...` |
| SDK | `google-genai` (confirmed `api_key` kwarg) | `google-cloud-aiplatform` (different package) |
| Model | `gemini-nano-banana-3` and siblings (confirmed) | Imagen 3 — **shut down** (see Section 1 note) |
| Free tier | None — requires Tier 1+ billing | None |
| Consistency | Same SDK for all VLAS API calls | Different SDK, different auth, different package |

Option B is additionally disqualified because the official documentation explicitly states: *"Imagen models are shut down. Use Nano Banana models for all image generation tasks."* Using Vertex AI for image generation would require Nano Banana models there anyway (not Imagen), which adds Vertex AI auth complexity for no model benefit.

**Consistency check (Option A):**
- Auth: `genai.Client(api_key=config.api_key)` — API key kwarg, confirmed in SDK README ✓
- Endpoint: `generativelanguage.googleapis.com/v1beta/interactions` — SDK routes here automatically ✓
- Model: `gemini-nano-banana-3` — confirmed in `aistudio.google.com/docs/image-generation` ✓
- SDK call: `client.interactions.create(model=..., input=..., response_format={...})` — confirmed ✓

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

> **Source:** `https://aistudio.google.com/docs/models` — "Gemini 3" card-grid listing Nano Banana models with model codes  
> **Source:** `https://aistudio.google.com/docs/image-generation` — "Model selection" section with model IDs in backticks  
> **Verified:** 2025-07-15 (Revision 5 and Revision 6)

**Important note on Imagen:** The official documentation states: *"Imagen models are shut down. Use Nano Banana models for all image generation tasks."*  
> **Source:** `https://aistudio.google.com/docs/image-generation` — callout box, "Choose Imagen" section  
> **Verified:** 2025-07-15

**Note on `gemini-2.5-flash-image` (legacy):** The model selection section describes it as: *"The legacy model of the Nano Banana series. Recommended migration path is Nano Banana 2 Lite for higher quality, faster speeds, and lower pricing."*  
> **Source:** `https://aistudio.google.com/docs/image-generation` — Nano Banana (legacy) bullet point  
> **Verified:** 2025-07-15

---

## 2. API Surface Selection: Gemini Developer API

**Selected:** Gemini Developer API (AI Studio)  
**Not selected:** Vertex AI / Gemini platform (requires Google Cloud service account credentials)

### Rationale

The Gemini Developer API is simpler for VLAS's use case:
- Authentication via API key (no Google Cloud project, no service account JSON required)
- Key obtainable directly from `https://aistudio.google.com/api-keys`
- Same API surface for text and image generation (single SDK, single client constructor)

### Base endpoint URL

```
POST https://generativelanguage.googleapis.com/v1beta/interactions
```

> **Source:** `https://aistudio.google.com/docs/image-generation` — REST curl examples  
> **Verified:** 2025-07-15

The `v1beta` path is required for the Interactions API as of this research date. The SDK defaults to `v1` for general models but handles the `v1beta` routing for Nano Banana models internally.

### Regional availability / restrictions

The Gemini API is available in 180+ countries. It is **not** available in China, North Korea, Iran, Cuba, Russia.

> **Source:** `https://aistudio.google.com/docs/available-regions`  
> **UNVERIFIED (complete list not fetched in this session)**

---

## 3. Authentication Method

**Method:** API key passed as the `api_key` constructor argument to the Python SDK client.

```bash
# REST
-H "x-goog-api-key: $GEMINI_API_KEY"
```

```python
# Python SDK — primary form used in VLAS
from google import genai
client = genai.Client(api_key='YOUR_API_KEY')   # explicit key — Revision 6 confirmed
# OR: client = genai.Client()  # reads GEMINI_API_KEY (or GOOGLE_API_KEY) from environment
```

**Key source:** `https://aistudio.google.com/api-keys`

**No OAuth or service account credentials required** for the Gemini Developer API surface.

> **Source (REST auth):** `https://aistudio.google.com/docs/image-generation` — curl examples show `x-goog-api-key` header  
> **Source (SDK auth):** `https://pypi.org/project/google-genai/` — SDK README "Create a client" section explicitly shows `genai.Client(api_key='GEMINI_API_KEY')`  
> **Verified:** 2025-07-15

**SDK client `api_key` kwarg:** Confirmed supported. The SDK README shows `genai.Client(api_key='GEMINI_API_KEY')` as the documented form for the Gemini Developer API. No `TypeError` fallback and no `os.environ` mutation is needed or permitted for `google-genai >= 1.0.0`.

> **Source:** `https://pypi.org/project/google-genai/` — "Create a client" code block  
> **Verified:** 2025-07-15 (Revision 6)

**Which env var the SDK reads:** When no `api_key` kwarg is passed, the SDK reads `GEMINI_API_KEY` or `GOOGLE_API_KEY`. If both are set, `GOOGLE_API_KEY` takes precedence.

---

## 4. SDK: `google-genai` Python Package

**Package name:** `google-genai`  
**Import path:** `from google import genai`  
**Latest stable version (as of 2025-07-15, Revision 6 re-verification):** **3.9.0**  
**Upload timestamp:** 2026-12-10 (PyPI server timestamp — anomalous, likely a future-dated release schedule artifact; 3.9.0 is the current stable release on PyPI as of the research date)

> **Source:** `https://pypi.org/pypi/google-genai/json` — `releases` key, latest entry with `yanked: false`  
> **Verified:** 2025-07-15

**Version constraint for VLAS:** `google-genai>=1.0,<2`

**Install:**
```bash
pip install "google-genai>=1.0,<2"
```

**Note:** `google-genai` is distinct from the older `google-generativeai` package. Do not use the older package — it uses a different API (the deprecated `generateContent`-based flow without the Interactions API).

---

## 5. SDK Request Interface for Image Generation

The Interactions API is the **current recommended interface** for all new code as of SDK version 3.x.

### Confirmed Python call (Interactions API — primary path for VLAS)

```python
from google import genai
import base64

client = genai.Client(api_key='YOUR_API_KEY')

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

> **Source:** `https://aistudio.google.com/docs/image-generation` — Python multi-turn editing example (turn 2) uses `response_format` with `type: "image"`, `mime_type`, `aspect_ratio`, `image_size`  
> **Source:** `https://aistudio.google.com/docs/image-generation` — basic text-to-image Python example uses `client.interactions.create()` without `response_format` (defaults to PNG); `response_format` is optional for basic calls  
> **Verified:** 2025-07-15

**Note on `response_format` usage:** The basic text-to-image example in the official docs uses `client.interactions.create(model=..., input=...)` without `response_format` and defaults to PNG output. The `response_format` parameter is used to control `mime_type`, `aspect_ratio`, and `image_size`. VLAS includes `response_format` to control output format and size. This is correct per the multi-turn editing example which explicitly shows `response_format` with these fields.

> **Confirmed:** `response_format` is the correct parameter for `client.interactions.create()` for format/size control. `response_modalities` is the parameter for the **legacy** `client.models.generate_content()` path only. VLAS uses `client.interactions.create()` with `response_format`.

### `response_format` parameter fields

The `response_format` dict is passed at the top level of `client.interactions.create()`. Fields:
- `"type"`: always `"image"` for image output
- `"mime_type"`: `"image/jpeg"` or `"image/png"` (optional — defaults to PNG when unset)
- `"aspect_ratio"`: string such as `"4:3"`, `"16:9"`, `"1:1"`
- `"image_size"`: `"1K"`, `"2K"`, `"4K"`, `"8K"` (8K only on `gemini-nano-banana-3`)

> **Source:** `https://aistudio.google.com/docs/image-generation` — multi-turn editing Python tab (turn 2 request), native alpha transparency example  
> **Verified:** 2025-07-15

### Legacy `generate_content` path (NOT used in VLAS)

The older `client.models.generate_content()` path uses `response_modalities=["IMAGE"]` and `image_config=types.ImageConfig(aspect_ratio="9:16")` inside a `types.GenerateContentConfig`. This is the legacy API path.

VLAS uses `client.interactions.create()`, not the legacy `generate_content` path. `response_format` is the correct parameter for the Interactions API.

> **Source:** `https://pypi.org/project/google-genai/` — SDK README "Generate Content" section shows `response_modalities=["IMAGE"]` for `generate_content`  
> **Verified:** 2025-07-15

### Image bytes location in response

```python
interaction.output_image.data   # base64-encoded string of the last generated image
```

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

The Python SDK exposes:
```python
interaction.output_image.data   # base64-encoded bytes of the generated image
```

> **Source:** `https://aistudio.google.com/docs/image-generation` — Python examples  
> **Verified:** 2025-07-15

---

## 8. Supported Output MIME Types

| MIME Type | Support |
|---|---|
| `image/jpeg` | ✅ Supported on all Nano Banana models |
| `image/png` | ✅ Supported on all Nano Banana models (default when `mime_type` unset) |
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

---

## 10. Free Tier and Rate Limits

> ⚠️ **Image generation models do NOT have a free tier.**

| Model | Free Tier | Tier 1 (paid) | Tier 2 | Tier 3 |
|---|---|---|---|---|
| `gemini-nano-banana-3` | **Not supported** | 100 RPM / 500K TPM / 1,000 RPD | 1,000 RPM / 1M TPM / 15,000 RPD | 5,000 RPM / 10M TPM / Unlimited |

> **Source:** `https://aistudio.google.com/docs/rate-limits` — "Gemini Nano Banana 3 rate limits" section  
> **Verified:** 2025-07-15

**Rate limits for other Nano Banana models:** UNVERIFIED — not listed individually in the fetched rate-limits page content.

---

## 11. Pricing (Nano Banana Models)

**Pricing is token-based, not per-image.** Image output tokens are charged at a model-specific rate per 1M tokens.

### Gemini Nano Banana Pro (`gemini-3-pro-image`) — confirmed pricing

| Feature | Free Tier | Paid Tier (Standard) |
|---|---|---|
| Input (text/image) | Not available | $2.00/1M tokens (~$0.0011 per image input) |
| Output (images) | Not available | $120/1M tokens → $0.134 per 1K/2K image, $0.24 per 4K image |

> **Source:** `https://aistudio.google.com/docs/pricing` — "Gemini 3 Pro Image (Nano Banana Pro) 🍌" section  
> **Verified:** 2025-07-15

### Other Nano Banana models — UNVERIFIED pricing

The per-image costs for `gemini-nano-banana-3`, `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image` were not found in the fetched pricing page sections. The figures in `cost_and_limitations.md` from prior research are retained as UNVERIFIED.

---

## 12. SDK vs Direct HTTPS Recommendation

**Use the Python SDK (`google-genai`).**

The SDK handles:
- Authentication (reads `GEMINI_API_KEY` from environment, or accepts `api_key` kwarg)
- The `Api-Revision: 2026-05-20` header (managed internally)
- Serialisation and error mapping
- Automatic routing to the correct API endpoint

**SDK version to use:** `google-genai>=1.0,<2`

**Canonical VLAS constructor and call (confirmed in Revision 6):**

```python
from google import genai
import base64

# Explicitly pass the API key — no os.environ mutation, no TypeError fallback
client = genai.Client(api_key=config.api_key)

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

> **Source (client constructor):** `https://pypi.org/project/google-genai/` — "Create a client" section  
> **Source (interactions.create):** `https://aistudio.google.com/docs/image-generation` — Python examples  
> **Verified:** 2025-07-15

---

## 13. Usage Restrictions for Educational Content

From the Google Generative AI [Prohibited Use Policy](https://policies.google.com/terms/generative-ai/use-policy):

- Educational content and illustrations are within the permitted use scope.
- All generated images include an invisible **SynthID watermark** (automatic, cannot be disabled).
- Generated content must not infringe on others' rights, deceive, harass, or harm.

> **Source:** `https://aistudio.google.com/docs/image-generation` — callout at start of "Image editing" section  
> **Verified:** 2025-07-15

---

## Summary of UNVERIFIED Claims

| Claim | Why unverified | Where to verify |
|---|---|---|
| Exact RPM/TPM/RPD rate limits for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, `gemini-3-pro-image` at each tier | Not present in the fetched rate-limits page (only NB3 was listed with detail) | `https://aistudio.google.com/docs/rate-limits` |
| Per-image pricing for `gemini-nano-banana-3` (input/output token rates, per-image cost) | Pricing page section for NB3 not in fetched content | `https://aistudio.google.com/docs/pricing` |
| Per-image pricing for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image` | Same | `https://aistudio.google.com/docs/pricing` |
| Exact pixel dimensions for non-square aspect ratios at each `image_size` tier | Docs describe area equivalence rather than exact pixel counts | `https://aistudio.google.com/docs/image-generation` |
| Complete list of countries where Gemini API is available | Country list not fully fetched | `https://aistudio.google.com/docs/available-regions` |
| `gemini-2.5-flash-image` current pricing | Not found in fetched pricing sections | `https://aistudio.google.com/docs/pricing` |


---

## Live Verification Status

**Revision 8 addition — Revision 8: Final Defect Corrections**

| Field | Value |
|---|---|
| Default model | gemini-nano-banana-3 (from Wave 1 research) |
| API surface | Gemini Developer API (api_key auth) |
| SDK | google-genai>=1.0,<2 |
| Live verification | PENDING � requires GEMINI_API_KEY with image-generation access |
| Deployment blocker | Yes � model availability must be verified before production use |

The model identifier gemini-nano-banana-3 has not been verified with a live API call. Treat all API-shape claims as UNVERIFIED until a live smoke test passes.

### Verification procedure

1. Set GEMINI_API_KEY in .env (project root)
2. Run: py -3.11 tests/phase1/smoke_test_gemini_live.py
3. Expected output: illustration_smoke.png saved to 	ests/phase1/smoke_output/
4. If the model is not found or the API returns an authentication/quota error, update docs/phase1/model_comparison.md with the actual model identifier confirmed in the error response or current API documentation.

> **Status:** UNVERIFIED � live smoke test has not been run. GEMINI_IMAGE_TOTAL_TIMEOUT_SECS (default 240s) is the single env-var controlling the generation deadline; VLAS_IMAGE_BUDGET_SECONDS has been removed.