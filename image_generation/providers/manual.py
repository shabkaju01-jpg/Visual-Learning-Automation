"""
image_generation/providers/manual.py

ManualImageProvider — serves pre-supplied base64-encoded images.
Images are decoded eagerly at construction time (fail fast).
"""
from __future__ import annotations

import base64

from ..exceptions import ManualImageError


class ManualImageProvider:
    """Returns caller-supplied images by index without any API call."""

    def __init__(self, images: list[str]) -> None:
        """Decode all base64 strings eagerly.

        Parameters
        ----------
        images : list[str]
            Base64-encoded image strings from the request's manual_images field.

        Raises
        ------
        ManualImageError
            If any entry cannot be decoded as base64.
        """
        self._images: list[bytes] = []
        for idx, item in enumerate(images):
            try:
                self._images.append(base64.b64decode(item))
            except Exception as exc:
                raise ManualImageError(
                    f"manual_images[{idx}] is not valid base64: {exc}"
                ) from exc

    def generate(self, prompt: str, index: int, timeout: float = 90.0) -> bytes:
        """Return the pre-decoded image at the given 1-based index.

        Parameters
        ----------
        prompt : str
            Unused — present for interface compatibility.
        index : int
            1-based position in the prompts list.
        timeout : float
            Unused — present for interface compatibility.

        Returns
        -------
        bytes
            Raw image bytes.

        Raises
        ------
        ManualImageError
            If index exceeds the number of supplied images.
        """
        if index < 1 or index > len(self._images):
            raise ManualImageError(
                f"No manual image supplied for prompt index {index}"
            )
        return self._images[index - 1]

    @property
    def provider_name(self) -> str:
        return "manual"
