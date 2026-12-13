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


if __name__ == "__main__":
    unittest.main(verbosity=2)
