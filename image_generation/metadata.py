"""
image_generation/metadata.py

ImageMetadataRepository — writes image_generation_metadata.json atomically.
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)


class ImageMetadataRepository:
    """Writes image generation metadata to the build output folder."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def record(
        self,
        mode: str,
        model: str | None,
        results: list[dict],
    ) -> dict | None:
        """Assemble metadata and write it atomically to image_generation_metadata.json.

        Parameters
        ----------
        mode : str
            One of "gemini", "manual", "skipped", "partial", "failed".
        model : str | None
            Model identifier (e.g. "gemini-nano-banana-2.1"), or None for non-Gemini modes.
        results : list[dict]
            Per-image result dicts as assembled by ImageGenerationService.

        Returns
        -------
        dict | None
            The assembled metadata dict, or None if the write failed.
        """
        metadata = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "mode": mode,
            "model": model,
            "images": results,
        }

        tmp_path = self._folder / "image_generation_metadata.json.tmp"
        dest_path = self._folder / "image_generation_metadata.json"

        try:
            tmp_path.write_text(
                json.dumps(metadata, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            os.replace(str(tmp_path), str(dest_path))
        except Exception as exc:
            logger.warning("Failed to write image generation metadata: %s", exc)
            # Clean up the temp file if it was created
            try:
                if tmp_path.exists():
                    tmp_path.unlink()
            except Exception:
                pass
            return None

        return metadata
