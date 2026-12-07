# Nano Banana API Examples

Minimal, zero-dependency **cURL**, **Python**, and **JavaScript (Node.js)** code examples for [Nano Banana API](https://nanobanana-api.com) (`https://nanobanana-api.com`).

> **Disclaimer:** [Nano Banana API](https://nanobanana-api.com) is an independent third-party developer REST API for accessing Google's Nano Banana, Nano Banana 2, and Nano Banana Pro image generation and editing models. It is **not affiliated with, endorsed by, or officially connected to Google**.

## How the API Works

Nano Banana API uses an **asynchronous task + polling** REST protocol (not an OpenAI-compatible endpoint):

1. **Submit a job:** `POST /api/ai/image/generate` with a Bearer token (`Authorization: Bearer <API_KEY>`). Credits are pre-debited when the task is accepted and returned in `creditsUsed`.
2. **Receive a task ID:** `{ "taskId": "tsk_...", "status": 0, "creditsUsed": ... }`
3. **Poll task state:** `GET /api/ai/tasks/{taskId}` every **2 seconds** until `status` leaves `0`:
   - `0` — Pending (keep polling; a 30-second server-side grace window caches upstream lookups so 2s polling is safe)
   - `1` — Completed (read `outputImageUrls`)
   - `2` — Failed (read `errorCode` / `errorMessage`; confirmed failures refund credits automatically)

Full protocol reference: [nanobanana-api.com/docs](https://nanobanana-api.com/docs) · [Quickstart](https://nanobanana-api.com/docs/quickstart) · [Polling Guide](https://nanobanana-api.com/docs/guides/polling)

## Supported Image Models

| Model ID | Modes | Max Reference Images (`inputImageUrls`) | Prompt Cap | Resolutions |
|---|---|---|---|---|
| `google/nano-banana` | Text-to-image, image-to-image | 10 | 5,000 chars | Standard (1K) |
| `nano-banana-2` | Text-to-image, image-to-image | 14 | 20,000 chars | 1K / 2K / 4K |
| `nano-banana-pro` | Text-to-image, image-to-image | 8 | 10,000 chars | 1K / 2K / 4K |
| `gpt-image-2` | Text-to-image, image-to-image | 4 | 20,000 chars | Model-specific |

Adding `inputImageUrls` to the request switches `POST /api/ai/image/generate` from text-to-image generation to image-to-image editing on the same endpoint. Always read `creditsUsed` from the response as the authoritative debit for a call.

See live specs and per-model comparisons at [nanobanana-api.com/models](https://nanobanana-api.com/models).

## Prerequisites

1. Create an account and obtain a Bearer API key (note: API keys roll out via the API Keys dashboard; see [Authentication docs](https://nanobanana-api.com/docs/authentication)).
2. Copy `.env.example` or export your environment variable:

```bash
export NANOBANANA_API_KEY="your_api_key_here"
```

Never commit real API keys into source control.

## Repository Structure

```text
.
├── .env.example
├── curl/
│   ├── text_to_image.sh       # Submit + 2s polling loop (requires curl & jq)
│   └── image_to_image.sh      # Edit with inputImageUrls + polling
├── python/
│   └── generate_and_poll.py   # Python 3 standard library only (no pip install)
└── javascript/
    └── generate-and-poll.mjs  # Node.js 18+ native fetch (no npm install)
```

## Quick Usage

### cURL (Bash)

```bash
chmod +x curl/*.sh

# Text-to-image
./curl/text_to_image.sh "Minimalist ceramic coffee mug on warm linen, soft morning window light"

# Image-to-image editing
./curl/image_to_image.sh \
  "Keep the bottle shape, replace the background with matte ivory paper and add a soft studio shadow" \
  "https://example.com/product-01.jpg"
```

### Python 3 (stdlib only)

```bash
# Text-to-image
python3 python/generate_and_poll.py \
  --prompt "A premium skincare bottle on warm ivory paper, embossed serif label, soft editorial side light" \
  --model google/nano-banana \
  --aspect-ratio 4:5

# Image-to-image editing (pass --input-image one or more times)
python3 python/generate_and_poll.py \
  --prompt "Keep the product silhouette, change backdrop to warm limestone" \
  --model nano-banana-2 \
  --aspect-ratio 1:1 \
  --input-image "https://example.com/product-01.jpg"
```

### JavaScript / Node.js 18+ (native `fetch`)

```bash
# Text-to-image
node javascript/generate-and-poll.mjs \
  --prompt "Isometric developer desk illustration, crisp vector shading, clean white background" \
  --model nano-banana-2 \
  --aspect-ratio 16:9

# Image-to-image editing
node javascript/generate-and-poll.mjs \
  --prompt "Keep the mug, switch background to brushed dark oak" \
  --model google/nano-banana \
  --input-image "https://example.com/mug.jpg"
```

## Pay-As-You-Go Credit Packs

Snapshot of public plans at [nanobanana-api.com/pricing](https://nanobanana-api.com/pricing):

- **Free ($0):** Starter signup credits, image generation & editing, API key access
- **Lite ($13.90):** 2,500 credits, 3 concurrent requests
- **Pro ($44.90):** 10,000 credits (scalable up to 80,000), 10 concurrent requests, commercial license
- **Business ($529.90):** 160,000 credits, 50 concurrent requests, priority support & SLA

Check [nanobanana-api.com/pricing](https://nanobanana-api.com/pricing) for the latest rates before budgeting production workloads.

## License

MIT
