# Cost and Limitations — Gemini Image Generation

**Research revision:** 5 — ChatGPT review finding F-03  
**Verification date:** 2025-07-15  
**Sources:**  
- `https://aistudio.google.com/docs/pricing`  
- `https://aistudio.google.com/docs/rate-limits`  
- `https://aistudio.google.com/docs/available-regions`  

> **UNVERIFIED claims** are tagged explicitly. All other claims are confirmed from the sources above, accessed 2025-07-15.

---

## ⚠️ Critical: Image Generation Requires Paid Tier

**All Gemini image generation models (Nano Banana series) require a paid billing account.** The Free tier shows "Not supported" for image generation.

| Scenario | Behavior |
|---|---|
| Valid API key, billing enabled (Tier 1+) | Full image generation available |
| Valid API key, billing NOT enabled (Free tier) | API returns billing/quota error — no images generated |
| No API key provided | No API call attempted — build proceeds without images |

> **Source:** `https://aistudio.google.com/docs/rate-limits` — "Gemini Nano Banana 3 rate limits" table, Free row: "Not supported"  
> **Verified:** 2025-07-15 for `gemini-nano-banana-3`.  
> **UNVERIFIED:** Free tier status for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, `gemini-3-pro-image` (not individually listed in the fetched rate-limits section, but "Not available" appears in the pricing page for these models).

---

## Pricing Tiers

### Free Tier

| Feature | Value |
|---|---|
| Image generation | **Not available / Not supported** |
| Rate limits for image models | Not supported |
| Data used to improve Google products | Yes (for free tier overall) |
| Cost | $0 |

> **Source:** `https://aistudio.google.com/docs/pricing` — Free tier card and Nano Banana pricing rows  
> **Source:** `https://aistudio.google.com/docs/rate-limits` — Nano Banana 3 rate limits, Free row  
> **Verified:** 2025-07-15

---

### Paid Tier Qualification

| Usage tier | Prepay qualification | Postpay qualification | Billing tier cap |
|---|---|---|---|
| **Tier 1** | Add ≥ $5 to Prepay balance | Link active billing account | $250 |
| **Tier 2** | Add ≥ $100 total to Prepay | Paid $100 + 3 days | $2,000 |
| **Tier 3** | Add ≥ $1,000 total to Prepay | Paid $1,000 + 30 days | $20,000–$100,000+ |

Tier 1 is the minimum tier for image generation. Upgrades from Free to Tier 1 typically take effect instantly.

> **Source:** `https://aistudio.google.com/docs/rate-limits` — "Usage tiers" table  
> **Verified:** 2025-07-15

---

## Pricing (Per-Image Cost)

### Gemini Nano Banana 3 (`gemini-nano-banana-3`)

Billing is **token-based**. Output images consume a fixed number of tokens depending on resolution.

> **UNVERIFIED:** The per-token pricing for Nano Banana 3 output images was not found in the fetched portion of the pricing page during this session. The figures below are from prior research and are marked UNVERIFIED until re-confirmed directly from `https://aistudio.google.com/docs/pricing`.

| Resolution | Token estimate | Approx. Standard cost/image | Approx. Batch cost/image |
|---|---|---|---|
| 1K (1024×1024) | ~1,120 | UNVERIFIED (~$0.0336) | UNVERIFIED (~$0.0168) |
| 2K (2048×2048) | ~1,680 | UNVERIFIED (~$0.0504) | UNVERIFIED (~$0.0252) |
| 4K (4096×4096) | ~3,780 | UNVERIFIED (~$0.113) | UNVERIFIED (~$0.0567) |
| 8K (8192×8192) | ~11,340 | UNVERIFIED (~$0.3402) | UNVERIFIED (~$0.1701) |

**Token rates (UNVERIFIED):**
- Output image tokens: ~$30.00/1M (Standard) — UNVERIFIED
- Input tokens: ~$1.50/1M — UNVERIFIED

---

### Gemini 3 Pro Image / Nano Banana Pro (`gemini-3-pro-image`)

> **Source:** `https://aistudio.google.com/docs/pricing` — "Gemini 3 Pro Image (Nano Banana Pro) 🍌" section  
> **Verified:** 2025-07-15

| Feature | Paid Tier (Standard) |
|---|---|
| Input (text/image) | $2.00/1M tokens (~$0.0011 per image input at 560 tokens) |
| Output (images) | $120.00/1M tokens |
| 1K/2K image (1,120 output tokens) | **$0.134 per image** |
| 4K image (2,000 output tokens) | **$0.24 per image** |
| Free tier | Not available |

---

### Other Nano Banana Models

> **UNVERIFIED:** Per-image pricing for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image` was not confirmed in the fetched pricing page content. The table below retains prior research figures as UNVERIFIED.

| Model | Resolution | Approx. Standard cost/image | Source status |
|---|---|---|---|
| `gemini-nano-banana-2.1` | 1K | ~$0.0336 | UNVERIFIED |
| `gemini-nano-banana-2.1` | 4K | ~$0.113 | UNVERIFIED |
| `gemini-3.1-flash-image` | 1K | ~$0.067 | UNVERIFIED |
| `gemini-3.1-flash-image` | 4K | ~$0.151 | UNVERIFIED |
| `gemini-3.1-flash-lite-image` | 1K | ~$0.0336 | UNVERIFIED |
| `gemini-2.5-flash-image` (legacy) | 1K | ~$0.039 | UNVERIFIED |

---

## Rate Limits

### Gemini Nano Banana 3 (`gemini-nano-banana-3`) — Confirmed

| Usage tier | RPM | TPM | RPD |
|---|---|---|---|
| **Free** | Not supported | Not supported | Not supported |
| **Tier 1** | 100 | 500,000 | 1,000 |
| **Tier 2** | 1,000 | 1,000,000 | 15,000 |
| **Tier 3** | 5,000 | 10,000,000 | Unlimited |

> **Source:** `https://aistudio.google.com/docs/rate-limits` — "Gemini Nano Banana 3 rate limits" section  
> **Verified:** 2025-07-15

The rate-limits page notes: *"Images per minute (IPM) is only calculated for models capable of generating images (Nano Banana)"* — the actual unit tracked is TPM (tokens per minute), where image output tokens count toward the TPM limit.

### Other Nano Banana Models — Rate Limits

> **UNVERIFIED:** The rate-limits page does not list separate sections for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, or `gemini-3-pro-image` in the content fetched during this session. Their Tier 1 RPM/TPM/RPD values are UNVERIFIED.

---

### Spend-Based Rate Limits (All Models)

In addition to RPM/TPM/RPD limits, the API enforces a rolling 10-minute spend limit:

| Usage tier | Spend rate limit (per 10 minutes) |
|---|---|
| **Free** | N/A |
| **Tier 1** | $10 |
| **Tier 2** | $200 |
| **Tier 3** | $200 |

Exceeding this returns `429 RESOURCE_EXHAUSTED`.

> **Source:** `https://aistudio.google.com/docs/rate-limits` — "Spend-based rate limits" section  
> **Verified:** 2025-07-15

---

## Quota Implications for VLAS at 1K Resolution (Nano Banana 3, Tier 1)

Using the confirmed Tier 1 rate limits (100 RPM, 1,000 RPD):
- 1,000 RPD ÷ 1 image/request = **1,000 images per day maximum**
- 100 RPM = **1 image per 0.6 seconds** at peak
- For a typical VLAS build generating 3–8 educational illustrations per topic, this supports ~125–333 topic builds per day before hitting the daily quota

> **Source (rate limits used):** Verified  
> **Source (per-image cost estimates):** UNVERIFIED  
> The cost per VLAS topic build estimates below use UNVERIFIED pricing:
> - 5 illustrations × ~$0.0336 (UNVERIFIED) = ~$0.168 per topic build (UNVERIFIED)
> - Input prompt cost (≈ 500 tokens per prompt × 5): ~$0.00375 (UNVERIFIED)
> - **Total per build: ≈ $0.172 (UNVERIFIED)**

**Retry strategy:** The API returns `429 RESOURCE_EXHAUSTED` on rate limit. Implement exponential backoff starting at 1 second, capping at 60 seconds, with a maximum of 3 retries before raising a recoverable error.

---

## Regional Restrictions

The Gemini API is available in 180+ countries. It is **not** available in:
- China (mainland)
- North Korea
- Iran
- Cuba
- Russia
- Other countries not in the official supported regions list

For users in unsupported regions, the official alternative is Vertex AI on Google Cloud.

> **Source:** `https://aistudio.google.com/docs/available-regions`  
> **Verified (page exists and confirms unavailability in those regions):** 2025-07-15  
> **UNVERIFIED:** Complete list of 180+ supported countries — the full list page was not fetched in this session.

---

## Usage Restrictions Relevant to VLAS

1. **SynthID watermark:** All generated images are automatically watermarked with Google's invisible SynthID. This cannot be disabled in any tier. The watermark is not visible to end users.

2. **Content policy:** Image generation must comply with Google's [Prohibited Use Policy](https://policies.google.com/terms/generative-ai/use-policy). Educational illustration generation is well within the permitted scope.

3. **Free tier data use:** On the free tier, submitted content (prompts and images) may be used to improve Google products. On paid tiers, content is **not** used to improve products.

4. **No fake/mocked responses in production:** The design must never substitute a fake image for a failed API response without clearly marking it as a placeholder.

> **Source (SynthID):** `https://aistudio.google.com/docs/image-generation` — "All generated images include a SynthID watermark" statement  
> **Verified:** 2025-07-15  
> **Source (data use):** `https://aistudio.google.com/docs/pricing` — "Used to improve our products" row in pricing tables  
> **Verified:** 2025-07-15

---

## Free-Tier Degraded-Mode Design

Since image generation is unavailable on the free tier, VLAS implements a graceful degraded mode:

### With a valid API key but free-tier account (no billing)

The API returns a billing-related error. VLAS:
1. Catches the error (detected by billing keywords in message + HTTP 401/403/429)
2. Logs: `"Image generation not available: Gemini API requires a paid tier"`
3. Continues the build without images
4. Records all images as `status: "skipped"`, `reason: "api_billing_required"` in the manifest
5. Sets `image_generation_mode: "skipped"` and `image_generation_reason: "api_billing_required"` in the response

### With no API key set

1. Skips all image generation API calls entirely (no network request)
2. Logs: `"Image generation disabled: GEMINI_API_KEY environment variable is not set"`
3. All image entries: `status: "skipped"`, `reason: "no_api_key"`

### With a valid paid-tier key

Normal operation: generate images, store to disk, embed in HTML.

---

## Summary Table: Key Confirmed Numbers

| Metric | Value | Source status |
|---|---|---|
| Free tier image generation | ❌ Not available | Verified |
| Minimum paid tier to unlock | Tier 1 ($5 Prepay or link billing account) | Verified |
| Default model for VLAS | `gemini-nano-banana-3` | Verified (model exists and is current) |
| Rate limit Tier 1 RPM (NB3) | 100 requests/minute | Verified |
| Rate limit Tier 1 RPD (NB3) | 1,000 requests/day | Verified |
| Spend cap Tier 1 (10-min window) | $10 | Verified |
| Billing cap Tier 1 | $250 | Verified |
| Supported regions | 180+ countries | Verified (page confirms; full list UNVERIFIED) |
| Nano Banana Pro cost per 1K/2K image | $0.134 | Verified |
| Nano Banana Pro cost per 4K image | $0.24 | Verified |
| Nano Banana 3 cost per 1K image | UNVERIFIED (~$0.034) | UNVERIFIED |
| SDK latest stable version | `google-genai` 3.9.0 | Verified (PyPI JSON) |
| API endpoint | `POST https://generativelanguage.googleapis.com/v1beta/interactions` | Verified |
| Authentication | `x-goog-api-key` header or `api_key` kwarg to `genai.Client()` | Verified |
