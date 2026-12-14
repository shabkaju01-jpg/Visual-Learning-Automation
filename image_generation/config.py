"""
image_generation/config.py

Reads environment variables at startup into a frozen dataclass.
The API key is never logged — any log line uses "[REDACTED]".
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from functools import lru_cache

logger = logging.getLogger(__name__)

_VALID_MODELS = {
    "gemini-nano-banana-3",
    "gemini-nano-banana-2.1",
    "gemini-3.1-flash-image",
    "gemini-3.1-flash-lite-image",
    "gemini-3-pro-image",
}
# gemini-2.5-flash-image is intentionally excluded: legacy model, see feasibility research §1.

_DEFAULT_MODEL = "gemini-nano-banana-3"
_DEFAULT_IMAGE_SIZE = "1K"
_DEFAULT_ASPECT_RATIO = "4:3"
_DEFAULT_MAX_RETRIES = 3
_DEFAULT_TIMEOUT_SECS = 90
_DEFAULT_TOTAL_TIMEOUT_SECS = 300
_DEFAULT_BUDGET_SECS = 240  # VLAS_IMAGE_BUDGET_SECONDS default

_VALID_SIZES = {"1K", "2K", "4K", "8K"}
_VALID_RATIOS = {
    "1:1", "4:3", "16:9", "3:2", "2:3", "3:4", "4:5", "5:4", "9:16", "21:9"
}


@dataclass(frozen=True)
class ImageGenerationConfig:
    api_key: str | None           # GEMINI_API_KEY; None if not set or empty
    model: str                    # GEMINI_IMAGE_MODEL
    image_size: str               # GEMINI_IMAGE_SIZE
    aspect_ratio: str             # GEMINI_IMAGE_ASPECT_RATIO
    max_retries: int              # GEMINI_IMAGE_MAX_RETRIES
    request_timeout_secs: int     # GEMINI_IMAGE_TIMEOUT_SECS
    total_timeout_secs: int       # GEMINI_IMAGE_TOTAL_TIMEOUT_SECS
    budget_secs: int = 240        # VLAS_IMAGE_BUDGET_SECONDS (alias for total_timeout)


def _load_config() -> ImageGenerationConfig:
    """Read environment variables and build a validated ImageGenerationConfig."""

    # API key — treat empty string as absent
    raw_key = os.environ.get("GEMINI_API_KEY", "").strip()
    api_key = raw_key if raw_key else None

    # Model
    model = os.environ.get("GEMINI_IMAGE_MODEL", _DEFAULT_MODEL).strip()
    if model not in _VALID_MODELS:
        logger.warning(
            "GEMINI_IMAGE_MODEL=%r is not a recognised model; "
            "resetting to default %r. Valid models: %s",
            model, _DEFAULT_MODEL, sorted(_VALID_MODELS),
        )
        model = _DEFAULT_MODEL

    # Image size
    image_size = os.environ.get("GEMINI_IMAGE_SIZE", _DEFAULT_IMAGE_SIZE).strip()
    if image_size not in _VALID_SIZES:
        logger.warning(
            "GEMINI_IMAGE_SIZE=%r is not a valid size; "
            "resetting to default %r. Valid sizes: %s",
            image_size, _DEFAULT_IMAGE_SIZE, sorted(_VALID_SIZES),
        )
        image_size = _DEFAULT_IMAGE_SIZE

    # Aspect ratio
    aspect_ratio = os.environ.get("GEMINI_IMAGE_ASPECT_RATIO", _DEFAULT_ASPECT_RATIO).strip()
    if aspect_ratio not in _VALID_RATIOS:
        logger.warning(
            "GEMINI_IMAGE_ASPECT_RATIO=%r is not a valid ratio; "
            "resetting to default %r. Valid ratios: %s",
            aspect_ratio, _DEFAULT_ASPECT_RATIO, sorted(_VALID_RATIOS),
        )
        aspect_ratio = _DEFAULT_ASPECT_RATIO

    # Integer fields — fall back to defaults silently on parse error
    try:
        max_retries = int(os.environ.get("GEMINI_IMAGE_MAX_RETRIES", _DEFAULT_MAX_RETRIES))
    except (ValueError, TypeError):
        max_retries = _DEFAULT_MAX_RETRIES

    try:
        request_timeout_secs = int(os.environ.get("GEMINI_IMAGE_TIMEOUT_SECS", _DEFAULT_TIMEOUT_SECS))
    except (ValueError, TypeError):
        request_timeout_secs = _DEFAULT_TIMEOUT_SECS

    try:
        total_timeout_secs = int(os.environ.get("GEMINI_IMAGE_TOTAL_TIMEOUT_SECS", _DEFAULT_TOTAL_TIMEOUT_SECS))
    except (ValueError, TypeError):
        total_timeout_secs = _DEFAULT_TOTAL_TIMEOUT_SECS

    try:
        budget_secs = int(os.environ.get("VLAS_IMAGE_BUDGET_SECONDS", _DEFAULT_BUDGET_SECS))
    except (ValueError, TypeError):
        budget_secs = _DEFAULT_BUDGET_SECS

    # Cross-validation: 8K size is only supported by gemini-nano-banana-3
    if image_size == "8K" and model != "gemini-nano-banana-3":
        logger.warning(
            "GEMINI_IMAGE_SIZE=8K is only supported by gemini-nano-banana-3; "
            "resetting image_size to '4K' (current model: %s)",
            model,
        )
        image_size = "4K"

    return ImageGenerationConfig(
        api_key=api_key,
        model=model,
        image_size=image_size,
        aspect_ratio=aspect_ratio,
        max_retries=max_retries,
        request_timeout_secs=request_timeout_secs,
        total_timeout_secs=total_timeout_secs,
        budget_secs=budget_secs,
    )


@lru_cache(maxsize=1)
def get_config() -> ImageGenerationConfig:
    """Return a cached ImageGenerationConfig loaded from environment variables."""
    return _load_config()
