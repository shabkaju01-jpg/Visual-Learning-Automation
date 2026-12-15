# Cost and Limitations — Gemini Image Generation

**Research revision:** 8 — Phase 1 Gemini integration; verification dates corrected  
**Original research:** 2025-07-15  
**Re-checked:** 2026-12-15 — for the claims marked re-checked below; all other claims carry `Last verified: 2025-07-15 — stale; re-verification required`  
**Sources:**  
- `https://aistudio.google.com/docs/pricing`  
- `https://aistudio.google.com/docs/rate-limits`  
- `https://aistudio.google.com/docs/available-regions`  

> Claims tagged **UNVERIFIED** could not be confirmed against the fetched official sources. Claims tagged **stale** were verified on 2025-07-15 only. Everything else was re-checked against the sources above on 2026-12-15.

---

## ⚠️ Critical: Image Generation Requires Paid Tier

**All Gemini image generation models (Nano Banana series) require a paid billing account.** The Free tier shows "Not available" for image generation on every Nano Banana model whose pricing section was fetched this session, and the rate-limits page shows "Not supported" for `gemini-nano-banana-3` on the Free tier.

| Scenario | Behavior |
|---|---|
| Valid API key, billing enabled (Tier 1+) | Full image generation available |
| Valid API key, billing NOT enabled (Free tier) | API returns billing/quota error — no images generated |
| No API key provided | No API call attempted — build proceeds without images |

> **Source:** `https://aistudio.google.com/docs/pricing` — Free Tier column of the Nano Banana model sections (`gemini-nano-banana-3`, `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, `gemini-3-pro-image`)  
> **Source:** `https://aistudio.google.com/docs/rate-limits` — "Gemini Nano Banana 3 rate limits" table, Free row: "Not supported"  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15 for the five models listed above.  
> **UNVERIFIED (stale):** Free tier status for the legacy `gemini-2.5-flash-image` (its pricing rows were not captured this session).

---

## Pricing Tiers

### Free Tier

| Feature | Value |
|---|---|
| Image generation | **Not available** |
| Rate limits for image models | Not supported |
| Data used to improve Google products | Yes (free tier overall) |
| Cost | $0 |

> **Source:** `https://aistudio.google.com/docs/pricing` — per-model tables ("Used to improve our products": Free Yes, Paid No)  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

### Paid Tier Qualification

| Usage tier | Prepay qualification | Postpay qualification | Billing tier cap |
|---|---|---|---|
| **Tier 1** | Set up billing and add at least $5 to Prepay balance | Link an active billing account | $250 |
| **Tier 2** | Add $100 total to Prepay balance (no waiting period) | Paid $100 + 3 days from first successful payment | $2,000 |
| **Tier 3** | Add $1,000 total to Prepay balance (no waiting period) | Paid $1,000 + 30 days from first successful payment | $20,000 – $100,000+ |

Tier 1 is the minimum tier for image generation. Upgrades from Free to Tier 1 typically take effect instantly; later tier upgrades usually reflect within 10 minutes.

> **Source:** `https://aistudio.google.com/docs/rate-limits` — "Usage tiers" and "How to upgrade to the next tier" sections  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

---

## Pricing (Per-Image Cost)

All figures in this section were re-checked on 2026-12-15 against `https://aistudio.google.com/docs/pricing` unless explicitly marked stale. Billing is token-based; output images consume a fixed token count per resolution tier.

### Gemini Nano Banana 3 (`gemini-nano-banana-3`) — re-checked

| Resolution | Output tokens | Standard cost/image | Batch cost/image |
|---|---|---|---|
| 1K (1024×1024) | 1,120 | $0.0336 | $0.0168 |
| 2K (2048×2048) | 1,680 | $0.0504 | $0.0252 |
| 4K (4096×4096) | 3,780 | $0.113 | $0.0567 |
| 8K (8192×8192) | 11,340 | $0.3402 | $0.1701 |

**Token rates (re-checked):** output image tokens $30.00 / 1M (Standard), $15.00 / 1M (Batch); input tokens $1.50 / 1M (Standard), $0.75 / 1M (Batch). Layered SVG outputs share the standard text and image output rates rather than a separate tier.

### Gemini Nano Banana 2.1 (`gemini-nano-banana-2.1`) — re-checked

| Resolution | Standard cost/image |
|---|---|
| 1K | $0.0336 |
| 2K | $0.0504 |
| 4K | $0.113 |

Token rates (Standard): input $1.50 / 1M; output images $30.00 / 1M. Batch rates captured: input $0.75 / 1M; output images $15.00 / 1M; per-image $0.0168 (1K), $0.0252 (2K), $0.0567 (4K).

### Gemini 3.1 Flash Image (`gemini-3.1-flash-image`) — re-checked

| Resolution | Output tokens | Standard cost/image |
|---|---|---|
| 0.5K (512px) | 747 | $0.045 |
| 1K | 1,120 | $0.067 |
| 2K | 1,680 | $0.101 |
| 4K | 2,520 | $0.151 |

Token rates (Standard): input $0.50 / 1M; output images $60.00 / 1M.

### Gemini 3.1 Flash Lite Image (`gemini-3.1-flash-lite-image`) — re-checked (1K row)

Token rates (Standard): input $0.25 / 1M; output images $30.00 / 1M; per-image $0.0336 at 1K. 2K/4K rows were not captured this session: Last verified: 2025-07-15 — stale; re-verification required.

### Gemini 3 Pro Image / Nano Banana Pro (`gemini-3-pro-image`) — re-checked

| Feature | Paid Tier (Standard) |
|---|---|
| Input (text/image) | $2.00 / 1M tokens (image input fixed at 560 tokens ≈ $0.0011 per image) |
| Output — text and thinking | $12.00 / 1M tokens |
| Output (images) | $120.00 / 1M tokens |
| 1K/2K image (1,120 output tokens) | **$0.134 per image** |
| 4K image (2,000 output tokens) | **$0.24 per image** |
| Free tier | Not available |

### Gemini 2.5 Flash Image (`gemini-2.5-flash-image`, legacy) — stale

Last verified: 2025-07-15 — stale; re-verification required. The model's pricing section was reached this session but its price rows were not captured, so no per-image figure is reproduced here. The model is deprecated and will be shut down on March 15, 2027 (re-checked 2026-12-15); VLAS excludes it from the allowlist.

---

## Rate Limits

### Gemini Nano Banana 3 (`gemini-nano-banana-3`) — re-checked

| Usage tier | RPM | TPM | RPD |
|---|---|---|---|
| **Free** | Not supported | Not supported | Not supported |
| **Tier 1** | 100 | 500,000 | 1,000 |
| **Tier 2** | 1,000 | 1,000,000 | 15,000 |
| **Tier 3** | 5,000 | 10,000,000 | Unlimited |

> **Source:** `https://aistudio.google.com/docs/rate-limits` — "Gemini Nano Banana 3 rate limits" section  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

The rate-limits page notes that Images per minute (IPM) is only calculated for models capable of generating images (Nano Banana) and is conceptually similar to TPM; image output tokens count toward the TPM limit.

### Other Nano Banana Models — Rate Limits

Last verified: 2025-07-15 — stale; re-verification required. The fetched rate-limits sections did not include per-model interactive tables for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, or `gemini-3-pro-image`; their Tier 1 RPM/TPM/RPD values remain UNVERIFIED.

### Spend-Based Rate Limits (All Models) — re-checked

In addition to RPM/TPM/RPD limits, the API enforces a rolling 10-minute spend limit:

| Usage tier | Spend rate limit (per 10 minutes) |
|---|---|
| **Free** | N/A |
| **Tier 1** | $10 |
| **Tier 2** | $200 |
| **Tier 3** | $200 |

Exceeding this returns `429 RESOURCE_EXHAUSTED`.

> **Source:** `https://aistudio.google.com/docs/rate-limits` — "Spend-based rate limits" section  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15

---

## Quota Implications for VLAS at 1K Resolution (Nano Banana 3, Tier 1)

Using the re-checked Tier 1 rate limits (100 RPM, 1,000 RPD):
- 1,000 RPD ÷ 1 image/request = **1,000 images per day maximum**
- 100 RPM = **1 image per 0.6 seconds** at peak
- For a typical VLAS build generating 3–8 educational illustrations per topic, this supports ~125–333 topic builds per day before hitting the daily quota

Cost per VLAS topic build, using the re-checked Nano Banana 3 Standard pricing:
- 5 illustrations × $0.0336 (1K output image) = **$0.168 per topic build**
- Input prompt cost (≈ 500 tokens per prompt × 5 prompts × $1.50 / 1M tokens) ≈ **$0.00375**
- **Total per build: ≈ $0.172**

> **Verified:** rate limits and per-image pricing re-checked 2026-12-15. These are catalog prices; actual spend is also bounded by the Tier 1 spend limit ($10 per rolling 10 minutes).

**Retry strategy:** The API returns `429 RESOURCE_EXHAUSTED` on rate limit. Implement exponential backoff starting at 1 second, capping at 60 seconds, with a maximum of 3 retries before raising a recoverable error. The Revision 8 service recalculates each retry's per-request timeout against the absolute monotonic deadline (`GEMINI_IMAGE_TOTAL_TIMEOUT_SECS`, default 240s) so no SDK call is issued after the deadline has passed.

---

## Regional Restrictions — re-checked

The Gemini API is available in the countries and territories listed on the official supported-regions page (fetched in full this session). The following are absent from that list:

- China (mainland)
- North Korea
- Iran
- Cuba
- Russia

For users in unsupported regions, the official alternative is the Gemini API on Google Cloud.

> **Source:** `https://aistudio.google.com/docs/available-regions` — full list fetched 2026-12-15  
> **Verified:** original research 2025-07-15; re-checked 2026-12-15 (list contents and the named exclusions). The "~180 countries" count remains approximate and was not recounted.

---

## Usage Restrictions Relevant to VLAS

1. **SynthID watermark:** All generated images include Google's invisible SynthID watermark; the docs state this cannot be disabled in any tier. The watermark is not visible to end users.  
   > **Verified:** original research 2025-07-15; re-checked 2026-12-15 (`https://aistudio.google.com/docs/image-generation`).

2. **Content policy:** Image generation must comply with Google's [Prohibited Use Policy](https://policies.google.com/terms/generative-ai/use-policy). Educational illustration generation is within the permitted scope.  
   > **Status:** Last verified: 2025-07-15 — stale; re-verification required (policy page not re-fetched this session).

3. **Free tier data use:** On the free tier, submitted content may be used to improve Google products; on paid tiers it is not ("Used to improve our products": Free Yes, Paid No).  
   > **Verified:** original research 2025-07-15; re-checked 2026-12-15 (pricing tables).

4. **No fake/mocked responses in production:** The design must never substitute a fake image for a failed API response without clearly marking it as a placeholder.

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

## Summary Table: Key Numbers and Their Verification Status

| Metric | Value | Status |
|---|---|---|
| Free tier image generation | Not available | Re-checked 2026-12-15 (five Nano Banana model pricing sections + NB3 rate-limits row) |
| Minimum paid tier to unlock | Tier 1 (billing set up + ≥ $5 Prepay, or linked active billing account) | Re-checked 2026-12-15 |
| Default model for VLAS | `gemini-nano-banana-2.1` (verified 2.x model enum; `gemini-nano-banana-3` absent from it) | Re-checked 2026-12-15 |
| Rate limit Tier 1 RPM (NB3) | 100 requests/minute | Re-checked 2026-12-15 |
| Rate limit Tier 1 RPD (NB3) | 1,000 requests/day | Re-checked 2026-12-15 |
| Spend cap Tier 1 (10-min window) | $10 | Re-checked 2026-12-15 |
| Billing cap Tier 1 | $250 | Re-checked 2026-12-15 |
| Supported regions | List on the official regions page; China, Russia, Iran, North Korea, Cuba absent | Re-checked 2026-12-15 (full list fetched) |
| Nano Banana 3 cost per 1K image | $0.0336 (Standard) / $0.0168 (Batch) | Re-checked 2026-12-15 |
| Nano Banana Pro cost per 1K/2K image | $0.134 | Re-checked 2026-12-15 |
| Nano Banana Pro cost per 4K image | $0.24 | Re-checked 2026-12-15 |
| Nano Banana 2.1 cost per 1K image | $0.0336 | Re-checked 2026-12-15 |
| Flash Image cost per 1K image | $0.067 | Re-checked 2026-12-15 |
| Flash Lite Image cost per 1K image | $0.0336 | Re-checked 2026-12-15 |
| Legacy `gemini-2.5-flash-image` pricing | Not reproduced | Stale — re-verification required (deprecated; shutdown 2027-03-15 re-checked) |
| Rate limits for non-NB3 image models | Not reproduced | Stale — re-verification required |
| SDK latest stable version | `google-genai` 3.9.0 overall on PyPI (2026-12-10); newest stable 2.x release 2.34.0; VLAS pins `>=2.34.0,<3` and runs 2.34.0 | Re-checked 2026-12-15 (PyPI JSON + installed package) |
| API endpoint | `POST https://generativelanguage.googleapis.com/v1beta/interactions` | Re-checked 2026-12-15 (REST examples) |
| Authentication | `x-goog-api-key` header or `api_key` kwarg to `genai.Client()` | Re-checked 2026-12-15 (docs REST examples + SDK README + installed 2.34.0) |
| Live API behaviour | Not exercised | PENDING (KI-R8-1) — production readiness not claimed |
