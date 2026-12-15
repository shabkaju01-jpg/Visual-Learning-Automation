"""
image_generation/providers/base.py

ImageGenerationProvider Protocol — structural subtyping via typing.Protocol.
Using Protocol rather than ABC lets all providers be tested in isolation
without an import chain through this file.
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ImageGenerationProvider(Protocol):
    """Structural interface for image generation providers."""

    def generate(self, prompt: str, index: int, timeout: float = 90.0) -> bytes:
        """Generate image bytes for the given prompt.

        Parameters
        ----------
        prompt : str
            The illustration prompt text.
        index : int
            1-based position in the prompts list (used for logging and naming).
        timeout : float
            Per-request timeout in seconds. Providers that do not support
            SDK-level timeout should accept and ignore this parameter.

        Returns
        -------
        bytes
            Raw image bytes (JPEG or PNG). Caller is responsible for saving.

        Raises
        ------
        ImageGenerationError subclass on any failure.
        """
        ...

    @property
    def provider_name(self) -> str:
        """Short identifier used in manifest and logs: "gemini", "manual", "null"."""
        ...
