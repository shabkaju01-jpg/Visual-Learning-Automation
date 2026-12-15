# Gemini API Feasibility Research

**Research revision:** 8 — Phase 1 Gemini integration; verification-status taxonomy added and verification dates corrected  
**Original research:** 2025-07-15 (Wave 1, API architecture decision)  
**Re-checked:** 2026-12-15 — only for the claims listed as VERIFIED-OFFICIAL-DOCS or VERIFIED-SDK below; every other claim remains dated 2025-07-15 and is marked stale  
**Sources:** Official Gemini Developer API documentation  
**Primary base URL:** `https://aistudio.google.com/docs/`  
**SDK PyPI:** `https://pypi.org/project/google-genai/`

---

> **Source and verification policy:**  
> Every claim in this document is tagged with a source URL and one of the four statuses defined in the taxonomy below. Claims that were not re-checked on 2026-12-15 are labeled `Last verified: 2025-07-15 — stale; re-verification required` and must be re-verified before production use.

---

## Verification-Status Taxonomy (added Revision 8, 2026-12-15)

### (a) VERIFIED-OFFICIAL-DOCS — re-checked 2026-12-15 against the cited official pages

| Claim | Source URL |
|---|---|
| Nano Banana is Gemini's native image generation capability; six model IDs exist: `gemini-nano-banana-3`, `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, `gemini-3-pro-image`, `gemini-2.5-flash-image` (legacy) | `https://aistudio.google.com/docs/image-generation` — "Model selection" |
| Imagen models are shut down; Nano Banana models are the image generation path | `https://aistudio.google.com/docs/image-generation` — "When to use Imagen" callout and "Other image generation modes" |
| `gemini-2.5-flash-image` is deprecated and will be shut down on March 15, 2027; migration target is Gemini 3.1 Flash Lite Image | `https://aistudio.google.com/docs/pricing` — "Gemini 2.5 Flash Image" deprecation callout |
| Interactions API request shape: `client.interactions.create(model=..., input=...)`; optional `response_format` with `type: "image"`, `mime_type`, `aspect_ratio`, `image_size`; image bytes at `interaction.output_image.data` (base64) | `https://aistudio.google.com/docs/image-generation` — Python tabs of the text-to-image and editing examples |
| REST endpoint `POST https://generativelanguage.googleapis.com/v1beta/interactions` with `x-goog-api-key`, `Content-Type: application/json`, and `Api-Revision: 2026-05-20` headers | `https://aistudio.google.com/docs/image-generation` — REST tabs |
| All generated images include a SynthID watermark | `https://aistudio.google.com/docs/image-generation` — model selection section |
| Feature availability: native alpha transparency, layer decomposition (3–6 layers), object segmentation, layered SVG output, 8K output, direct upsampling are Nano Banana 3 only; 512px (0.5K) is 3.1 Flash Image only; 1:4, 4:1, 1:8, 8:1 aspect ratios are NB3 / NB2.1 / 3.1 Flash Image only; up to 14 reference images; batch API supports the same capabilities | `https://aistudio.google.com/docs/image-generation` — "Features of Nano Banana" |
| Free tier is not available for any listed Nano Banana image model (pricing tables show "Not available" for the Free Tier column) | `https://aistudio.google.com/docs/pricing` — per-model pricing tables |
| Rate limits for `gemini-nano-banana-3`: Free not supported; Tier 1 100 RPM / 500,000 TPM / 1,000 RPD; Tier 2 1,000 RPM / 1,000,000 TPM / 15,000 RPD; Tier 3 5,000 RPM / 10,000,000 TPM / Unlimited | `https://aistudio.google.com/docs/rate-limits` — "Gemini Nano Banana 3 rate limits" |
| Usage tiers: Tier 1 = billing set up + ≥ $5 Prepay (or linked active billing account), cap $250; Tier 2 = $100 total Prepay / $100 + 3 days postpay, cap $2,000; Tier 3 = $1,000 total Prepay / $1,000 + 30 days postpay, cap $20,000–$100,000+; Free→Tier 1 upgrades typically instant | `https://aistudio.google.com/docs/rate-limits` — "Usage tiers" and "How to upgrade to the next tier" |
| Spend-based rate limits per rolling 10 minutes: Free N/A, Tier 1 $10, Tier 2 $200, Tier 3 $200; exceeding returns `429 RESOURCE_EXHAUSTED`; IPM is only calculated for image-capable (Nano Banana) models | `https://aistudio.google.com/docs/rate-limits` — "Spend-based rate limits" and "How rate limits work" |
| Pricing for `gemini-nano-banana-3`, `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, `gemini-3-pro-image` (figures reproduced in Section 11 and in `cost_and_limitations.md`) | `https://aistudio.google.com/docs/pricing` — per-model sections |
| Layered SVG output shares the standard text/image output token rates rather than a separate pricing tier | `https://aistudio.google.com/docs/pricing` — Nano Banana 3 pricing footnote |
| The supported-regions page lists the available countries/territories; China, Russia, Iran, North Korea, and Cuba are absent from that list | `https://aistudio.google.com/docs/available-regions` — "Available regions" list (fetched in full this session) |

### (b) VERIFIED-SDK — confirmed 2026-12-15 against the installed `google-genai` 2.34.0 surface, the SDK's published package metadata, and the SDK source at tag `v2.34.0`

| Claim | How confirmed |
|---|---|
| Package `google-genai`, import `from google import genai` | Installed package 2.34.0 (`importlib.metadata.version("google-genai")` → 2.34.0) |
| `genai.Client(api_key=...)` constructor kwarg is supported without `os.environ` mutation | Constructed `genai.Client(api_key="x")` successfully in the installed 2.34.0 (`google/genai/client.py` at tag `v2.34.0`) |
| `client.interactions.create()` is the standard 2.x interface (`client.models.generate_content()` is labelled legacy) | SDK README at `v2.34.0`: "Use the Interactions API for new code"; `google/genai/interactions.py` exports `create` and `get` |
| `client.models` and `client.aio` namespaces exist in 2.34.0 | `hasattr` checks on the constructed client |
| VLAS pin `google-genai>=2.34.0,<3` installs 2.34.0 | `requirements.txt` pin and installed version |
| SDK README documents `genai.Client(api_key='GEMINI_API_KEY')` and `client.interactions.create(...)`; `genai.Client()` reads `GEMINI_API_KEY` | `https://pypi.org/project/google-genai/` — "Create a client" and "Quickstart (Interactions API)" (re-checked 2026-12-15) |
| Latest stable `google-genai` release on PyPI is 3.9.0 (2026-12-10); newest stable 2.x release is 2.34.0; VLAS pins `>=2.34.0,<3` per the SDK README's "pin below 3.0.0" guidance | `https://pypi.org/pypi/google-genai/json` — releases list (re-checked 2026-12-15) |

### (c) VERIFIED-LIVE-API — claims confirmed against the live service (attempted 2026-12-15, SDK 2.34.0)
| Claim | How confirmed |
|---|---|
| The SDK 2.x Interactions request shape is accepted by the live service — the Revision 8 blocker (`The legacy Interactions API schema is no longer supported. Please upgrade your google-genai Python SDK to version >= 2.0.0`) no longer occurs | Live `POST https://generativelanguage.googleapis.com/v1beta/interactions` with the 2.x payload (model `gemini-nano-banana-2.1`, `input`, image `response_format` entry) was processed and answered with an application-level quota error, not a schema rejection |
| Auth with the configured `GEMINI_API_KEY` succeeds at the live service | The same live POST was authenticated and routed to the model quota check; the body is a quota error, not `UNAUTHENTICATED`/`PERMISSION_DENIED` |
| Image generation is blocked on the current account because the key's project is on the Free Tier, where this model's quota is zero | Live response (verbatim, 2026-12-15): HTTP 429, `Retry-After: 8972`, body `{"error":{"message":"Rate limit exceeded for model gemini-nano-banana-2.1 (limit: 0 requests per day on Free Tier). Please upgrade your tier at https://aistudio.google.com/rate-limit.","code":"too_many_requests"}}` |

No image bytes were received, so no end-to-end image-output claim is live-verified. Live generation stays PENDING-with-error (KI-R8-1) until the account is billing-enabled; production readiness is not claimed.

### (d) UNVERIFIED — not confirmed in this session; retained from prior research

| Claim | Status |
|---|---|
| Rate limits (RPM/TPM/RPD per tier) for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, `gemini-3-pro-image` | Last verified: 2025-07-15 — stale; re-verification required (no per-model interactive tables for these models were present in the fetched rate-limits sections) |
| Pricing for the legacy `gemini-2.5-flash-image` | Last verified: 2025-07-15 — stale; re-verification required (model section fetched, price rows not captured) |
| `image/webp` output support | Last verified: 2025-07-15 — stale; re-verification required |
| Exact pixel dimensions for every aspect ratio at every `image_size` tier | Last verified: 2025-07-15 — stale; re-verification required (the docs publish per-ratio dimension tables; 1K rows for 4:3, 4:5, 5:4, 9:16, 16:9, and 21:9 were seen this session, but the complete tables were not captured) |
| Exact env-var precedence (`GOOGLE_API_KEY` over `GEMINI_API_KEY`) when no `api_key` kwarg is passed | Last verified: 2025-07-15 — stale; re-verification required |
| Every API-shape claim above as it behaves against the live service | UNVERIFIED until the live smoke test passes (see VERIFIED-LIVE-API) |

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
- Auth: `genai.Client(api_key=config.api_key)` — API key kwarg, confirmed in SDK README and installed 2.34.0 surface ✓ (re-checked 2026-12-15)
- Endpoint: `generativelanguage.googleapis.com/v1beta/interactions` — shown in the docs' REST examples ✓ (re-checked 2026-12-15)
- Model: `gemini-nano-banana-2.1` — verified in the SDK 2.x Interactions `Model` enum; `gemini-nano-banana-3` is absent from that enum (2026-12-15)
- SDK call: `client.interactions.create(model=..., input=..., response_format={...})` — confirmed in the docs' Python examples ✓ (re-checked 2026-12-15)

---

## 1. Confirmed Model IDs for Image Generation

Google's native image generation capability is internally named **"Nano Banana"**. It is the **only** supported image generation path via the Gemini Developer API.

| Display Name | Model ID (endpoint string) | Lifecycle status |
|---|---|---|
| Nano Banana 3 | `gemini-nano-banana-3` | Docs-listed; NOT in the SDK 2.x model enum — not configurable in VLAS |
| Nano Banana 2.1 | `gemini-nano-banana-2.1` | Current |
| Nano Banana 2 | `gemini-3.1-flash-image` | Current (previous generation) |
| Nano Banana 2 Lite | `gemini-3.1-flash-lite-image` | Current |
| Nano Banana Pro | `gemini-3-pro-image` | Current |
| Nano Banana (legacy) | `gemini-2.5-flash-image` | Deprecated — shut down March 15, 2027; migrate to Nano Banana 2 Lite |

> **Source:** `https://aistudio.google.com/docs/image-generation` — "Model selection" section with model IDs  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15 (including the legacy model's deprecation and shutdown date)

**Important note on Imagen:** The official documentation states: *"Imagen models are shut down. Use Nano Banana models for all image generation tasks."*  
> **Source:** `https://aistudio.google.com/docs/image-generation` — "When to use Imagen" callout  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

**Note on `gemini-2.5-flash-image` (legacy):** The model selection section describes it as the legacy model of the Nano Banana series with Nano Banana 2 Lite as the recommended migration path; the pricing page adds the March 15, 2027 shutdown date.  
> **Source:** `https://aistudio.google.com/docs/image-generation` and `https://aistudio.google.com/docs/pricing`  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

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
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

The `v1beta` path is used by the Interactions API examples as of the re-check date. The SDK handles request routing internally; VLAS does not hard-code the path.

### Regional availability / restrictions

The supported-regions page lists the available countries and territories. China (mainland), Russia, Iran, North Korea, and Cuba are absent from that list.

> **Source:** `https://aistudio.google.com/docs/available-regions` — full list fetched this session  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15 (list contents and the named exclusions). The "~180 countries" count remains approximate and uncounted.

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
client = genai.Client(api_key='YOUR_API_KEY')   # explicit key
# OR: client = genai.Client()  # reads GEMINI_API_KEY from the environment
```

**Key source:** `https://aistudio.google.com/api-keys`

**No OAuth or service account credentials required** for the Gemini Developer API surface.

> **Source (REST auth):** `https://aistudio.google.com/docs/image-generation` — REST examples show the `x-goog-api-key` header  
> **Source (SDK auth):** `https://pypi.org/project/google-genai/` — SDK README "Create a client" section shows `genai.Client(api_key='GEMINI_API_KEY')`  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15 (README form re-fetched; constructor kwarg exercised against installed 2.34.0)

**SDK client `api_key` kwarg:** Confirmed supported. The SDK README shows `genai.Client(api_key='GEMINI_API_KEY')`, and the installed 2.34.0 constructs a client from that kwarg. No `TypeError` fallback and no `os.environ` mutation is needed or permitted for `google-genai >= 2.0.0`.

**Which env var the SDK reads:** When no `api_key` kwarg is passed, the SDK README states that `genai.Client()` reads the API key from `GEMINI_API_KEY`.  
> **Status:** Last verified: 2025-07-15 — stale; re-verification required (the `GOOGLE_API_KEY` precedence detail was not re-confirmed this session).

---

## 4. SDK: `google-genai` Python Package

**Package name:** `google-genai`  
**Import path:** `from google import genai`  
**Latest stable version on PyPI (re-checked 2026-12-15):** **3.9.0** (2026-12-10); newest stable release in the 2.x line: **2.34.0**  
**Version used by VLAS:** **2.34.0**, installed under the pin `google-genai>=2.34.0,<3`

> **Source:** `https://pypi.org/pypi/google-genai/json` — releases list, latest non-yanked entry  
> **Source:** installed package metadata (`importlib.metadata.version("google-genai")` → 2.34.0)  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

**Version constraint for VLAS:** `google-genai>=2.34.0,<3`

**Install:**
```bash
pip install "google-genai>=2.34.0,<3"
```

**Note:** `google-genai` is distinct from the older `google-generativeai` package. Do not use the older package — it uses a different API (the deprecated `generateContent`-based flow without the Interactions API).

---

## 5. SDK Request Interface for Image Generation

The Interactions API is the standard interface for new code in SDK 2.x (`client.interactions.create()`; `client.models.generate_content()` is labelled legacy) and is the surface used by the installed 2.34.0.

### Confirmed Python call (Interactions API — primary path for VLAS)

```python
from google import genai
import base64

client = genai.Client(api_key='YOUR_API_KEY')

interaction = client.interactions.create(
    model="gemini-nano-banana-2.1",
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

> **Source:** `https://aistudio.google.com/docs/image-generation` — Python editing examples pass `response_format` with `type: "image"`, `mime_type`, `aspect_ratio`, `image_size`; the basic text-to-image example calls `client.interactions.create()` without `response_format`  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

**Note on `response_format` usage:** The basic text-to-image example omits `response_format`; editing examples pass it to control `mime_type`, `aspect_ratio`, and `image_size`. `response_modalities` appears only in legacy `generate_content`-style request bodies shown for contrast in the same page; VLAS uses `client.interactions.create()` with `response_format`.

### `response_format` parameter fields

The `response_format` dict is passed at the top level of `client.interactions.create()`. Fields confirmed in the official examples:
- `"type"`: `"image"` for image output
- `"mime_type"`: `"image/jpeg"` or `"image/png"` (optional — PNG is the default when unset for transparent output)
- `"aspect_ratio"`: string such as `"4:3"`, `"16:9"`, `"1:1"`
- `"image_size"`: `"512"`, `"1K"`, `"2K"`, `"4K"` — exactly the 2.x `ImageResponseFormatParam.image_size` enum; `"8K"` is not a 2.x value
- `"background"`: `"transparent"` / `"opaque"` / `"auto"` (Nano Banana 3 only, `v1beta`)

> **Source:** `https://aistudio.google.com/docs/image-generation` — editing and native-alpha-transparency examples, "Features of Nano Banana"  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

### Image bytes location in response

```python
interaction.output_image.data   # base64-encoded string of the generated image
```

> **Source:** `https://aistudio.google.com/docs/image-generation` — Python examples  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

---

## 6. Request Body (REST format, for reference)

```json
{
  "model": "gemini-nano-banana-2.1",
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
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

The SDK handles the `Api-Revision` header internally — VLAS code does not need to set it.

---

## 7. Response Schema — Image Bytes Location

The Python SDK exposes:
```python
interaction.output_image.data   # base64-encoded bytes of the generated image
```

> **Source:** `https://aistudio.google.com/docs/image-generation` — Python examples  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15 (docs examples; live response shape remains live-API UNVERIFIED)

---

## 8. Supported Output MIME Types

| MIME Type | Support |
|---|---|
| `image/jpeg` | Supported on Nano Banana models — re-checked 2026-12-15 |
| `image/png` | Supported on Nano Banana models (default for transparent output) — re-checked 2026-12-15 |
| `image/webp` | Last verified: 2025-07-15 — stale; re-verification required (not documented as supported in fetched docs) |
| `image/svg+xml` | Layered SVG output on `gemini-nano-banana-3` only — re-checked 2026-12-15 |

> **Source:** `https://aistudio.google.com/docs/image-generation` — `response_format.mime_type` and layered-SVG sections  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

---

## 9. Supported Aspect Ratios and Resolutions

Standard aspect ratios are documented with per-ratio pixel dimension tables; the extended ratios `1:4`, `4:1`, `1:8`, `8:1` are supported by `gemini-nano-banana-3`, `gemini-nano-banana-2.1`, and `gemini-3.1-flash-image` only.

### Resolution tiers by `image_size`

| `image_size` | Availability |
|---|---|
| `512` | Valid 2.x `image_size` value |
| `1K` | All Nano Banana models |
| `2K` | All Nano Banana models |
| `4K` | All Nano Banana models |
| `8K` | Not a valid 2.x `image_size` value (SDK enum: `512`, `1K`, `2K`, `4K`) |

> **Source:** `https://aistudio.google.com/docs/image-generation` — "Features of Nano Banana" resolution bullets and aspect-ratio sections  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15  
> **Not re-checked:** the complete per-ratio pixel-dimension tables (1K rows for 4:3 1184x864, 4:5 896x1152, 5:4 1152x896, 9:16 768x1344, 16:9 1344x768, 21:9 1536x672 were seen; full tables were not captured) — Last verified: 2025-07-15 — stale; re-verification required.

---

## 10. Free Tier and Rate Limits

> ⚠️ **Image generation models do NOT have a free tier.** The pricing page shows "Not available" in the Free Tier column for every listed Nano Banana image model, and the rate-limits page shows "Not supported" for `gemini-nano-banana-3` on the Free tier.

| Model | Free Tier | Tier 1 (paid) | Tier 2 | Tier 3 |
|---|---|---|---|---|
| `gemini-nano-banana-3` | **Not supported** | 100 RPM / 500K TPM / 1,000 RPD | 1,000 RPM / 1M TPM / 15,000 RPD | 5,000 RPM / 10M TPM / Unlimited |

> **Source:** `https://aistudio.google.com/docs/rate-limits` — "Gemini Nano Banana 3 rate limits" section  
> **Source (free tier):** `https://aistudio.google.com/docs/pricing` — per-model Free Tier column  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

**Rate limits for other Nano Banana models:** Last verified: 2025-07-15 — stale; re-verification required. The fetched rate-limits sections did not include per-model interactive tables for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, or `gemini-3-pro-image`.

---

## 11. Pricing (Nano Banana Models)

**Pricing is token-based, not per-image.** Image output tokens are charged at a model-specific rate per 1M tokens; output images at a given resolution consume a fixed token count.

All figures below were re-checked on 2026-12-15 against `https://aistudio.google.com/docs/pricing` (per-model sections and pricing footnotes). Standard and Batch rates are listed where both were captured.

### Gemini Nano Banana 3 (`gemini-nano-banana-3`)

| Item | Standard | Batch |
|---|---|---|
| Input (text/image/video) | $1.50 / 1M tokens | $0.75 / 1M tokens |
| Output — text and thinking | $7.50 / 1M tokens | $3.75 / 1M tokens |
| Output — images | $30.00 / 1M tokens | $15.00 / 1M tokens |
| Per 1K image (1,120 tokens) | $0.0336 | $0.0168 |
| Per 2K image (1,680 tokens) | $0.0504 | $0.0252 |
| Per 4K image (3,780 tokens) | $0.113 | $0.0567 |
| Per 8K image (11,340 tokens) | $0.3402 | $0.1701 |

Layered SVG outputs share the standard text and image output token rates rather than a separate pricing tier.

### Gemini Nano Banana 2.1 (`gemini-nano-banana-2.1`)

| Item | Standard |
|---|---|
| Input (text/image/video) | $1.50 / 1M tokens |
| Output — text and thinking | $7.50 / 1M tokens |
| Output — images | $30.00 / 1M tokens |
| Per 1K / 2K / 4K image | $0.0336 / $0.0504 / $0.113 |

Batch rates captured for this model: input $0.75 / 1M; images $15.00 / 1M; per-image $0.0168 (1K), $0.0252 (2K), $0.0567 (4K).

### Gemini 3.1 Flash Image (`gemini-3.1-flash-image`)

| Item | Standard |
|---|---|
| Input (text/image) | $0.50 / 1M tokens |
| Output — text and thinking | $3.00 / 1M tokens |
| Output — images | $60.00 / 1M tokens |
| Per 0.5K image (747 tokens) | $0.045 |
| Per 1K / 2K / 4K image | $0.067 (1,120 tokens) / $0.101 (1,680 tokens) / $0.151 (2,520 tokens) |

### Gemini 3.1 Flash Lite Image (`gemini-3.1-flash-lite-image`)

| Item | Standard |
|---|---|
| Input (text/image/video) | $0.25 / 1M tokens |
| Output — text and thinking | $1.50 / 1M tokens |
| Output — images | $30.00 / 1M tokens |
| Per 1K image | $0.0336 |

### Gemini 3 Pro Image / Nano Banana Pro (`gemini-3-pro-image`)

| Item | Paid Tier (Standard) |
|---|---|
| Input (text/image) | $2.00 / 1M tokens — equivalent to $0.0011 per image input (560 tokens) |
| Output — text and thinking | $12.00 / 1M tokens |
| Output — images | $120.00 / 1M tokens |
| Per 1K/2K image (1,120 tokens) | $0.134 |
| Per 4K image (2,000 tokens) | $0.24 |
| Free tier | Not available |

### Gemini 2.5 Flash Image (`gemini-2.5-flash-image`, legacy)

Last verified: 2025-07-15 — stale; re-verification required. The model's pricing section was reached this session but its price rows were not captured, so no figures are reproduced here. The deprecation callout (shutdown March 15, 2027) was re-checked.

---

## 12. SDK vs Direct HTTPS Recommendation

**Use the Python SDK (`google-genai`).**

The SDK handles:
- Authentication (reads `GEMINI_API_KEY` from environment, or accepts `api_key` kwarg)
- The `Api-Revision: 2026-05-20` header (managed internally)
- Serialisation and error mapping
- Automatic routing to the correct API endpoint

**SDK version to use:** `google-genai>=2.34.0,<3` (VLAS runs 2.34.0)

**Canonical VLAS constructor and call:**

```python
from google import genai
import base64

# Explicitly pass the API key — no os.environ mutation, no TypeError fallback
client = genai.Client(api_key=config.api_key)

interaction = client.interactions.create(
    model="gemini-nano-banana-2.1",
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

> **Source (client constructor):** `https://pypi.org/project/google-genai/` — "Create a client" section (re-checked 2026-12-15)  
> **Source (interactions.create):** `https://aistudio.google.com/docs/image-generation` — Python examples (re-checked 2026-12-15)  
> **SDK surface:** installed 2.34.0 — `genai.Client(api_key=...)` constructs successfully; `client.interactions.create()` is the standard 2.x call  
> **Live behaviour:** attempted live 2026-12-15 — request shape accepted; blocked by Free Tier quota (HTTP 429). See taxonomy section (c)

---

## 13. Usage Restrictions for Educational Content

From the Google Generative AI [Prohibited Use Policy](https://policies.google.com/terms/generative-ai/use-policy):

- Educational content and illustrations are within the permitted use scope.
- All generated images include an invisible **SynthID watermark** (automatic; the docs state it cannot be disabled).
- Generated content must not infringe on others' rights, deceive, harass, or harm.

> **Source (SynthID):** `https://aistudio.google.com/docs/image-generation` — model selection section  
> **Verified (SynthID):** original research 2025-07-15; re-checked 2026-12-15  
> **Source (policy scope):** policy URL above  
> **Status (policy scope):** Last verified: 2025-07-15 — stale; re-verification required (policy page not re-fetched this session)

---

## Summary of UNVERIFIED / stale claims

| Claim | Status | Where to verify |
|---|---|---|
| RPM/TPM/RPD rate limits for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, `gemini-3-pro-image` at each tier | Last verified: 2025-07-15 — stale; re-verification required | `https://aistudio.google.com/docs/rate-limits` |
| Pricing for the legacy `gemini-2.5-flash-image` | Last verified: 2025-07-15 — stale; re-verification required | `https://aistudio.google.com/docs/pricing` |
| `image/webp` output support | Last verified: 2025-07-15 — stale; re-verification required | `https://aistudio.google.com/docs/image-generation` |
| Complete per-ratio pixel dimension tables at each `image_size` tier | Last verified: 2025-07-15 — stale; re-verification required (partial 1K rows seen) | `https://aistudio.google.com/docs/image-generation` |
| Env-var precedence between `GEMINI_API_KEY` and `GOOGLE_API_KEY` | Last verified: 2025-07-15 — stale; re-verification required | SDK README / SDK source |
| Prohibited Use Policy scope details | Last verified: 2025-07-15 — stale; re-verification required | `https://policies.google.com/terms/generative-ai/use-policy` |
| All API-shape claims against the live service | PARTIALLY VERIFIED 2026-12-15 — the 2.x request shape was accepted live; image output still pending on Free Tier quota | run the smoke test on a billing-enabled account |

---

## Live Verification Status

**Revision 8 — updated 2026-12-15 (google-genai SDK 2.x migration)**

| Field | Value |
|---|---|
| Default model | `gemini-nano-banana-2.1` (verified in the 2.x Interactions `Model` enum, 2026-12-15) |
| API surface | Gemini Developer API (`api_key` auth) |
| SDK | `google-genai>=2.34.0,<3` — installed 2.34.0 |
| Live verification | ATTEMPTED 2026-12-15 (SDK 2.34.0) — request shape accepted; image generation blocked by the account's Free Tier quota (HTTP 429, `limit: 0 requests per day on Free Tier`). Remains PENDING-with-error (KI-R8-1) until billing is enabled |
| Production readiness | NOT claimed while live verification is pending |

The default model `gemini-nano-banana-2.1` reached the live service on 2026-12-15 and the 2.x request shape was accepted; the account's Free Tier quota (0 requests/day for the model) blocked image generation. Treat end-to-end image-output claims as UNVERIFIED until a live smoke test passes on a billing-enabled account.

### Verification procedure

1. Set `GEMINI_API_KEY` in `.env` (project root)
2. Run: `py -3.11 tests/phase1/smoke_test_gemini_live.py`
3. Expected output: `illustration_smoke.png` saved to `tests/phase1/smoke_output/`
4. If the model is not found or the API returns an authentication/quota error, update `docs/phase1/model_comparison.md` with the actual model identifier confirmed in the error response or current API documentation.

The smoke script derives its configuration from `image_generation.config.get_config()` (Revision 8), so it exercises the same model allowlist, timeout, and key handling as the production path. `GEMINI_IMAGE_TOTAL_TIMEOUT_SECS` (default 240s) is the single env-var controlling the generation deadline; `VLAS_IMAGE_BUDGET_SECONDS` has been removed.
