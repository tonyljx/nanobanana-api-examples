#!/usr/bin/env python3
"""Minimal asynchronous submit + poll client for Nano Banana API.

Docs: https://nanobanana-api.com/docs
Uses only the Python 3 standard library.
Independent third-party API; not affiliated with Google.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Any

DEFAULT_BASE_URL = "https://nanobanana-api.com"
STATUS_PENDING = 0
STATUS_COMPLETED = 1
STATUS_FAILED = 2


def api_request(
    url: str,
    api_key: str,
    payload: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
    timeout: float = 30.0,
) -> dict[str, Any]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    }
    data = None
    method = "GET"
    if payload is not None:
        method = "POST"
        headers["Content-Type"] = "application/json"
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        data = json.dumps(payload).encode("utf-8")

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from {url}: {body}") from exc


def generate_image(
    *,
    prompt: str,
    api_key: str,
    base_url: str = DEFAULT_BASE_URL,
    model: str = "google/nano-banana",
    aspect_ratio: str = "1:1",
    input_image_urls: list[str] | None = None,
    resolution: str | None = None,
    idempotency_key: str | None = None,
    poll_interval: float = 2.0,
    max_wait: float = 180.0,
) -> dict[str, Any]:
    """Submit an image generation/editing job and poll until completion."""
    body: dict[str, Any] = {
        "prompt": prompt,
        "model": model,
        "aspectRatio": aspect_ratio,
    }
    if input_image_urls:
        body["inputImageUrls"] = input_image_urls
    if resolution:
        body["resolution"] = resolution

    base = base_url.rstrip("/")
    submitted = api_request(
        f"{base}/api/ai/image/generate",
        api_key=api_key,
        payload=body,
        idempotency_key=idempotency_key,
    )
    task_id = submitted.get("taskId")
    if not task_id:
        raise RuntimeError(f"Missing taskId in response: {submitted}")

    print(
        f"Submitted taskId={task_id} status={submitted.get('status')} "
        f"creditsUsed={submitted.get('creditsUsed')}",
        file=sys.stderr,
    )

    deadline = time.monotonic() + max_wait
    while time.monotonic() < deadline:
        snapshot = api_request(f"{base}/api/ai/tasks/{task_id}", api_key=api_key)
        status = snapshot.get("status")
        if status == STATUS_PENDING:
            time.sleep(poll_interval)
            continue
        if status == STATUS_COMPLETED:
            return snapshot
        if status == STATUS_FAILED:
            raise RuntimeError(
                f"Task {task_id} failed: "
                f"errorCode={snapshot.get('errorCode')} "
                f"errorMessage={snapshot.get('errorMessage')} "
                f"creditRefunded={snapshot.get('creditRefunded')}"
            )
        raise RuntimeError(f"Unexpected task status for {task_id}: {snapshot}")

    raise TimeoutError(f"Task {task_id} did not finish within {max_wait}s")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Submit a Nano Banana API image task and poll until completed."
    )
    parser.add_argument("--prompt", required=True, help="Text generation or editing prompt")
    parser.add_argument(
        "--model",
        default="google/nano-banana",
        help="Model ID (e.g. google/nano-banana, nano-banana-2, nano-banana-pro, gpt-image-2)",
    )
    parser.add_argument(
        "--aspect-ratio",
        default="1:1",
        help="Aspect ratio (e.g. auto, 1:1, 16:9, 9:16, 4:3, 3:4, 4:5)",
    )
    parser.add_argument(
        "--input-image",
        action="append",
        dest="input_images",
        help="Optional public reference image URL for image-to-image editing (repeatable)",
    )
    parser.add_argument("--resolution", help="Optional model-specific resolution (e.g. 1K, 2K, 4K)")
    parser.add_argument("--idempotency-key", help="Optional Idempotency-Key header (8-200 chars)")
    parser.add_argument("--poll-interval", type=float, default=2.0, help="Seconds between polls (default: 2)")
    parser.add_argument("--max-wait", type=float, default=180.0, help="Max wait seconds (default: 180)")
    args = parser.parse_args()

    api_key = os.environ.get("NANOBANANA_API_KEY", "").strip()
    if not api_key:
        print("Error: set NANOBANANA_API_KEY environment variable first.", file=sys.stderr)
        return 1

    base_url = os.environ.get("NANOBANANA_BASE_URL", DEFAULT_BASE_URL)
    result = generate_image(
        prompt=args.prompt,
        api_key=api_key,
        base_url=base_url,
        model=args.model,
        aspect_ratio=args.aspect_ratio,
        input_image_urls=args.input_images,
        resolution=args.resolution,
        idempotency_key=args.idempotency_key,
        poll_interval=args.poll_interval,
        max_wait=args.max_wait,
    )

    urls = result.get("outputImageUrls") or result.get("imageUrls") or []
    print(json.dumps({
        "taskId": result.get("id"),
        "status": result.get("status"),
        "creditsUsed": result.get("creditsUsed"),
        "completedAt": result.get("completedAt"),
        "outputImageUrls": urls,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
