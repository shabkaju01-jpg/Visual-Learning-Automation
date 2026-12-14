"""
tests/phase1/test_image_service.py

Unit tests for ImageGenerationService with mocked providers.
No real network calls or file-system side effects outside of tmp dirs.
"""
from __future__ import annotations

import base64
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

_WORKTREE = Path(__file__).resolve().parent.parent.parent
if str(_WORKTREE) not in sys.path:
    sys.path.insert(0, str(_WORKTREE))

from image_generation.config import ImageGenerationConfig
from image_generation.exceptions import (
    GeminiAPIError,
    GeminiRateLimitError,
    ImageGenerationError,
)
from image_generation.service import ImageGenerationService

_MIN_SIZE = 4096


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_config(api_key: str | None = "test-key") -> ImageGenerationConfig:
    return ImageGenerationConfig(
        api_key=api_key,
        model="gemini-nano-banana-3",
        image_size="1K",
        aspect_ratio="4:3",
        max_retries=0,  # no retries in service tests — avoids sleep()
        request_timeout_secs=90,
        total_timeout_secs=300,
    )


def _make_png(size: int = _MIN_SIZE) -> bytes:
    """Return bytes that pass ImageValidationService.validate() — PNG magic + correct dimensions."""
    magic = b"\x89PNG\r\n\x1a\n"
    # Minimal IHDR: 256×256
    ihdr_data = struct.pack(">IIBBBBB", 256, 256, 8, 2, 0, 0, 0)
    ihdr_len = struct.pack(">I", len(ihdr_data))
    ihdr_crc = b"\x00\x00\x00\x00"
    ihdr = ihdr_len + b"IHDR" + ihdr_data + ihdr_crc
    header = magic + ihdr
    if len(header) < size:
        header = header + b"\x00" * (size - len(header))
    return header


def _make_provider(prompts_success: list[bool], png_bytes=None) -> MagicMock:
    """Return a mock provider whose generate() succeeds or raises per *prompts_success*."""
    if png_bytes is None:
        png_bytes = _make_png()
    provider = MagicMock()
    provider.provider_name = "mock_provider"
    call_index = [0]

    def _generate(prompt, index, timeout=90.0):
        idx = call_index[0]
        call_index[0] += 1
        if idx < len(prompts_success) and prompts_success[idx]:
            return png_bytes
        raise GeminiAPIError("Mock generation failure", status_code=500)

    provider.generate.side_effect = _generate
    return provider


def _build_request(prompts: list[str], provider: str = "gemini") -> dict:
    return {
        "image_provider": provider,
        "content": {
            "illustration_prompts": prompts,
        },
    }


# ---------------------------------------------------------------------------
# Tests: all prompts succeed
# ---------------------------------------------------------------------------

class TestAllPromptsSucceed(unittest.TestCase):

    def test_all_ok_mode_is_provider_name(self):
        """All prompts succeed with mocked provider → mode equals provider_name."""
        prompts = ["Prompt A", "Prompt B"]
        provider = _make_provider([True, True])
        config = _make_config()

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            svc = ImageGenerationService(config=config)

            # Patch _make_provider to return our mock
            with patch.object(svc, "_make_provider", return_value=provider):
                request = _build_request(prompts)
                result = svc.run(request, folder)

        self.assertEqual(result["image_generation_mode"], "mock_provider")
        self.assertEqual(len(result["image_filenames"]), 2)

    def test_all_ok_metadata_records_ok_status(self):
        """Manifest data records 'ok' for every image when all succeed."""
        prompts = ["Prompt 1", "Prompt 2", "Prompt 3"]
        provider = _make_provider([True, True, True])
        config = _make_config()

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            svc = ImageGenerationService(config=config)
            with patch.object(svc, "_make_provider", return_value=provider):
                result = svc.run(_build_request(prompts), folder)

        manifest = result["manifest_data"]
        self.assertIsNotNone(manifest)
        for img in manifest["images"]:
            self.assertEqual(img["status"], "ok", f"Expected ok, got {img['status']} for index {img['index']}")

    def test_image_files_written_to_folder(self):
        """Generated image files are saved to the output folder."""
        prompts = ["A", "B"]
        provider = _make_provider([True, True])
        config = _make_config()

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            svc = ImageGenerationService(config=config)
            with patch.object(svc, "_make_provider", return_value=provider):
                result = svc.run(_build_request(prompts), folder)

            for fname in result["image_filenames"]:
                self.assertTrue((folder / fname).exists(), f"{fname} not found in {folder}")


# ---------------------------------------------------------------------------
# Tests: partial failure
# ---------------------------------------------------------------------------

class TestPartialFailure(unittest.TestCase):

    def test_one_failure_gives_partial_mode(self):
        """One prompt fails → mode is 'partial', others are saved."""
        prompts = ["Good 1", "Bad 2", "Good 3"]
        provider = _make_provider([True, False, True])
        config = _make_config()

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            svc = ImageGenerationService(config=config)
            with patch.object(svc, "_make_provider", return_value=provider):
                result = svc.run(_build_request(prompts), folder)

        self.assertEqual(result["image_generation_mode"], "partial")
        # Two images succeeded
        self.assertEqual(len(result["image_filenames"]), 2)

    def test_partial_manifest_has_mixed_statuses(self):
        prompts = ["OK", "FAIL"]
        provider = _make_provider([True, False])
        config = _make_config()

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            svc = ImageGenerationService(config=config)
            with patch.object(svc, "_make_provider", return_value=provider):
                result = svc.run(_build_request(prompts), folder)

        statuses = [img["status"] for img in result["manifest_data"]["images"]]
        self.assertIn("ok", statuses)
        self.assertIn("failed", statuses)


# ---------------------------------------------------------------------------
# Tests: NullImageProvider path → no image_generation_mode in result
# ---------------------------------------------------------------------------

class TestNullImageProviderPath(unittest.TestCase):

    def test_provider_none_no_mode_in_result(self):
        """Short-circuit when image_provider is None → no image_generation_mode key."""
        config = _make_config()
        svc = ImageGenerationService(config=config)
        with tempfile.TemporaryDirectory() as tmp:
            result = svc.run({"content": {"illustration_prompts": ["p1"]}}, Path(tmp))
        self.assertNotIn("image_generation_mode", result)
        self.assertEqual(result["image_filenames"], [])

    def test_provider_none_string_no_mode_in_result(self):
        """Short-circuit when image_provider is 'none' → no image_generation_mode key."""
        config = _make_config()
        svc = ImageGenerationService(config=config)
        with tempfile.TemporaryDirectory() as tmp:
            result = svc.run(
                {"image_provider": "none", "content": {"illustration_prompts": ["p1"]}},
                Path(tmp),
            )
        self.assertNotIn("image_generation_mode", result)

    def test_null_provider_raises_image_generation_error(self):
        """NullImageProvider.generate() always raises ImageGenerationError."""
        from image_generation.providers.null_provider import NullImageProvider
        provider = NullImageProvider()
        with self.assertRaises(ImageGenerationError):
            provider.generate("any prompt", 1)

    def test_null_provider_name(self):
        from image_generation.providers.null_provider import NullImageProvider
        self.assertEqual(NullImageProvider().provider_name, "null")


# ---------------------------------------------------------------------------
# Tests: ManualImageProvider
# ---------------------------------------------------------------------------

class TestManualImageProvider(unittest.TestCase):

    def _png_b64(self) -> str:
        return base64.b64encode(_make_png()).decode()

    def test_manual_provider_returns_supplied_bytes(self):
        """ManualImageProvider with valid PNG bytes → returns supplied bytes."""
        from image_generation.providers.manual import ManualImageProvider
        raw = _make_png()
        b64 = base64.b64encode(raw).decode()
        provider = ManualImageProvider([b64])
        result = provider.generate("prompt", 1)
        self.assertEqual(result, raw)

    def test_manual_provider_name(self):
        from image_generation.providers.manual import ManualImageProvider
        raw = _make_png()
        b64 = base64.b64encode(raw).decode()
        provider = ManualImageProvider([b64])
        self.assertEqual(provider.provider_name, "manual")

    def test_manual_provider_multiple_images(self):
        from image_generation.providers.manual import ManualImageProvider
        raw1 = _make_png()
        raw2 = _make_png(size=5000)
        images = [base64.b64encode(raw1).decode(), base64.b64encode(raw2).decode()]
        provider = ManualImageProvider(images)
        self.assertEqual(provider.generate("p", 1), raw1)
        self.assertEqual(provider.generate("p", 2), raw2)

    def test_manual_service_run_produces_manual_mode(self):
        """ImageGenerationService with manual provider → mode 'manual'."""
        raw = _make_png()
        b64 = base64.b64encode(raw).decode()
        request = {
            "image_provider": "manual",
            "manual_images": [b64],
            "content": {"illustration_prompts": ["A prompt"]},
        }
        config = _make_config()
        svc = ImageGenerationService(config=config)
        with tempfile.TemporaryDirectory() as tmp:
            result = svc.run(request, Path(tmp))
        self.assertEqual(result["image_generation_mode"], "manual")
        self.assertEqual(len(result["image_filenames"]), 1)


# ---------------------------------------------------------------------------
# Tests: Budget exceeded
# ---------------------------------------------------------------------------

class TestBudgetExceeded(unittest.TestCase):

    def test_budget_exceeded_marks_remaining_as_failed(self):
        """When total budget is exceeded, remaining images are marked generation_budget_exceeded.

        We mock time.monotonic so that elapsed time jumps after the first call,
        forcing the budget guard to trigger on the second prompt.
        """
        config = ImageGenerationConfig(
            api_key="test-key",
            model="gemini-nano-banana-3",
            image_size="1K",
            aspect_ratio="4:3",
            max_retries=0,
            request_timeout_secs=90,
            total_timeout_secs=1,  # 1-second budget
        )
        prompts = ["A", "B", "C"]
        provider = _make_provider([True, True, True])
        svc = ImageGenerationService(config=config)

        # time.monotonic() returns: 0.0 at start, then 999.0 at every subsequent call
        # This means elapsed > 1 on the first check in the loop (after start is set to 0.0)
        # but we need: start_time = t[0], first loop check: t[1] - t[0] = 999 - 0 = 999 > 1
        _mono_calls = [0]
        _times = [0.0, 999.0, 999.0, 999.0, 999.0]

        def _fake_monotonic():
            idx = _mono_calls[0]
            _mono_calls[0] += 1
            return _times[min(idx, len(_times) - 1)]

        import time as _time_mod
        with patch.object(svc, "_make_provider", return_value=provider):
            with patch.object(_time_mod, "monotonic", side_effect=_fake_monotonic):
                with tempfile.TemporaryDirectory() as tmp:
                    result = svc.run(_build_request(prompts), Path(tmp))

        # All images should be budget_exceeded (budget fired on first check)
        budget_exceeded = [
            img for img in result["manifest_data"]["images"]
            if img.get("reason") == "generation_budget_exceeded"
        ]
        self.assertGreater(len(budget_exceeded), 0, "Expected at least one budget_exceeded image")
        self.assertEqual(len(budget_exceeded), len(prompts), "All prompts should be budget_exceeded")


# ---------------------------------------------------------------------------
# Tests: short-circuit when image_provider is None
# ---------------------------------------------------------------------------

class TestShortCircuitNoProvider(unittest.TestCase):

    def test_no_image_provider_key_gives_no_mode(self):
        """When request has no image_provider key, no image_generation_mode in result."""
        config = _make_config()
        svc = ImageGenerationService(config=config)
        with tempfile.TemporaryDirectory() as tmp:
            result = svc.run(
                {"content": {"illustration_prompts": ["p"]}},
                Path(tmp),
            )
        self.assertNotIn("image_generation_mode", result)
        self.assertEqual(result["image_filenames"], [])
        self.assertIsNone(result["manifest_data"])

    def test_provider_none_string_gives_no_mode(self):
        config = _make_config()
        svc = ImageGenerationService(config=config)
        with tempfile.TemporaryDirectory() as tmp:
            result = svc.run(
                {"image_provider": "none", "content": {"illustration_prompts": ["p"]}},
                Path(tmp),
            )
        self.assertNotIn("image_generation_mode", result)


# ---------------------------------------------------------------------------
# Tests: Per-request timeout formula (R5-05)
# ---------------------------------------------------------------------------

class TestPerRequestTimeout(unittest.TestCase):

    def test_budget_exhausted_before_first_image(self):
        """With total_budget_secs=0, all prompts are marked generation_budget_exceeded."""
        config = ImageGenerationConfig(
            api_key="test-key",
            model="gemini-nano-banana-3",
            image_size="1K",
            aspect_ratio="4:3",
            max_retries=0,
            request_timeout_secs=90,
            total_timeout_secs=0,
            budget_secs=0,
        )
        prompts = ["A", "B", "C"]
        provider = _make_provider([True, True, True])
        svc = ImageGenerationService(config=config)

        with patch.object(svc, "_make_provider", return_value=provider):
            with tempfile.TemporaryDirectory() as tmp:
                result = svc.run(_build_request(prompts), Path(tmp))

        budget_exceeded = [
            img for img in result["manifest_data"]["images"]
            if img.get("reason") == "generation_budget_exceeded"
        ]
        self.assertEqual(len(budget_exceeded), 3, "All 3 prompts should be budget_exceeded")
        self.assertEqual(result["image_filenames"], [])

    def test_budget_exhausted_after_one_image(self):
        """Mock first image taking 200s, budget=210s → second image budget_exceeded."""
        import time as _time_mod
        config = ImageGenerationConfig(
            api_key="test-key",
            model="gemini-nano-banana-3",
            image_size="1K",
            aspect_ratio="4:3",
            max_retries=0,
            request_timeout_secs=90,
            total_timeout_secs=210,
            budget_secs=210,
        )
        prompts = ["A", "B"]
        provider = _make_provider([True, True])
        svc = ImageGenerationService(config=config)

        # time.monotonic: start=0, first budget check=0 (ok), after first generate=200
        # second budget check: elapsed=200, remaining=10, still > 0
        # but we want second prompt to be budget_exceeded:
        # make elapsed=211 on second budget check → remaining < 0
        _calls = [0]
        _times = [0.0, 0.0, 211.0, 211.0, 211.0]

        def _fake_mono():
            idx = _calls[0]
            _calls[0] += 1
            return _times[min(idx, len(_times) - 1)]

        with patch.object(svc, "_make_provider", return_value=provider):
            with patch.object(_time_mod, "monotonic", side_effect=_fake_mono):
                with tempfile.TemporaryDirectory() as tmp:
                    result = svc.run(_build_request(prompts), Path(tmp))

        # First image may succeed, second should be budget_exceeded
        budget_exceeded = [
            img for img in result["manifest_data"]["images"]
            if img.get("reason") == "generation_budget_exceeded"
        ]
        self.assertGreaterEqual(len(budget_exceeded), 1, "At least one image should be budget_exceeded")

    def test_per_request_timeout_calculated_correctly(self):
        """3 prompts, 60s budget, 0 elapsed for first prompt → min(config.timeout=90, 60/3=20) = 20s."""
        import time as _time_mod
        config = ImageGenerationConfig(
            api_key="test-key",
            model="gemini-nano-banana-3",
            image_size="1K",
            aspect_ratio="4:3",
            max_retries=0,
            request_timeout_secs=90,
            total_timeout_secs=60,
            budget_secs=60,
        )
        prompts = ["A", "B", "C"]
        captured_timeouts = []

        def _generate_capture(prompt, index, timeout=90.0):
            captured_timeouts.append(timeout)
            return _make_png()

        provider = MagicMock()
        provider.provider_name = "mock_provider"
        provider.generate.side_effect = _generate_capture

        svc = ImageGenerationService(config=config)

        # All monotonic calls return 0.0 (no elapsed time), so:
        # prompt 1: remaining_budget=60, remaining_prompts=3 → min(90, 60/3)=20
        # prompt 2: remaining_budget=60, remaining_prompts=2 → min(90, 60/2)=30
        # prompt 3: remaining_budget=60, remaining_prompts=1 → min(90, 60/1)=60 (capped at config 90)
        with patch.object(svc, "_make_provider", return_value=provider):
            with patch.object(_time_mod, "monotonic", return_value=0.0):
                with tempfile.TemporaryDirectory() as tmp:
                    svc.run(_build_request(prompts), Path(tmp))

        self.assertEqual(len(captured_timeouts), 3)
        # First prompt: 3 remaining, 60s budget → 60/3 = 20
        self.assertAlmostEqual(captured_timeouts[0], 20.0, places=5,
                               msg=f"First timeout: expected 20.0, got {captured_timeouts[0]}")
        # Second prompt: 2 remaining, 60s budget → 60/2 = 30
        self.assertAlmostEqual(captured_timeouts[1], 30.0, places=5,
                               msg=f"Second timeout: expected 30.0, got {captured_timeouts[1]}")
        # Third prompt: 1 remaining, 60s budget → min(90, 60/1) = 60
        self.assertAlmostEqual(captured_timeouts[2], 60.0, places=5,
                               msg=f"Third timeout: expected 60.0, got {captured_timeouts[2]}")

    def test_timeout_respects_remaining_budget(self):
        """1 prompt left, 10s remaining, config.timeout=60 → min(60, 10/1) = 10s timeout."""
        import time as _time_mod
        config = ImageGenerationConfig(
            api_key="test-key",
            model="gemini-nano-banana-3",
            image_size="1K",
            aspect_ratio="4:3",
            max_retries=0,
            request_timeout_secs=60,
            total_timeout_secs=100,
            budget_secs=100,
        )
        prompts = ["only one"]
        captured_timeouts = []

        def _generate_capture(prompt, index, timeout=60.0):
            captured_timeouts.append(timeout)
            return _make_png()

        provider = MagicMock()
        provider.provider_name = "mock_provider"
        provider.generate.side_effect = _generate_capture

        svc = ImageGenerationService(config=config)

        # Monotonic: start=0, check for first prompt: elapsed=90 → remaining=10
        _calls = [0]
        _times = [0.0, 90.0]

        def _fake_mono():
            idx = _calls[0]
            _calls[0] += 1
            return _times[min(idx, len(_times) - 1)]

        with patch.object(svc, "_make_provider", return_value=provider):
            with patch.object(_time_mod, "monotonic", side_effect=_fake_mono):
                with tempfile.TemporaryDirectory() as tmp:
                    svc.run(_build_request(prompts), Path(tmp))

        self.assertEqual(len(captured_timeouts), 1)
        self.assertAlmostEqual(captured_timeouts[0], 10.0, places=5,
                               msg=f"Expected timeout=10.0, got {captured_timeouts[0]}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
