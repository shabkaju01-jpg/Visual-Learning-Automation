"""
image_generation/providers/null_provider.py

NullImageProvider — a named provider that always raises ImageGenerationError.
Used in tests or when a provider reference is required but generation is disabled.
The service does NOT construct NullImageProvider in its normal "none" short-circuit
path — it exits before constructing any provider at all.
"""
from __future__ import annotations

from ..exceptions import ImageGenerationError


class NullImageProvider:
    """Always raises ImageGenerationError. Used for testing disabled state."""

    def generate(self, prompt: str, index: int, timeout: float = 90.0) -> bytes:
        raise ImageGenerationError("Image generation is disabled")

    @property
    def provider_name(self) -> str:
        return "null"
