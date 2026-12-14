"""
tests/phase1/test_image_validation.py

Unit tests for ImageValidationService.
Pure-Python, no external dependencies.
"""
from __future__ import annotations

import os
import sys
import struct
import unittest
from pathlib import Path

_WORKTREE = Path(__file__).resolve().parent.parent.parent
if str(_WORKTREE) not in sys.path:
    sys.path.insert(0, str(_WORKTREE))

from image_generation.validation import ImageValidationService
from image_generation.exceptions import ImageValidationError

# Minimum size required by the validator
_MIN_SIZE = 4096


def _make_png(size: int = _MIN_SIZE) -> bytes:
    """Return a byte string with valid PNG magic bytes, padded to at least *size* bytes."""
    magic = b"\x89PNG\r\n\x1a\n"
    # Build a minimal IHDR so dimension extraction works (width=256, height=256)
    width = 256
    height = 256
    bit_depth = 8
    color_type = 2  # RGB
    ihdr_data = struct.pack(">IIBBBBB", width, height, bit_depth, color_type, 0, 0, 0)
    ihdr_len = struct.pack(">I", len(ihdr_data))
    ihdr_crc = b"\x00\x00\x00\x00"  # CRC not checked by validator
    ihdr = ihdr_len + b"IHDR" + ihdr_data + ihdr_crc
    # PNG signature (8) + IHDR length (4) + "IHDR" (4) + data (13) + CRC (4) = 33 bytes
    header = magic + ihdr
    if len(header) < size:
        header = header + b"\x00" * (size - len(header))
    return header


def _make_jpeg(size: int = _MIN_SIZE) -> bytes:
    """Return a byte string with valid JPEG magic bytes, padded to at least *size* bytes."""
    # JPEG SOI + minimal APP0 marker + SOF0 with 256x256 dimensions
    soi = b"\xff\xd8\xff"
    # Fake APP0 segment (length 16 to skip over it)
    app0 = b"\xe0" + struct.pack(">H", 16) + b"\x00" * 14
    # SOF0 marker: 0xFFC0
    # Layout: 0xFF 0xC0 | length(2) | precision(1) | height(2) | width(2) | components(1)
    sof_data = struct.pack(">BHHB", 8, 256, 256, 3)  # precision=8, h=256, w=256, 3 components
    sof_len = struct.pack(">H", 2 + len(sof_data))  # length includes itself (2 bytes)
    sof = b"\xff\xc0" + sof_len + sof_data
    header = soi + app0 + sof
    if len(header) < size:
        header = header + b"\x00" * (size - len(header))
    return header


class TestValidPNG(unittest.TestCase):
    def test_valid_png_passes(self):
        """Valid PNG magic bytes + ≥ 4096 bytes → no exception."""
        data = _make_png(_MIN_SIZE)
        # Should not raise
        ImageValidationService.validate(data)

    def test_valid_png_exact_minimum_size(self):
        """Exactly 4096 bytes with PNG magic → passes."""
        data = _make_png(_MIN_SIZE)
        self.assertEqual(len(data), _MIN_SIZE)
        ImageValidationService.validate(data)

    def test_valid_png_larger_passes(self):
        """PNG larger than minimum size → passes."""
        data = _make_png(_MIN_SIZE * 10)
        ImageValidationService.validate(data)


class TestValidJPEG(unittest.TestCase):
    def test_valid_jpeg_passes(self):
        """Valid JPEG magic bytes + ≥ 4096 bytes → no exception."""
        data = _make_jpeg(_MIN_SIZE)
        ImageValidationService.validate(data)

    def test_valid_jpeg_exact_minimum_size(self):
        data = _make_jpeg(_MIN_SIZE)
        self.assertEqual(len(data), _MIN_SIZE)
        ImageValidationService.validate(data)


class TestEmptyBytes(unittest.TestCase):
    def test_empty_bytes_raises_validation_error(self):
        """Empty bytes → ImageValidationError."""
        with self.assertRaises(ImageValidationError):
            ImageValidationService.validate(b"")


class TestTooSmall(unittest.TestCase):
    def test_512_bytes_raises_validation_error(self):
        """512 bytes of PNG-magic-prefixed data → ImageValidationError (too small)."""
        # Use valid magic so the magic check passes; size check must catch it
        data = b"\x89PNG" + b"\x00" * (512 - 4)
        self.assertEqual(len(data), 512)
        with self.assertRaises(ImageValidationError):
            ImageValidationService.validate(data)

    def test_zero_bytes_raises_validation_error(self):
        with self.assertRaises(ImageValidationError):
            ImageValidationService.validate(b"\x00")

    def test_4095_bytes_png_raises_validation_error(self):
        """One byte below minimum → ImageValidationError."""
        data = b"\x89PNG" + b"\x00" * (_MIN_SIZE - 4 - 1)
        self.assertEqual(len(data), _MIN_SIZE - 1)
        with self.assertRaises(ImageValidationError):
            ImageValidationService.validate(data)


class TestInvalidMagicBytes(unittest.TestCase):
    def test_random_bytes_no_valid_magic_raises_validation_error(self):
        """Random bytes with no valid magic → ImageValidationError."""
        import os as _os
        # Use fixed seed-equivalent for reproducibility: construct non-PNG/JPEG bytes
        data = b"\x00\x01\x02\x03" + b"\xab\xcd\xef" * ((_MIN_SIZE - 4) // 3 + 1)
        data = data[:_MIN_SIZE]
        with self.assertRaises(ImageValidationError):
            ImageValidationService.validate(data)

    def test_gif_magic_raises_validation_error(self):
        """GIF header (not PNG or JPEG) → ImageValidationError."""
        data = b"GIF89a" + b"\x00" * (_MIN_SIZE - 6)
        with self.assertRaises(ImageValidationError):
            ImageValidationService.validate(data)

    def test_pdf_magic_raises_validation_error(self):
        """PDF header → ImageValidationError."""
        data = b"%PDF" + b"\x00" * (_MIN_SIZE - 4)
        with self.assertRaises(ImageValidationError):
            ImageValidationService.validate(data)

    def test_jpeg_magic_too_short_raises_validation_error(self):
        """Only 2 JPEG magic bytes (incomplete) → not recognised as JPEG."""
        data = b"\xff\xd8" + b"\x00" * (_MIN_SIZE - 2)
        with self.assertRaises(ImageValidationError):
            ImageValidationService.validate(data)


# ---------------------------------------------------------------------------
# Helpers for validate_image_bytes tests
# ---------------------------------------------------------------------------

def _make_real_png(padded_to: int = 1024) -> bytes:
    """Return a structurally valid 1x1 PNG (with IEND), padded by appending nulls after IEND."""
    import zlib
    sig = b"\x89PNG\r\n\x1a\n"

    def _chunk(name: bytes, data: bytes) -> bytes:
        import zlib as _zlib
        length = struct.pack(">I", len(data))
        crc = struct.pack(">I", _zlib.crc32(name + data) & 0xFFFFFFFF)
        return length + name + data + crc

    ihdr_data = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    ihdr = _chunk(b"IHDR", ihdr_data)
    idat = _chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00"))
    iend = _chunk(b"IEND", b"")
    png = sig + ihdr + idat + iend
    if len(png) < padded_to:
        # Append a tEXt chunk with padding to reach minimum size
        pad_data = b"Comment" + b"\x00" + b"x" * (padded_to - len(png) - 20)
        if len(pad_data) > 0:
            # Simple approach: just pad with trailing null bytes (tolerated by Pillow)
            png = png + b"\x00" * (padded_to - len(png))
    return png


def _make_real_jpeg(padded_to: int = 1024) -> bytes:
    """Return a structurally valid minimal JPEG (with EOI), padded with APP1 data."""
    soi = b"\xff\xd8\xff"
    # APP0 marker
    app0 = b"\xe0" + struct.pack(">H", 16) + b"\x00" * 14
    # SOF0 marker: 1x1 pixel
    sof_data = struct.pack(">BHHB", 8, 1, 1, 3)
    sof_len = struct.pack(">H", 2 + len(sof_data))
    sof = b"\xff\xc0" + sof_len + sof_data
    # EOI
    eoi = b"\xff\xd9"
    jpeg = soi + app0 + sof + eoi
    if len(jpeg) < padded_to:
        # Insert a padded APP1 segment before EOI
        pad_size = padded_to - len(jpeg) - 4  # -4 for APP1 marker + length field
        if pad_size > 0:
            app1 = b"\xff\xe1" + struct.pack(">H", 2 + pad_size) + b"\x00" * pad_size
            jpeg = soi + app0 + sof + app1 + eoi
    return jpeg


# ---------------------------------------------------------------------------
# Tests for validate_image_bytes (R5-03)
# ---------------------------------------------------------------------------

class TestValidateImageBytesWithPillow(unittest.TestCase):
    """Tests for validate_image_bytes() that require Pillow."""

    def setUp(self):
        try:
            from PIL import Image  # noqa
        except ImportError:
            self.skipTest("Pillow not installed")

    def test_valid_png_with_pillow(self):
        """Real minimal PNG bytes, Pillow available → returns (width, height)."""
        from image_generation.validation import validate_image_bytes
        png = _make_real_png(padded_to=1024)
        result = validate_image_bytes(png)
        self.assertIsInstance(result, tuple)
        self.assertEqual(len(result), 2)
        # 1x1 image
        self.assertEqual(result, (1, 1))

    def test_valid_jpeg_with_pillow(self):
        """Real minimal JPEG bytes, Pillow available → returns (width, height)."""
        from image_generation.validation import validate_image_bytes
        jpeg = _make_real_jpeg(padded_to=1024)
        result = validate_image_bytes(jpeg)
        self.assertIsInstance(result, tuple)
        self.assertEqual(len(result), 2)
        # dimensions are 1x1
        self.assertEqual(result, (1, 1))

    def test_corrupt_png_valid_header(self):
        """PNG magic + truncated body (no IEND) → ImageValidationError."""
        from image_generation.validation import validate_image_bytes
        # Build PNG magic + IHDR but no IDAT/IEND → Pillow will reject it
        import zlib
        sig = b"\x89PNG\r\n\x1a\n"

        def _chunk(name: bytes, data: bytes) -> bytes:
            length = struct.pack(">I", len(data))
            crc = struct.pack(">I", zlib.crc32(name + data) & 0xFFFFFFFF)
            return length + name + data + crc

        ihdr_data = struct.pack(">IIBBBBB", 256, 256, 8, 2, 0, 0, 0)
        ihdr = _chunk(b"IHDR", ihdr_data)
        truncated = sig + ihdr + b"\x00" * 1000  # no IDAT, no IEND
        with self.assertRaises(ImageValidationError):
            validate_image_bytes(truncated)

    def test_corrupt_jpeg_valid_header(self):
        """JPEG magic + truncated body (no EOI) → ImageValidationError."""
        from image_generation.validation import validate_image_bytes
        soi = b"\xff\xd8\xff"
        app0 = b"\xe0" + struct.pack(">H", 16) + b"\x00" * 14
        truncated = soi + app0 + b"\x00" * 1000  # no EOI
        with self.assertRaises(ImageValidationError):
            validate_image_bytes(truncated)

    def test_zero_dimension_image(self):
        """Mock Pillow returning (0, 0) → ImageValidationError('zero dimensions')."""
        from image_generation.validation import validate_image_bytes
        from unittest.mock import patch, MagicMock
        from io import BytesIO

        png = _make_real_png(padded_to=1024)

        # Mock PIL.Image.open to return an image with size (0, 0)
        mock_img = MagicMock()
        mock_img.size = (0, 0)

        with patch("PIL.Image.open", return_value=mock_img):
            with self.assertRaises(ImageValidationError) as ctx:
                validate_image_bytes(png)
        self.assertIn("zero", str(ctx.exception).lower())


class TestValidateImageBytesPurePython(unittest.TestCase):
    """Tests for validate_image_bytes() pure-Python fallback (no Pillow)."""

    def test_pillow_fallback_png_truncated(self):
        """Mock PIL.Image ImportError, PNG without IEND → ImageValidationError."""
        from image_generation.validation import validate_image_bytes
        from unittest.mock import patch

        sig = b"\x89PNG\r\n\x1a\n"
        # Build PNG magic + some data, no IEND
        truncated = sig + b"\x00" * 1024

        with patch.dict("sys.modules", {"PIL": None, "PIL.Image": None}):
            with self.assertRaises(ImageValidationError) as ctx:
                validate_image_bytes(truncated)
        self.assertIn("IEND", str(ctx.exception))

    def test_pillow_fallback_jpeg_truncated(self):
        """Mock PIL.Image ImportError, JPEG without EOI → ImageValidationError."""
        from image_generation.validation import validate_image_bytes
        from unittest.mock import patch

        soi = b"\xff\xd8\xff"
        truncated = soi + b"\x00" * 1024  # no EOI (\xff\xd9)

        with patch.dict("sys.modules", {"PIL": None, "PIL.Image": None}):
            with self.assertRaises(ImageValidationError) as ctx:
                validate_image_bytes(truncated)
        self.assertIn("EOI", str(ctx.exception))

    def test_pillow_fallback_png_with_iend_passes(self):
        """Mock PIL.Image ImportError, PNG with IEND in last 12 bytes → returns (0, 0)."""
        from image_generation.validation import validate_image_bytes
        from unittest.mock import patch

        # Build a byte string with PNG magic and IEND in last 12 bytes
        # IEND chunk: length(4) + "IEND"(4) + CRC(4) = 12 bytes
        import zlib
        iend_crc = struct.pack(">I", zlib.crc32(b"IEND") & 0xFFFFFFFF)
        iend_chunk = b"\x00\x00\x00\x00" + b"IEND" + iend_crc
        sig = b"\x89PNG\r\n\x1a\n"
        pad = b"\x00" * (1024 - len(sig) - len(iend_chunk))
        data = sig + pad + iend_chunk

        with patch.dict("sys.modules", {"PIL": None, "PIL.Image": None}):
            result = validate_image_bytes(data)
        self.assertEqual(result, (0, 0))

    def test_pillow_fallback_jpeg_with_eoi_passes(self):
        """Mock PIL.Image ImportError, JPEG with EOI at end → returns (0, 0)."""
        from image_generation.validation import validate_image_bytes
        from unittest.mock import patch

        soi = b"\xff\xd8\xff"
        eoi = b"\xff\xd9"
        pad = b"\x00" * (1024 - len(soi) - len(eoi))
        data = soi + pad + eoi

        with patch.dict("sys.modules", {"PIL": None, "PIL.Image": None}):
            result = validate_image_bytes(data)
        self.assertEqual(result, (0, 0))


class TestValidateImageBytesEdgeCases(unittest.TestCase):
    """Edge case tests for validate_image_bytes."""

    def test_empty_bytes_raises(self):
        from image_generation.validation import validate_image_bytes
        with self.assertRaises(ImageValidationError) as ctx:
            validate_image_bytes(b"")
        self.assertIn("empty", str(ctx.exception).lower())

    def test_none_raises(self):
        from image_generation.validation import validate_image_bytes
        with self.assertRaises(ImageValidationError):
            validate_image_bytes(None)

    def test_too_small_raises(self):
        from image_generation.validation import validate_image_bytes
        # PNG magic + too small
        with self.assertRaises(ImageValidationError) as ctx:
            validate_image_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100, min_bytes=1024)
        self.assertIn("small", str(ctx.exception).lower())

    def test_unrecognized_format_raises(self):
        from image_generation.validation import validate_image_bytes
        with self.assertRaises(ImageValidationError) as ctx:
            validate_image_bytes(b"GIF89a" + b"\x00" * 1024)
        self.assertIn("PNG or JPEG", str(ctx.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
