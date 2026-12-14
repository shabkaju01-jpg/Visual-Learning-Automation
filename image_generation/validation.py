"""
image_generation/validation.py

ImageValidationService — stateless image byte validation.
Pure-Python only: no imghdr (removed in Python 3.13).
Pillow is used when available for full decode validation.
"""
from __future__ import annotations

import logging
import struct

from .exceptions import ImageValidationError

logger = logging.getLogger(__name__)

_JPEG_MAGIC = b"\xff\xd8\xff"
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_PNG_MAGIC_SHORT = b"\x89PNG"
_MIN_SIZE_BYTES = 4096
_MIN_DIMENSION = 128

# JPEG SOF markers that carry image dimensions
_JPEG_SOF_MARKERS = {0xC0, 0xC2}


def _extract_jpeg_dimensions(data: bytes) -> tuple[int, int] | None:
    """Return (width, height) from a JPEG byte string, or None on failure.

    Scans for SOF0 (0xFFC0) and SOF2 (0xFFC2) segments.
    """
    i = 2  # skip the initial SOI marker (0xFFD8)
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            return None
        marker = data[i + 1]
        if marker in _JPEG_SOF_MARKERS:
            # SOF segment layout (after the 0xFF marker byte):
            # 2 bytes marker, 2 bytes length, 1 byte precision,
            # 2 bytes height, 2 bytes width
            if i + 9 > len(data):
                return None
            height = struct.unpack_from(">H", data, i + 5)[0]
            width = struct.unpack_from(">H", data, i + 7)[0]
            return width, height
        # Skip over this segment: length field is at i+2, includes itself
        if i + 4 > len(data):
            return None
        seg_len = struct.unpack_from(">H", data, i + 2)[0]
        i += 2 + seg_len
    return None


def _extract_png_dimensions(data: bytes) -> tuple[int, int] | None:
    """Return (width, height) from a PNG byte string, or None on failure.

    PNG IHDR: bytes 16–19 = width (big-endian uint32),
              bytes 20–23 = height (big-endian uint32).
    """
    if len(data) < 24:
        return None
    width = struct.unpack_from(">I", data, 16)[0]
    height = struct.unpack_from(">I", data, 20)[0]
    return width, height


def validate_image_bytes(data: bytes, min_bytes: int = 1024) -> tuple[int, int]:
    """Validate image bytes. Returns (width, height).

    Raises ImageValidationError with a descriptive message on failure.

    Validation steps:
    1. Reject empty or None data.
    2. Reject data shorter than min_bytes.
    3. Check for PNG or JPEG magic bytes.
    4. Full decode via Pillow when available (verify + re-open for dimensions).
    5. Pure-Python structural check when Pillow is absent (IEND/EOI markers).
    6. Reject zero dimensions (Pillow path only).
    """
    # 1. Empty/None check
    if not data:
        raise ImageValidationError("Image data is empty")

    # 2. Minimum size check
    if len(data) < min_bytes:
        raise ImageValidationError(f"Image too small: {len(data)} bytes")

    # 3. Magic bytes check
    is_png = data[:8] == _PNG_MAGIC
    is_jpeg = data[:3] == _JPEG_MAGIC
    if not is_png and not is_jpeg:
        raise ImageValidationError(
            "Not a recognized image format (expected PNG or JPEG)"
        )

    # 4. Try Pillow full decode
    pillow_available = True
    try:
        from PIL import Image  # noqa: PLC0415
        from io import BytesIO  # noqa: PLC0415
        try:
            img = Image.open(BytesIO(data))
            img.verify()  # catches truncated/corrupt files; exhausts the stream
        except Exception as exc:
            raise ImageValidationError(f"Image decode failed: {exc}") from exc

        # Re-open after verify() (verify() exhausts the stream)
        try:
            img2 = Image.open(BytesIO(data))
            w, h = img2.size
        except Exception as exc:
            raise ImageValidationError(f"Image cannot be reopened after verify: {exc}") from exc

        # 6. Zero-dimension check (Pillow path only)
        if w == 0 or h == 0:
            raise ImageValidationError("Image has zero dimensions")

        return (w, h)

    except ImportError:
        pillow_available = False

    # 5. Pure-Python structural check (Pillow not available)
    if is_png:
        # Look for IEND chunk — last 12 bytes contain b"IEND" + 4-byte CRC
        if b"IEND" not in data[-12:]:
            raise ImageValidationError("PNG is truncated (missing IEND chunk)")
    else:
        # JPEG: last 2 bytes must be EOI marker \xff\xd9
        if data[-2:] != b"\xff\xd9":
            raise ImageValidationError("JPEG is truncated (missing EOI marker)")

    # Dimensions unknown without Pillow
    return (0, 0)


class ImageValidationService:
    """Validates image bytes for format, size, and minimum pixel dimensions."""

    @classmethod
    def validate(cls, data: bytes) -> None:
        """Validate image bytes.

        Checks (in order):
        1. Magic bytes — JPEG or PNG.
        2. Minimum size — at least 4096 bytes.
        3. Pixel dimensions — at least 128×128 (when determinable).

        Parameters
        ----------
        data : bytes
            Raw image bytes to validate.

        Raises
        ------
        ImageValidationError
            If any check fails.
        """
        # 1. Magic bytes
        is_jpeg = data[:3] == _JPEG_MAGIC
        is_png = data[:4] == _PNG_MAGIC_SHORT
        if not is_jpeg and not is_png:
            raise ImageValidationError(
                "Unrecognised image format (expected JPEG or PNG magic bytes)"
            )

        # 2. Minimum size
        if len(data) < _MIN_SIZE_BYTES:
            raise ImageValidationError(
                f"Image too small ({len(data)} bytes); minimum is {_MIN_SIZE_BYTES} bytes"
            )

        # 3. Pixel dimensions
        try:
            if is_jpeg:
                dims = _extract_jpeg_dimensions(data)
            else:
                dims = _extract_png_dimensions(data)
        except Exception as exc:
            logger.warning("Dimension extraction failed (%s); skipping dimension check", exc)
            return

        if dims is None:
            logger.warning("Could not extract image dimensions; skipping dimension check")
            return

        width, height = dims
        if width < _MIN_DIMENSION or height < _MIN_DIMENSION:
            raise ImageValidationError(
                f"Image dimensions too small ({width}×{height}); "
                f"minimum is {_MIN_DIMENSION}×{_MIN_DIMENSION}"
            )
