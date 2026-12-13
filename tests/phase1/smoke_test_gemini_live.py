"""
tests/phase1/smoke_test_gemini_live.py

Live API smoke test for the Gemini image generation provider.
NOT run in CI — requires a real GEMINI_API_KEY environment variable.

Usage:
    GEMINI_API_KEY=your-key py -3.11 tests/phase1/smoke_test_gemini_live.py

Skips with a clear message if GEMINI_API_KEY is unset.
Saves output to: tests/phase1/smoke_output/illustration_smoke.png
Prints pass/fail with image dimensions.
"""
from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

_WORKTREE = Path(__file__).resolve().parent.parent.parent
if str(_WORKTREE) not in sys.path:
    sys.path.insert(0, str(_WORKTREE))

SMOKE_OUTPUT_DIR = Path(__file__).resolve().parent / "smoke_output"
SMOKE_OUTPUT_FILE = SMOKE_OUTPUT_DIR / "illustration_smoke.png"

EDUCATIONAL_PROMPT = (
    "An educational infographic showing the layers of a modern web application: "
    "frontend, API gateway, backend services, and database. "
    "Clean, professional diagram style with labeled boxes and arrows."
)


def _extract_png_dimensions(data: bytes):
    """Return (width, height) from PNG bytes, or None."""
    if len(data) < 24:
        return None
    try:
        width = struct.unpack_from(">I", data, 16)[0]
        height = struct.unpack_from(">I", data, 20)[0]
        return width, height
    except Exception:
        return None


def _extract_jpeg_dimensions(data: bytes):
    """Return (width, height) from JPEG bytes, or None."""
    SOF_MARKERS = {0xC0, 0xC2}
    i = 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            return None
        marker = data[i + 1]
        if marker in SOF_MARKERS:
            if i + 9 > len(data):
                return None
            height = struct.unpack_from(">H", data, i + 5)[0]
            width = struct.unpack_from(">H", data, i + 7)[0]
            return width, height
        if i + 4 > len(data):
            return None
        seg_len = struct.unpack_from(">H", data, i + 2)[0]
        i += 2 + seg_len
    return None


def run_smoke_test():
    # Read GEMINI_API_KEY from environment
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("SKIP: GEMINI_API_KEY is not set in the environment.")
        print("      Set GEMINI_API_KEY to run the live smoke test.")
        sys.exit(0)

    print(f"GEMINI_API_KEY is set (length={len(api_key)})")
    print(f"Sending real request to Gemini API...")

    from image_generation.config import ImageGenerationConfig
    from image_generation.providers.gemini import GeminiImageProvider
    from image_generation.validation import ImageValidationService
    from image_generation.exceptions import ImageGenerationError

    config = ImageGenerationConfig(
        api_key=api_key,
        model="gemini-nano-banana-3",
        image_size="1K",
        aspect_ratio="4:3",
        max_retries=1,
        request_timeout_secs=120,
        total_timeout_secs=300,
    )

    try:
        provider = GeminiImageProvider(config)
    except Exception as exc:
        print(f"FAIL: Could not construct GeminiImageProvider: {exc}")
        sys.exit(1)

    try:
        image_bytes = provider.generate(EDUCATIONAL_PROMPT, 1)
    except ImageGenerationError as exc:
        print(f"FAIL: GeminiImageProvider.generate() raised {type(exc).__name__}: {exc}")
        sys.exit(1)
    except Exception as exc:
        print(f"FAIL: Unexpected exception from generate(): {type(exc).__name__}: {exc}")
        sys.exit(1)

    # Validate the returned bytes
    try:
        ImageValidationService.validate(image_bytes)
    except Exception as exc:
        print(f"FAIL: Image validation failed: {exc}")
        print(f"      Received {len(image_bytes)} bytes, magic: {image_bytes[:8]!r}")
        sys.exit(1)

    # Determine format and extract dimensions
    is_png = image_bytes[:4] == b"\x89PNG"
    is_jpeg = image_bytes[:3] == b"\xff\xd8\xff"
    fmt = "PNG" if is_png else "JPEG" if is_jpeg else "UNKNOWN"
    dims = _extract_png_dimensions(image_bytes) if is_png else _extract_jpeg_dimensions(image_bytes)

    # Save the output
    SMOKE_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ext = "png" if is_png else "jpg"
    out_path = SMOKE_OUTPUT_DIR / f"illustration_smoke.{ext}"
    out_path.write_bytes(image_bytes)

    # Also write to the canonical PNG path regardless of format
    if not is_png:
        SMOKE_OUTPUT_FILE.write_bytes(image_bytes)

    print()
    print("=" * 60)
    print("SMOKE TEST: PASSED")
    print(f"  Format   : {fmt}")
    print(f"  Size     : {len(image_bytes):,} bytes")
    if dims:
        print(f"  Dimensions: {dims[0]}×{dims[1]} pixels")
    else:
        print("  Dimensions: could not extract")
    print(f"  Saved to : {out_path}")
    print("=" * 60)
    sys.exit(0)


if __name__ == "__main__":
    run_smoke_test()
