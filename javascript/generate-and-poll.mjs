#!/usr/bin/env node
/**
 * Minimal asynchronous submit + poll client for Nano Banana API.
 * Docs: https://nanobanana-api.com/docs
 * Requires Node.js 18+ (built-in fetch). Zero external dependencies.
 * Independent third-party API; not affiliated with Google.
 */

const DEFAULT_BASE_URL = "https://nanobanana-api.com";
const STATUS_PENDING = 0;
const STATUS_COMPLETED = 1;
const STATUS_FAILED = 2;

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * Submit an image generation or editing job and poll GET /api/ai/tasks/{taskId}.
 *
 * @param {object} options
 * @param {string} options.prompt
 * @param {string} options.apiKey
 * @param {string} [options.baseUrl]
 * @param {string} [options.model]
 * @param {string} [options.aspectRatio]
 * @param {string[]} [options.inputImageUrls]
 * @param {string} [options.resolution]
 * @param {string} [options.idempotencyKey]
 * @param {number} [options.pollIntervalMs]
 * @param {number} [options.maxWaitMs]
 */
export async function generateImage({
  prompt,
  apiKey,
  baseUrl = DEFAULT_BASE_URL,
  model = "google/nano-banana",
  aspectRatio = "1:1",
  inputImageUrls,
  resolution,
  idempotencyKey,
  pollIntervalMs = 2000,
  maxWaitMs = 180_000,
}) {
  const base = baseUrl.replace(/\/+$/, "");
  const body = { prompt, model, aspectRatio };
  if (inputImageUrls?.length) body.inputImageUrls = inputImageUrls;
  if (resolution) body.resolution = resolution;

  const headers = {
    Authorization: `Bearer ${apiKey}`,
    "Content-Type": "application/json",
    Accept: "application/json",
  };
  if (idempotencyKey) headers["Idempotency-Key"] = idempotencyKey;

  const submitRes = await fetch(`${base}/api/ai/image/generate`, {
    method: "POST",
    headers,
    body: JSON.stringify(body),
  });
  if (!submitRes.ok) {
    throw new Error(`Submit HTTP ${submitRes.status}: ${await submitRes.text()}`);
  }

  const submitted = await submitRes.json();
  const taskId = submitted.taskId;
  if (!taskId) {
    throw new Error(`Missing taskId in response: ${JSON.stringify(submitted)}`);
  }

  console.error(
    `Submitted taskId=${taskId} status=${submitted.status} creditsUsed=${submitted.creditsUsed}`
  );

  const deadline = Date.now() + maxWaitMs;
  while (Date.now() < deadline) {
    const pollRes = await fetch(`${base}/api/ai/tasks/${encodeURIComponent(taskId)}`, {
      headers: {
        Authorization: `Bearer ${apiKey}`,
        Accept: "application/json",
      },
    });
    if (!pollRes.ok) {
      throw new Error(`Poll HTTP ${pollRes.status}: ${await pollRes.text()}`);
    }

    const snapshot = await pollRes.json();
    if (snapshot.status === STATUS_PENDING) {
      await sleep(pollIntervalMs);
      continue;
    }
    if (snapshot.status === STATUS_COMPLETED) {
      return snapshot;
    }
    if (snapshot.status === STATUS_FAILED) {
      throw new Error(
        `Task ${taskId} failed: ${snapshot.errorCode ?? "unknown"} - ${
          snapshot.errorMessage ?? "no message"
        } (creditRefunded=${snapshot.creditRefunded})`
      );
    }
    throw new Error(`Unexpected status for ${taskId}: ${JSON.stringify(snapshot)}`);
  }

  throw new Error(`Timed out after ${maxWaitMs}ms waiting for task ${taskId}`);
}

function parseArgs(argv) {
  const opts = { inputImageUrls: [] };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--prompt") opts.prompt = argv[++i];
    else if (arg === "--model") opts.model = argv[++i];
    else if (arg === "--aspect-ratio") opts.aspectRatio = argv[++i];
    else if (arg === "--resolution") opts.resolution = argv[++i];
    else if (arg === "--input-image") opts.inputImageUrls.push(argv[++i]);
    else if (arg === "--idempotency-key") opts.idempotencyKey = argv[++i];
  }
  return opts;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const apiKey = (process.env.NANOBANANA_API_KEY || "").trim();
  const opts = parseArgs(process.argv.slice(2));
  if (!apiKey) {
    console.error("Error: set NANOBANANA_API_KEY environment variable first.");
    process.exit(1);
  }
  if (!opts.prompt) {
    console.error(
      "Usage: node javascript/generate-and-poll.mjs --prompt \"...\" [--model google/nano-banana] [--aspect-ratio 1:1] [--input-image https://example.com/img.jpg]"
    );
    process.exit(1);
  }

  const result = await generateImage({
    ...opts,
    apiKey,
    baseUrl: process.env.NANOBANANA_BASE_URL || DEFAULT_BASE_URL,
  });

  console.log(
    JSON.stringify(
      {
        taskId: result.id,
        status: result.status,
        creditsUsed: result.creditsUsed,
        completedAt: result.completedAt,
        outputImageUrls: result.outputImageUrls ?? result.imageUrls ?? [],
      },
      null,
      2
    )
  );
}
