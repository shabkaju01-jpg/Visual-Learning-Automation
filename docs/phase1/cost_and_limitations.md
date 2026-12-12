# Cost and Limitations — Gemini Image Generation

**Researched:** 2025-07  
**Sources:** https://aistudio.google.com/docs/pricing, https://aistudio.google.com/docs/rate-limits, https://aistudio.google.com/docs/available-regions

---

## ⚠️ Critical: Image Generation Requires Paid Tier

**All Gemini image generation models (Nano Banana series) require a paid billing account.** The Free tier shows "Not supported" for every image generation model.

This is the most important design constraint for VLAS:

| Scenario | Behavior |
|---|---|
| Valid API key, billing enabled (Tier 1+) | Full image generation available |
| Valid API key, billing NOT enabled (Free tier) | API returns `429` or permission error — no images generated |
| No API key provided | No API call attempted |

The design must handle both "key present but free tier" and "no key" scenarios gracefully without crashing or producing misleading output.

---

## Pricing Tiers

### Free Tier

| Feature | Value |
|---|---|
| Image generation | **Not available** |
| Rate limits (RPM/RPD) | Not supported for image models |
| Data used to improve Google products | Yes |
| Cost | $0 |

The free tier supports some text-only models (e.g., Gemini 4 Hydrogen), but zero image generation models as of this research date.

> Source: https://aistudio.google.com/docs/pricing

---

### Paid Tier (Tier 1) — Qualification

To reach Tier 1 (the minimum for image generation):
- **Prepay:** Add at least $5 to a Prepay balance in Google AI Studio
- **Postpay:** Link an active Google Cloud billing account

Tier 1 billing cap: $250 per billing period.

> Source: https://aistudio.google.com/docs/rate-limits (Usage tiers section)

---

### Per-Image Cost (Nano Banana 3, Standard tier)

Billing is **token-based**, not per-image. Output images consume a fixed number of tokens depending on resolution.

| Resolution | Pixel dimensions (1:1) | Output tokens | Standard cost/image | Batch cost/image |
|---|---|---|---|---|
| 1K | 1024 × 1024 | 1,120 | $0.0336 | $0.0168 |
| 2K | 2048 × 2048 | 1,680 | $0.0504 | $0.0252 |
| 4K | 4096 × 4096 | 3,780 | $0.113 | $0.0567 |
| 8K | 8192 × 8192 | 11,340 | $0.3402 | $0.1701 |

Output image tokens are priced at **$30.00 per 1M tokens** (Standard) and **$15.00 per 1M tokens** (Batch).

Input tokens (text prompt + any input images) are priced at **$1.50 per 1M tokens**.

> Source: https://aistudio.google.com/docs/pricing (Gemini Nano Banana 3 section)

---

### Per-Image Cost — Other Models

| Model | Resolution | Standard cost/image |
|---|---|---|
| `gemini-nano-banana-2.1` | 1K | $0.0336 |
| `gemini-nano-banana-2.1` | 2K | $0.0504 |
| `gemini-nano-banana-2.1` | 4K | $0.113 |
| `gemini-3.1-flash-image` | 0.5K | $0.045 |
| `gemini-3.1-flash-image` | 1K | $0.067 |
| `gemini-3.1-flash-image` | 2K | $0.101 |
| `gemini-3.1-flash-image` | 4K | $0.151 |
| `gemini-3.1-flash-lite-image` | 1K | $0.0336 |
| `gemini-3-pro-image` | 2K | $0.134 |
| `gemini-3-pro-image` | 4K | $0.240 |
| `gemini-2.5-flash-image` (legacy) | 1K | $0.039 |

> Source: https://aistudio.google.com/docs/pricing

---

## Rate Limits

### Gemini Nano Banana 3 (`gemini-nano-banana-3`)

| Usage tier | RPM | TPM | RPD |
|---|---|---|---|
| **Free** | Not supported | Not supported | Not supported |
| **Tier 1** | 100 | 500,000 | 1,000 |
| **Tier 2** | 1,000 | 1,000,000 | 15,000 |
| **Tier 3** | 5,000 | 10,000,000 | Unlimited |

> Source: https://aistudio.google.com/docs/rate-limits (Gemini Nano Banana 3 rate limits section)

The rate limits page notes: *"Images per minute (IPM) is only calculated for models capable of generating images (Nano Banana)"* — the actual unit tracked is TPM (tokens per minute), where image output tokens count toward the TPM limit.

### Spend-Based Rate Limits (Tier 1)

The API also enforces a rolling 10-minute spend limit to prevent unexpected charges:
- Tier 1: $10 per 10-minute rolling window

Exceeding this returns `429 RESOURCE_EXHAUSTED`.

> Source: https://aistudio.google.com/docs/rate-limits (Spend-based rate limits section)

---

## Quota Management

**Implications for VLAS at 1K resolution (Tier 1):**
- 1,000 RPD ÷ 1 image/request = **1,000 images per day maximum**
- 100 RPM = **1 image per 0.6 seconds** at peak
- For a typical VLAS build generating 3–8 educational illustrations per topic, this supports ~125–333 topic builds per day before hitting the daily quota

**Cost per VLAS topic build (1K resolution, 5 illustrations):**
- 5 × $0.0336 = **$0.168 per topic build**
- Input prompt cost (≈ 500 tokens per prompt × 5 = 2,500 tokens): $0.00375
- **Total per build: ≈ $0.172**

At 100 builds/day: **~$17.20/day** — well within the Tier 1 $250 billing cap.

**Retry strategy:** The API returns `429 RESOURCE_EXHAUSTED` on rate limit. Implement exponential backoff starting at 1 second, capping at 60 seconds, with a maximum of 3 retries before raising a recoverable error.

---

## Regional Restrictions

The Gemini API is available in **180+ countries** including all major markets. The API is NOT available in:
- China (mainland)
- North Korea
- Iran
- Cuba
- Russia
- Other countries not listed in the official supported regions

For users in unsupported regions, calls will fail with a geographic restriction error. The official alternative for restricted regions is Vertex AI on Google Cloud.

> Source: https://aistudio.google.com/docs/available-regions

---

## Usage Restrictions Relevant to VLAS

1. **SynthID watermark:** All generated images are automatically watermarked with Google's invisible SynthID. This cannot be disabled and applies in all tiers. The watermark is not visible to end users but is detectable with Google's tooling.

2. **Content policy:** Image generation must comply with Google's [Prohibited Use Policy](https://policies.google.com/terms/generative-ai/use-policy). Educational illustration generation is well within the permitted scope.

3. **Free tier data use:** On the free tier, submitted content (prompts and images) may be used to improve Google products. On paid tiers, content is **not** used to improve products.

4. **No fake/mocked responses in production:** The design must never substitute a fake image for a failed API response without clearly marking it as a placeholder. If generation fails, the manifest records the failure and the HTML can include a "image pending" placeholder.

---

## Free-Tier Degraded-Mode Design

Since image generation is unavailable on the free tier, VLAS must implement a graceful degraded mode:

### With a valid API key but free-tier account (no billing)

The API will return an error (likely `429` or a permissions error). VLAS should:
1. Catch the error
2. Log: *"Image generation not available: Gemini API requires a paid tier. Set up billing at https://aistudio.google.com/api-keys"*
3. Continue the build without images
4. Record each image generation attempt as `status: "skipped"` in the build manifest with reason `"api_billing_required"`
5. Include a visible placeholder in the HTML output: `<figure class="image-placeholder"><p>Educational illustration: [prompt text]</p><small>Image generation requires a paid Gemini API key.</small></figure>`
6. **Never report the build as fully successful** when images were skipped — build status should be `"degraded"`

### With no API key set

1. Skip all image generation API calls entirely (no network request)
2. Log: *"Image generation disabled: GEMINI_API_KEY environment variable is not set."*
3. All image entries in the manifest: `status: "skipped"`, reason `"no_api_key"`
4. HTML uses same placeholder pattern as above but with message: *"Set GEMINI_API_KEY to enable automatic image generation."*
5. Build status: `"degraded"` (not an error)

### With a valid paid-tier key

Normal operation: generate images, store to disk, embed in HTML. Build status: `"complete"` only when all required artifacts are present.

---

## Summary Table: Key Numbers

| Metric | Value |
|---|---|
| Free tier image generation | ❌ Not available |
| Minimum paid tier to unlock | Tier 1 (add $5 to Prepay or link billing account) |
| Default model for VLAS | `gemini-nano-banana-3` |
| Cost per 1K image (Standard) | $0.0336 |
| Rate limit Tier 1 RPM | 100 requests/minute |
| Rate limit Tier 1 RPD | 1,000 requests/day |
| Spend cap Tier 1 (10-min window) | $10 |
| Billing cap Tier 1 | $250 |
| Supported regions | 180+ countries (not China, North Korea, Iran, Cuba, Russia) |
| API endpoint | `POST https://generativelanguage.googleapis.com/v1beta/interactions` |
| Authentication | `x-goog-api-key` header |
