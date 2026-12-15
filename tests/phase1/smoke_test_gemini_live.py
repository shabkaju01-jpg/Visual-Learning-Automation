"""
tests/phase1/smoke_test_gemini_live.py

Live API smoke test for the Gemini image generation provider.
NOT run in CI — requires a real GEMINI_API_KEY environment variable.

Usage:
    py -3.11 tests/phase1/smoke_test_gemini_live.py

The API key is never printed or exposed — only its presence and length are
reported. Skips with a clear message and exit code 0 if GEMINI_API_KEY is unset.
The returned bytes are validated through ImageValidationService.validate()
(the same production path used by ImageGenerationService), which also yields
the image dimensions. Output is saved to the configured smoke-test output
directory: tests/phase1/smoke_output/.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_WORKTREE = Path(__file__).resolve().parent.parent.parent
if str(_WORKTREE) not in sys.path:
    sys.path.insert(0, str(_WORKTREE))

SMOKE_OUTPUT_DIR = Path(__file__).resolve().parent / "smoke_output"

EDUCATIONAL_PROMPT = (
    "An educational infographic showing the layers of a modern web application: "
    "frontend, API gateway, backend services, and database. "
    "Clean, professional diagram style with labeled boxes and arrows."
)


def _google_genai_version() -> str:
    """Return the installed google-genai version, or a marker when absent."""
    try:
        from importlib.metadata import version
        reported = version("google-genai")
        if reported:
            return reported
    except Exception:
        pass
    try:
        from google import genai
        return str(getattr(genai, "__version__", "unknown"))
    except Exception:
        return "not installed"


def _pillow_version() -> str:
    """Return the installed Pillow version, or a marker when absent."""
    try:
        from importlib.metadata import version
        return version("pillow")
    except Exception:
        return "not installed"


def run_smoke_test():
    # Read GEMINI_API_KEY from environment; never print it or any substring of it
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("SKIP: GEMINI_API_KEY is not set in the environment.")
        print("      Set GEMINI_API_KEY to run the live smoke test.")
        sys.exit(0)

    print(f"Python version : {sys.version.split()[0]}")
    print(f"google-genai   : {_google_genai_version()}")
    print(f"Pillow         : {_pillow_version()}")
    print(f"GEMINI_API_KEY : set (length={len(api_key)}; value not printed)")
    print("Sending real request to Gemini API...")

    from image_generation.config import get_config
    from image_generation.providers.gemini import GeminiImageProvider
    from image_generation.validation import ImageValidationService
    from image_generation.exceptions import ImageGenerationError

    # Use the production configuration path so the live verification exercises
    # the configured model, size, ratio and timeouts (GEMINI_IMAGE_MODEL etc.),
    # with the same validation as ImageGenerationService performs at startup.
    config = get_config()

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

    print("Response status: image data received from provider")

    # Validate the returned bytes through the production validation service.
    # validate() performs magic-byte, minimum-size, full-decode and minimum-
    # dimension checks, and returns (width, height).
    try:
        width, height = ImageValidationService.validate(image_bytes)
    except Exception as exc:
        print(f"FAIL: Image validation failed: {exc}")
        print(f"      Received {len(image_bytes)} bytes, magic: {image_bytes[:8]!r}")
        sys.exit(1)

    # Save the output to the configured smoke-test output directory
    is_png = image_bytes[:4] == b"\x89PNG"
    ext = "png" if is_png else "jpg"
    SMOKE_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = SMOKE_OUTPUT_DIR / f"illustration_smoke.{ext}"
    out_path.write_bytes(image_bytes)

    print()
    print("=" * 60)
    print("SMOKE TEST: PASSED")
    print(f"  Model      : {config.model}")
    print(f"  Status     : success (image received, validated, saved)")
    print(f"  Dimensions : {width}x{height} pixels")
    print(f"  File size  : {out_path.stat().st_size:,} bytes")
    print(f"  Saved to   : {out_path}")
    print("=" * 60)
    sys.exit(0)


if __name__ == "__main__":
    run_smoke_test()
