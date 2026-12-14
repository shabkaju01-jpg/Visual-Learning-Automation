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
    """Return a genuine decodable PNG (Pillow-generated) padded to at least *size* bytes.

    Uses a 300×300 RGB image — large enough to exceed 4096 bytes naturally for PNG,
    with trailing null-byte padding if still needed.
    """
    from PIL import Image
    from io import BytesIO
    buf = BytesIO()
    img = Image.new("RGB", (300, 300), color=(72, 199, 142))
    img.save(buf, format="PNG")
    data = buf.getvalue()
    if len(data) < size:
        # Pad with trailing null bytes; Pillow ignores trailing data after IEND
        data = data + b"\x00" * (size - len(data))
    return data


def _make_jpeg(size: int = _MIN_SIZE) -> bytes:
    """Return a genuine decodable JPEG (Pillow-generated) of at least *size* bytes.

    Uses a 300×300 RGB image with varied pixel data so JPEG compression
    does not reduce it below the minimum size.
    """
    from PIL import Image
    from io import BytesIO
    buf = BytesIO()
    # Create a gradient image (non-solid-color) to prevent extreme JPEG compression
    img = Image.new("RGB", (300, 300))
    pixels = [((i * 3) % 256, (j * 5) % 256, (i + j) % 256)
              for j in range(300) for i in range(300)]
    img.putdata(pixels)
    img.save(buf, format="JPEG", quality=85)
    data = buf.getvalue()
    assert len(data) >= size, f"JPEG fixture too small: {len(data)} < {size}"
    return data


def _make_valid_jpeg(width=300, height=300) -> bytes:
    """Return a genuine Pillow-generated JPEG with varied pixels (large enough for min size)."""
    from PIL import Image
    from io import BytesIO
    buf = BytesIO()
    # Use gradient pixels to prevent extreme JPEG compression
    img = Image.new("RGB", (width, height))
    pixels = [((i * 3) % 256, (j * 5) % 256, (i + j) % 256)
              for j in range(height) for i in range(width)]
    img.putdata(pixels)
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


def _make_valid_png(width=300, height=300) -> bytes:
    """Return a genuine Pillow-generated PNG."""
    from PIL import Image
    from io import BytesIO
    buf = BytesIO()
    img = Image.new("RGB", (width, height), color=(72, 199, 142))
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_corrupt_png() -> bytes:
    """Return a PNG with valid magic but corrupt middle bytes (Pillow will reject it)."""
    data = _make_valid_png()
    return data[:50] + b"\x00" * 100 + data[150:]


def _make_truncated_png() -> bytes:
    """Return a PNG cut off before IEND chunk (Pillow will reject it)."""
    data = _make_valid_png()
    return data[:-20]  # cut off IEND chunk


def _make_truncated_jpeg() -> bytes:
    """Return a JPEG cut off before EOI marker (Pillow will reject it)."""
    data = _make_valid_jpeg()
    return data[:-4]  # cut off EOI region


class TestValidPNG(unittest.TestCase):
    def test_valid_png_passes(self):
        """Real Pillow-generated PNG (200×200) + ≥ 4096 bytes → no exception."""
        data = _make_png(_MIN_SIZE)
        # Should not raise
        ImageValidationService.validate(data)

    def test_valid_png_minimum_size_met(self):
        """Pillow PNG is at least 4096 bytes after padding → passes."""
        data = _make_png(_MIN_SIZE)
        self.assertGreaterEqual(len(data), _MIN_SIZE)
        ImageValidationService.validate(data)

    def test_valid_png_larger_passes(self):
        """PNG larger than minimum size → passes."""
        data = _make_png(_MIN_SIZE * 10)
        ImageValidationService.validate(data)


class TestValidJPEG(unittest.TestCase):
    def test_valid_jpeg_passes(self):
        """Real Pillow-generated JPEG (200×200) + ≥ 4096 bytes → no exception."""
        data = _make_jpeg(_MIN_SIZE)
        ImageValidationService.validate(data)

    def test_valid_jpeg_minimum_size_met(self):
        """Pillow JPEG is at least 4096 bytes → passes."""
        data = _make_jpeg(_MIN_SIZE)
        self.assertGreaterEqual(len(data), _MIN_SIZE)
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
        """Real Pillow-generated PNG (128×128), Pillow available → returns (128, 128)."""
        from image_generation.validation import validate_image_bytes
        png = _make_valid_png(128, 128)
        if len(png) < 1024:
            # Trailing bytes after IEND are ignored by the PNG decoder
            png = png + b"\x00" * (1024 - len(png))
        result = validate_image_bytes(png, min_bytes=100)
        self.assertIsInstance(result, tuple)
        self.assertEqual(len(result), 2)
        self.assertEqual(result, (128, 128))

    def test_valid_jpeg_with_pillow(self):
        """Real Pillow-generated JPEG (128×128), Pillow available → returns (128, 128)."""
        from image_generation.validation import validate_image_bytes
        jpeg = _make_valid_jpeg(128, 128)
        # Pass min_bytes=100 (smaller than 1024 default) to test decode path in isolation
        result = validate_image_bytes(jpeg, min_bytes=100)
        self.assertIsInstance(result, tuple)
        self.assertEqual(len(result), 2)
        self.assertEqual(result, (128, 128))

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

    def test_pillow_fallback_png_with_iend_requires_dimensions(self):
        """Mock PIL.Image ImportError, PNG with IEND but no IHDR dimensions → ImageValidationError.

        Revision 8: the fallback must never return (0, 0) or treat unknown
        dimensions as valid — a PNG whose IHDR cannot be parsed is rejected.
        """
        from image_generation.validation import validate_image_bytes
        from unittest.mock import patch

        # IEND chunk: length(4) + "IEND"(4) + CRC(4) = 12 bytes
        import zlib
        iend_crc = struct.pack(">I", zlib.crc32(b"IEND") & 0xFFFFFFFF)
        iend_chunk = b"\x00\x00\x00\x00" + b"IEND" + iend_crc
        sig = b"\x89PNG\r\n\x1a\n"
        pad = b"\x00" * (1024 - len(sig) - len(iend_chunk))
        data = sig + pad + iend_chunk

        with patch.dict("sys.modules", {"PIL": None, "PIL.Image": None}):
            with self.assertRaises(ImageValidationError):
                validate_image_bytes(data)

    def test_pillow_fallback_jpeg_with_eoi_requires_dimensions(self):
        """Mock PIL.Image ImportError, JPEG with EOI but no SOF dimensions → ImageValidationError.

        Revision 8: unknown JPEG dimensions are rejected, never accepted as (0, 0).
        """
        from image_generation.validation import validate_image_bytes
        from unittest.mock import patch

        soi = b"\xff\xd8\xff"
        eoi = b"\xff\xd9"
        pad = b"\x00" * (1024 - len(soi) - len(eoi))
        data = soi + pad + eoi

        with patch.dict("sys.modules", {"PIL": None, "PIL.Image": None}):
            with self.assertRaises(ImageValidationError):
                validate_image_bytes(data)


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


# ---------------------------------------------------------------------------
# Tests: Fix 4 — Pillow-generated genuine fixtures
# ---------------------------------------------------------------------------

class TestPillowGeneratedFixtures(unittest.TestCase):
    """Verify that the Pillow-generated fixture helpers produce real images
    that pass and that corrupt fixtures fail Pillow decode."""

    def setUp(self):
        try:
            from PIL import Image  # noqa
        except ImportError:
            self.skipTest("Pillow not installed")

    def test_valid_png_fixture_passes_validation(self):
        """Pillow-generated 300×300 PNG passes ImageValidationService.validate()."""
        data = _make_valid_png()
        # Ensure it's large enough (300×300 PNG should exceed 4096 bytes after padding)
        if len(data) < _MIN_SIZE:
            data = data + b"\x00" * (_MIN_SIZE - len(data))
        ImageValidationService.validate(data)

    def test_valid_jpeg_fixture_passes_validation(self):
        """Pillow-generated 400×400 JPEG passes ImageValidationService.validate()."""
        data = _make_valid_jpeg()
        # Ensure it's large enough (400×400 q95 JPEG easily exceeds 4096 bytes)
        self.assertGreaterEqual(len(data), _MIN_SIZE,
                                f"JPEG fixture too small: {len(data)} bytes")
        ImageValidationService.validate(data)

    def test_corrupt_png_raises_validation_error(self):
        """Corrupt PNG (valid magic, corrupted body) → ImageValidationError."""
        data = _make_corrupt_png()
        with self.assertRaises(ImageValidationError):
            ImageValidationService.validate(data)

    def test_truncated_png_raises_validation_error(self):
        """Truncated PNG (missing IEND) → ImageValidationError."""
        data = _make_truncated_png()
        # Must be large enough to pass the size check; pad if needed
        if len(data) < _MIN_SIZE:
            data = data + b"\x00" * (_MIN_SIZE - len(data))
        # Ensure it starts with PNG magic
        self.assertTrue(data[:8] == b"\x89PNG\r\n\x1a\n", "fixture must start with PNG magic")
        with self.assertRaises(ImageValidationError):
            ImageValidationService.validate(data)

    def test_truncated_jpeg_raises_validation_error(self):
        """Truncated JPEG (missing EOI) → ImageValidationError."""
        from PIL import Image
        from io import BytesIO
        # Generate a large-enough gradient JPEG then truncate it
        buf = BytesIO()
        img = Image.new("RGB", (300, 300))
        pixels = [((i * 3) % 256, (j * 5) % 256, (i + j) % 256)
                  for j in range(300) for i in range(300)]
        img.putdata(pixels)
        img.save(buf, format="JPEG", quality=85)
        data = buf.getvalue()
        truncated = data[:-4]  # cut off EOI region
        with self.assertRaises(ImageValidationError):
            ImageValidationService.validate(truncated)

    def test_corrupt_fixtures_verified_before_use(self):
        """Confirm that corrupt fixtures are genuinely undecodable by Pillow."""
        from PIL import Image
        from io import BytesIO

        corrupt_png = _make_corrupt_png()
        # Pad to minimum size if needed
        if len(corrupt_png) < _MIN_SIZE:
            corrupt_png = corrupt_png + b"\x00" * (_MIN_SIZE - len(corrupt_png))
        with self.assertRaises(Exception, msg="corrupt PNG should fail Pillow verify/open"):
            img = Image.open(BytesIO(corrupt_png))
            img.verify()


# ---------------------------------------------------------------------------
# Tests: Revision 8 — minimum dimension enforcement (Pillow + fallback paths)
# ---------------------------------------------------------------------------

def _fallback_png_bytes(width: int, height: int, total: int = 2048) -> bytes:
    """Build a structurally complete PNG declaring the given IHDR dimensions.

    Only the fallback path inspects this fixture, so the IDAT payload is not
    required to encode real pixel data. Padding is carried inside a tEXt chunk
    so the IEND chunk stays in the final 12 bytes of the file.
    """
    import zlib
    sig = b"\x89PNG\r\n\x1a\n"

    def _chunk(name: bytes, payload: bytes) -> bytes:
        length = struct.pack(">I", len(payload))
        crc = struct.pack(">I", zlib.crc32(name + payload) & 0xFFFFFFFF)
        return length + name + payload + crc

    ihdr = _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    idat = _chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\xff\x00\x00\x00"))
    iend = _chunk(b"IEND", b"")
    parts = [sig, ihdr, idat]
    need = total - (len(sig) + len(ihdr) + len(idat) + len(iend))
    if need > 12:
        parts.append(_chunk(b"tEXt", b"Padding\x00" + b"x" * (need - 12)))
    parts.append(iend)
    png = b"".join(parts)
    assert len(png) >= total, f"fallback PNG fixture too small: {len(png)} < {total}"
    return png


def _fallback_jpeg_bytes(width: int, height: int, total: int = 2048) -> bytes:
    """Build a JPEG carrying the given SOF0 dimensions, padded via an APP1 segment.

    The fallback parser reads dimensions from the SOF0 segment and requires the
    EOI marker at the end of the file; padding therefore lives inside APP1.
    """
    soi = b"\xff\xd8\xff"
    app0 = b"\xe0" + struct.pack(">H", 16) + b"\x00" * 14
    sof_data = struct.pack(">BHHB", 8, height, width, 3) + b"\x00" * 3
    sof = b"\xff\xc0" + struct.pack(">H", 2 + len(sof_data)) + sof_data
    eoi = b"\xff\xd9"
    base = soi + app0 + sof + eoi
    if len(base) < total:
        pad_size = total - len(base) - 4  # -4 for APP1 marker + length field
        if pad_size > 0:
            app1 = b"\xff\xe1" + struct.pack(">H", 2 + pad_size) + b"\x00" * pad_size
            base = soi + app0 + sof + app1 + eoi
    return base


class TestMinimumDimensionEnforcement(unittest.TestCase):
    """Revision 8: width and height must both be >= 128 in every validation path."""

    def setUp(self):
        try:
            from PIL import Image  # noqa
        except ImportError:
            self.skipTest("Pillow not installed")

    def _padded(self, data: bytes, size: int = _MIN_SIZE) -> bytes:
        if len(data) < size:
            # Trailing bytes after IEND/EOI are ignored by the decoders
            data = data + b"\x00" * (size - len(data))
        return data

    def test_png_128x128_passes(self):
        """Pillow-generated 128×128 PNG passes ImageValidationService.validate()."""
        data = self._padded(_make_valid_png(128, 128))
        self.assertEqual(ImageValidationService.validate(data), (128, 128))

    def test_jpeg_128x128_passes(self):
        """Pillow-generated 128×128 JPEG passes ImageValidationService.validate()."""
        data = self._padded(_make_valid_jpeg(128, 128))
        self.assertGreaterEqual(len(data), _MIN_SIZE)
        self.assertEqual(ImageValidationService.validate(data), (128, 128))

    def test_png_127x128_fails(self):
        """Width 127 (< 128) PNG → ImageValidationError."""
        data = self._padded(_make_valid_png(127, 128))
        with self.assertRaises(ImageValidationError) as ctx:
            ImageValidationService.validate(data)
        self.assertIn("dimensions too small", str(ctx.exception))

    def test_png_128x127_fails(self):
        """Height 127 (< 128) PNG → ImageValidationError."""
        data = self._padded(_make_valid_png(128, 127))
        with self.assertRaises(ImageValidationError) as ctx:
            ImageValidationService.validate(data)
        self.assertIn("dimensions too small", str(ctx.exception))

    def test_jpeg_127x127_fails(self):
        """Both dimensions 127 (< 128) JPEG → ImageValidationError."""
        data = self._padded(_make_valid_jpeg(127, 127))
        self.assertGreaterEqual(len(data), _MIN_SIZE)
        with self.assertRaises(ImageValidationError) as ctx:
            ImageValidationService.validate(data)
        self.assertIn("dimensions too small", str(ctx.exception))

    def test_fallback_png_dimensions_enforced(self):
        """Pillow unavailable, PNG declaring 50×50 → ImageValidationError."""
        from image_generation.validation import validate_image_bytes
        from unittest.mock import patch
        data = _fallback_png_bytes(50, 50)
        with patch.dict("sys.modules", {"PIL": None, "PIL.Image": None}):
            with self.assertRaises(ImageValidationError) as ctx:
                validate_image_bytes(data)
        self.assertIn("dimensions too small", str(ctx.exception))

    def test_fallback_jpeg_dimensions_enforced(self):
        """Pillow unavailable, JPEG declaring 50×50 → ImageValidationError."""
        from image_generation.validation import validate_image_bytes
        from unittest.mock import patch
        data = _fallback_jpeg_bytes(50, 50)
        with patch.dict("sys.modules", {"PIL": None, "PIL.Image": None}):
            with self.assertRaises(ImageValidationError) as ctx:
                validate_image_bytes(data)
        self.assertIn("dimensions too small", str(ctx.exception))

    def test_fallback_parses_real_dimensions(self):
        """Pillow unavailable, PNG declaring 300×300 → returns (300, 300), no error."""
        from image_generation.validation import validate_image_bytes
        from unittest.mock import patch
        data = _fallback_png_bytes(300, 300)
        with patch.dict("sys.modules", {"PIL": None, "PIL.Image": None}):
            result = validate_image_bytes(data)
        self.assertEqual(result, (300, 300))


if __name__ == "__main__":
    unittest.main(verbosity=2)
