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
    5. Pure-Python structural check when Pillow is absent (IEND/EOI markers + dimension parsing).
    6. Reject dimensions below _MIN_DIMENSION in both paths.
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
            img2.load()  # force full decode — catches truncated JPEGs verify() misses
            w, h = img2.size
        except Exception as exc:
            raise ImageValidationError(f"Image cannot be fully decoded: {exc}") from exc

        # 6. Dimension enforcement (Pillow path)
        if w == 0 or h == 0:
            raise ImageValidationError("Image has zero dimensions")
        if w < _MIN_DIMENSION or h < _MIN_DIMENSION:
            raise ImageValidationError(
                f"Image dimensions too small ({w}\u00d7{h}px); "
                f"minimum is {_MIN_DIMENSION}\u00d7{_MIN_DIMENSION}px"
            )
        return (w, h)

    except ImportError:
        pillow_available = False

    # 5. Pure-Python structural check (Pillow not available)
    if is_png:
        # Look for IEND chunk — last 12 bytes contain b"IEND" + 4-byte CRC
        if b"IEND" not in data[-12:]:
            raise ImageValidationError("PNG is truncated (missing IEND chunk)")
        # Parse dimensions from IHDR chunk (bytes 16–23 of the file)
        dims = _extract_png_dimensions(data)
        if dims is None:
            raise ImageValidationError("PNG IHDR chunk missing or malformed")
        w, h = dims
    else:
        # JPEG: last 2 bytes must be EOI marker \xff\xd9
        if data[-2:] != b"\xff\xd9":
            raise ImageValidationError("JPEG is truncated (missing EOI marker)")
        # Parse dimensions from SOF marker
        dims = _extract_jpeg_dimensions(data)
        if dims is None:
            raise ImageValidationError("JPEG dimensions cannot be determined")
        w, h = dims

    # Enforce minimum dimensions in the pure-Python fallback
    if w == 0 or h == 0:
        raise ImageValidationError("Image has zero dimensions")
    if w < _MIN_DIMENSION or h < _MIN_DIMENSION:
        raise ImageValidationError(
            f"Image dimensions too small ({w}\u00d7{h}px); "
            f"minimum is {_MIN_DIMENSION}\u00d7{_MIN_DIMENSION}px"
        )
    return (w, h)


class ImageValidationService:
    """Validates image bytes for format, size, and minimum pixel dimensions."""

    @classmethod
    def validate(cls, data: bytes) -> tuple[int, int]:
        """Full validation: magic bytes, minimum size, and full decode.

        Delegates to validate_image_bytes() which performs Pillow full decode
        (or pure-Python structural check fallback when Pillow is absent).
        Returns (width, height). Raises ImageValidationError on failure.

        Parameters
        ----------
        data : bytes
            Raw image bytes to validate.

        Returns
        -------
        tuple[int, int]
            (width, height) of the image.

        Raises
        ------
        ImageValidationError
            If any check fails.
        """
        return validate_image_bytes(data, min_bytes=_MIN_SIZE_BYTES)
