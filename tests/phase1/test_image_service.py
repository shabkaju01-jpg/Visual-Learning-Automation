"""
tests/phase1/test_image_service.py

Unit tests for ImageGenerationService with mocked providers.
No real network calls or file-system side effects outside of tmp dirs.
"""
from __future__ import annotations

import base64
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
    GeminiTimeoutError,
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
        model="gemini-nano-banana-2.1",
        image_size="1K",
        aspect_ratio="4:3",
        max_retries=0,  # no retries in service tests — avoids sleep()
        request_timeout_secs=90,
        total_timeout_secs=300,
    )


def _make_png(size: int = _MIN_SIZE) -> bytes:
    """Return a genuine decodable PNG (Pillow-generated) padded to at least *size* bytes.

    Uses Pillow to generate a real 300×300 RGB image so it passes
    ImageValidationService.validate() which now performs full Pillow decode.
    """
    from PIL import Image
    from io import BytesIO
    buf = BytesIO()
    img = Image.new("RGB", (300, 300), color=(72, 199, 142))
    img.save(buf, format="PNG")
    data = buf.getvalue()
    if len(data) < size:
        # Pad by appending trailing null bytes; Pillow ignores trailing data after IEND.
        data = data + b"\x00" * (size - len(data))
    return data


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
            model="gemini-nano-banana-2.1",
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
            model="gemini-nano-banana-2.1",
            image_size="1K",
            aspect_ratio="4:3",
            max_retries=0,
            request_timeout_secs=90,
            total_timeout_secs=0,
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
            model="gemini-nano-banana-2.1",
            image_size="1K",
            aspect_ratio="4:3",
            max_retries=0,
            request_timeout_secs=90,
            total_timeout_secs=210,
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
            model="gemini-nano-banana-2.1",
            image_size="1K",
            aspect_ratio="4:3",
            max_retries=0,
            request_timeout_secs=90,
            total_timeout_secs=60,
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
            model="gemini-nano-banana-2.1",
            image_size="1K",
            aspect_ratio="4:3",
            max_retries=0,
            request_timeout_secs=60,
            total_timeout_secs=100,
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


# ---------------------------------------------------------------------------
# Tests: Fix 2 — GEMINI_IMAGE_TOTAL_TIMEOUT_SECS controls deadline
# ---------------------------------------------------------------------------

class TestTotalTimeoutEnvVar(unittest.TestCase):

    def test_total_timeout_env_var_controls_deadline(self):
        """GEMINI_IMAGE_TOTAL_TIMEOUT_SECS=5 → config.total_timeout_secs == 5."""
        import os
        from image_generation.config import _load_config
        with patch.dict(os.environ, {"GEMINI_IMAGE_TOTAL_TIMEOUT_SECS": "5"}, clear=False):
            config = _load_config()
        self.assertEqual(config.total_timeout_secs, 5)

    def test_total_timeout_default_is_240(self):
        """Without env var set, default total_timeout_secs == 240."""
        import os
        from image_generation.config import _load_config
        env = {k: v for k, v in os.environ.items() if k != "GEMINI_IMAGE_TOTAL_TIMEOUT_SECS"}
        with patch.dict(os.environ, env, clear=True):
            config = _load_config()
        self.assertEqual(config.total_timeout_secs, 240)


# ---------------------------------------------------------------------------
# Tests: Fix 3 — Deadline enforced across retry backoff
# ---------------------------------------------------------------------------

class TestDeadlineEnforcedDuringRetry(unittest.TestCase):

    def test_budget_exhausted_during_retry_backoff(self):
        """Deadline expires during backoff sleep → no further SDK calls, GeminiTimeoutError raised.

        The image result is marked 'failed' (not generation_budget_exceeded) because the
        exception propagates from _call_with_retry and is caught by ImageGenerationError handler.
        """
        import time as _time_mod
        config = ImageGenerationConfig(
            api_key="test-key",
            model="gemini-nano-banana-2.1",
            image_size="1K",
            aspect_ratio="4:3",
            max_retries=2,  # allow retries
            request_timeout_secs=90,
            total_timeout_secs=100,
        )
        prompts = ["A"]
        call_count = [0]

        def _generate_rate_limit(prompt, index, timeout=90.0):
            call_count[0] += 1
            raise GeminiRateLimitError("rate limited")

        provider = MagicMock()
        provider.provider_name = "mock_provider"
        provider.generate.side_effect = _generate_rate_limit

        svc = ImageGenerationService(config=config)

        # Monotonic sequence (Revision 8 call order):
        # [0] deadline computation: deadline = 0.0 + 100 = 100.0
        # [1] budget check: 100.0 - 0.0 = 100.0 > 0  → OK
        # [2] per_request_timeout: 100.0 - 0.0 = 100.0 → 100.0 / 1 = 100 (capped at 90)
        # [3] attempt 0 remaining_at_call: 100.0 - 0.0 = 100 → SDK call made (rate limited)
        # [4] pre-sleep deadline check: 100.0 - 999.0 = -899 ≤ 0
        #   → GeminiTimeoutError raised (deadline exceeded during retry backoff)
        _calls = [0]
        _times = [0.0, 0.0, 0.0, 0.0, 999.0, 999.0]

        def _fake_mono():
            idx = _calls[0]
            _calls[0] += 1
            return _times[min(idx, len(_times) - 1)]

        slept = []
        with patch.object(svc, "_make_provider", return_value=provider):
            with patch.object(_time_mod, "monotonic", side_effect=_fake_mono):
                with patch.object(_time_mod, "sleep", side_effect=lambda s: slept.append(s)):
                    with tempfile.TemporaryDirectory() as tmp:
                        result = svc.run(_build_request(prompts), Path(tmp))

        # Only one SDK call was made (before deadline expired during backoff)
        self.assertEqual(call_count[0], 1, "Only 1 SDK call should have been made before deadline expired")
        # No sleep was called (deadline expired before sleeping)
        self.assertEqual(slept, [], "time.sleep should not have been called when deadline already expired")
        # The image is marked failed
        images = result["manifest_data"]["images"]
        self.assertEqual(len(images), 1)
        self.assertEqual(images[0]["status"], "failed")

    def test_backoff_capped_to_remaining_budget(self):
        """2s remaining, 8s backoff → time.sleep called with ≤ 2s."""
        import time as _time_mod
        config = ImageGenerationConfig(
            api_key="test-key",
            model="gemini-nano-banana-2.1",
            image_size="1K",
            aspect_ratio="4:3",
            max_retries=3,  # allow retries so we reach sleep
            request_timeout_secs=90,
            total_timeout_secs=100,
        )
        prompts = ["A"]
        call_count = [0]

        def _generate_rate_limit(prompt, index, timeout=90.0):
            call_count[0] += 1
            if call_count[0] == 1:
                raise GeminiRateLimitError("rate limited")
            return _make_png()

        provider = MagicMock()
        provider.provider_name = "mock_provider"
        provider.generate.side_effect = _generate_rate_limit

        svc = ImageGenerationService(config=config)

        # Monotonic sequence:
        # [0] deadline = 0.0 + 100 = 100.0
        # [1] budget check: 100.0 - 0.0 > 0 → OK
        # [2] per_request_timeout calc: 100.0 - 0.0 = 100 → min(90, 100) = 90
        # After first generate (rate limit), attempt=0, sleep_secs = min(2^0, 60) = 1
        # [3] deadline check before sleep: 100.0 - 98.0 = 2.0 > 0
        #   actual_sleep = min(1, 2.0) = 1.0  (not capped here since backoff=1 < remaining=2)
        # Let's use attempt=2 (sleep_secs = min(2^2,60)=4) but remaining=2:
        # For that we need: generate called twice, fails both times with rate-limit
        # attempt 0: sleep_secs=1, remaining=5 → sleep 1
        # attempt 1: sleep_secs=2, remaining=5 → sleep 2
        # attempt 2: sleep_secs=4, remaining=2 → sleep min(4,2)=2 ← this is the cap
        # Schedule monotonic:
        # [0] deadline = 0.0 + 100 = 100.0
        # [1] budget check: 100.0 - 0.0 = 100 > 0
        # [2] per_request_timeout: 100.0 - 0.0 = 100 → min(90, 100) = 90
        # [3] before sleep attempt 0: remaining = 100.0 - 95.0 = 5.0; sleep min(1,5)=1
        # [4] after sleep attempt 0: 100.0 - 95.0 = 5.0 > 0 → continue
        # [5] before sleep attempt 1: remaining = 100.0 - 95.0 = 5.0; sleep min(2,5)=2
        # [6] after sleep attempt 1: 100.0 - 95.0 = 5.0 > 0 → continue
        # [7] before sleep attempt 2: remaining = 100.0 - 98.0 = 2.0; sleep min(4,2)=2 ← cap
        # [8] after sleep attempt 2: 100.0 - 98.0 = 2.0 > 0 → continue → generate succeeds

        # make generate fail 3 times then succeed
        call_count[0] = 0

        def _generate_fail_3(prompt, index, timeout=90.0):
            call_count[0] += 1
            if call_count[0] <= 3:
                raise GeminiRateLimitError("rate limited")
            return _make_png()

        provider.generate.side_effect = _generate_fail_3

        _calls = [0]
        # [0]=0, [1]=0, [2]=0, [3]=95, [4]=95, [5]=95, [6]=95, [7]=98, [8]=98, [9+]=98
        _times = [0.0, 0.0, 0.0, 95.0, 95.0, 95.0, 95.0, 98.0, 98.0, 98.0]

        def _fake_mono():
            idx = _calls[0]
            _calls[0] += 1
            return _times[min(idx, len(_times) - 1)]

        slept = []
        with patch.object(svc, "_make_provider", return_value=provider):
            with patch.object(_time_mod, "monotonic", side_effect=_fake_mono):
                with patch.object(_time_mod, "sleep", side_effect=lambda s: slept.append(s)):
                    with tempfile.TemporaryDirectory() as tmp:
                        svc.run(_build_request(prompts), Path(tmp))

        self.assertGreater(len(slept), 0, "Expected at least one sleep call")
        # The last sleep before deadline cap: remaining=2, backoff=4 → sleep 2
        self.assertLessEqual(slept[-1], 2.0 + 0.001,
                             f"Last sleep should be capped to remaining budget ≤2s, got {slept[-1]}")

    def test_no_sdk_call_after_deadline(self):
        """Deadline already expired at start of second image → provider.generate called exactly once."""
        import time as _time_mod
        config = ImageGenerationConfig(
            api_key="test-key",
            model="gemini-nano-banana-2.1",
            image_size="1K",
            aspect_ratio="4:3",
            max_retries=0,
            request_timeout_secs=90,
            total_timeout_secs=100,
        )
        prompts = ["A", "B"]

        provider = MagicMock()
        provider.provider_name = "mock_provider"
        provider.generate.return_value = _make_png()

        svc = ImageGenerationService(config=config)

        # Monotonic (Revision 8 call order):
        # [0] deadline = 0.0 + 100 = 100.0
        # [1] first prompt budget check: 100.0 - 0.0 = 100 > 0 → OK
        # [2] first prompt per_request_timeout: 100.0 - 0.0 = 100 → min(90, 100/2)=50
        # [3] first prompt attempt 0 remaining_at_call: SDK call succeeds
        # [4] second prompt budget check: 100.0 - 999.0 = -899 ≤ 0 → budget exceeded
        _calls = [0]
        _times = [0.0, 0.0, 0.0, 0.0, 999.0, 999.0]

        def _fake_mono():
            idx = _calls[0]
            _calls[0] += 1
            return _times[min(idx, len(_times) - 1)]

        with patch.object(svc, "_make_provider", return_value=provider):
            with patch.object(_time_mod, "monotonic", side_effect=_fake_mono):
                with tempfile.TemporaryDirectory() as tmp:
                    result = svc.run(_build_request(prompts), Path(tmp))

        # Only 1 SDK call (for the first image)
        self.assertEqual(provider.generate.call_count, 1,
                         f"Expected 1 SDK call, got {provider.generate.call_count}")
        # First image succeeds, second is budget_exceeded
        images = result["manifest_data"]["images"]
        self.assertEqual(images[0]["status"], "ok")
        self.assertEqual(images[1]["status"], "failed")
        self.assertEqual(images[1]["reason"], "generation_budget_exceeded")


# ---------------------------------------------------------------------------
# Tests: Revision 8 — retry timeout recalculated from the remaining deadline
# ---------------------------------------------------------------------------

class TestRetryTimeoutRecalculation(unittest.TestCase):
    """Fix 2: every retry attempt must recompute its timeout from the remaining budget."""

    def test_retry_timeout_recalculated(self):
        """Original timeout 90s; ~70s elapsed by the second attempt → generate called
        with a timeout < 90 (recomputed from the remaining deadline)."""
        import time as _time_mod
        config = ImageGenerationConfig(
            api_key="test-key",
            model="gemini-nano-banana-2.1",
            image_size="1K",
            aspect_ratio="4:3",
            max_retries=1,
            request_timeout_secs=90,
            total_timeout_secs=100,
        )
        captured_timeouts = []
        calls = [0]

        def _generate(prompt, index, timeout=90.0):
            calls[0] += 1
            captured_timeouts.append(timeout)
            if calls[0] == 1:
                raise GeminiTimeoutError("sdk request timed out")
            return _make_png()

        provider = MagicMock()
        provider.provider_name = "mock_provider"
        provider.generate.side_effect = _generate

        svc = ImageGenerationService(config=config)

        # Monotonic sequence inside _call_with_retry:
        # [0] attempt 0 remaining_at_call: 100 - 0 = 100 → call_timeout = min(90, 100) = 90
        # [1] pre-sleep deadline check:   100 - 70 = 30 → sleep capped
        # [2] post-sleep deadline check:  100 - 70 = 30 → still inside deadline
        # [3] attempt 1 remaining_at_call: 100 - 70 = 30 → call_timeout = min(90, 30) = 30
        _idx = [0]
        _times = [0.0, 70.0, 70.0, 70.0]

        def _fake_mono():
            i = _idx[0]
            _idx[0] += 1
            return _times[min(i, len(_times) - 1)]

        with patch.object(_time_mod, "monotonic", side_effect=_fake_mono):
            with patch.object(_time_mod, "sleep", side_effect=lambda s: None):
                result = svc._call_with_retry(provider, "A", 1, timeout=90.0, deadline=100.0)

        self.assertIsInstance(result, bytes, "A successful retry must return image bytes")
        self.assertEqual(len(captured_timeouts), 2, "provider.generate must be called twice")
        self.assertAlmostEqual(captured_timeouts[0], 90.0, places=5)
        self.assertLess(
            captured_timeouts[1], 90.0,
            f"Second attempt timeout must be recomputed below 90s, got {captured_timeouts[1]}",
        )
        self.assertAlmostEqual(captured_timeouts[1], 30.0, places=5)

    def test_no_sdk_call_when_deadline_passed_on_retry(self):
        """Deadline expires between attempts → provider.generate called exactly once
        and GeminiTimeoutError propagates from _call_with_retry."""
        import time as _time_mod
        config = ImageGenerationConfig(
            api_key="test-key",
            model="gemini-nano-banana-2.1",
            image_size="1K",
            aspect_ratio="4:3",
            max_retries=2,
            request_timeout_secs=90,
            total_timeout_secs=100,
        )
        provider = MagicMock()
        provider.provider_name = "mock_provider"

        def _generate_always_times_out(prompt, index, timeout=90.0):
            raise GeminiTimeoutError("sdk request timed out")

        provider.generate.side_effect = _generate_always_times_out

        svc = ImageGenerationService(config=config)

        # Monotonic sequence:
        # [0] attempt 0 remaining_at_call: 100 - 0 = 100 → SDK call made → timeout raised
        # [1] pre-sleep deadline check:     100 - 999 < 0 → GeminiTimeoutError propagates
        _idx = [0]
        _times = [0.0, 999.0]

        def _fake_mono():
            i = _idx[0]
            _idx[0] += 1
            return _times[min(i, len(_times) - 1)]

        with patch.object(_time_mod, "monotonic", side_effect=_fake_mono):
            with patch.object(_time_mod, "sleep", side_effect=lambda s: None):
                with self.assertRaises(GeminiTimeoutError):
                    svc._call_with_retry(provider, "A", 1, timeout=90.0, deadline=100.0)

        self.assertEqual(
            provider.generate.call_count, 1,
            "No SDK call may be started after the deadline has passed",
        )

    def test_timeout_during_final_retry(self):
        """Deadline passes mid-sequence → GeminiTimeoutError raised for that image,
        while images already generated successfully are preserved."""
        import time as _time_mod
        config = ImageGenerationConfig(
            api_key="test-key",
            model="gemini-nano-banana-2.1",
            image_size="1K",
            aspect_ratio="4:3",
            max_retries=1,
            request_timeout_secs=90,
            total_timeout_secs=100,
        )
        prompts = ["A", "B"]
        state = {"t": 0.0}
        calls = [0]

        def _generate(prompt, index, timeout=90.0):
            calls[0] += 1
            if index == 1:
                png = _make_png()
                # First image succeeded after ~60s of wall-clock time
                state["t"] = 60.0
                return png
            # Second image: SDK times out, and the deadline expires mid-retry
            state["t"] = 1000.0
            raise GeminiTimeoutError("sdk request timed out")

        provider = MagicMock()
        provider.provider_name = "mock_provider"
        provider.generate.side_effect = _generate

        svc = ImageGenerationService(config=config)

        with patch.object(svc, "_make_provider", return_value=provider):
            with patch.object(_time_mod, "monotonic", side_effect=lambda: state["t"]):
                with patch.object(_time_mod, "sleep", side_effect=lambda s: None):
                    with tempfile.TemporaryDirectory() as tmp:
                        folder = Path(tmp)
                        result = svc.run(_build_request(prompts), folder)
                        first_image = folder / "illustration_1.png"
                        # Assert inside the temp dir's lifetime
                        self.assertTrue(first_image.exists(),
                                        "The earlier successful image file must remain on disk")

        self.assertEqual(calls[0], 2, "Two SDK calls expected: one per prompt")
        self.assertEqual(result["image_generation_mode"], "partial")
        self.assertEqual(len(result["image_filenames"]), 1,
                         "The earlier successful image must be preserved")
        images = result["manifest_data"]["images"]
        self.assertEqual(images[0]["status"], "ok")
        self.assertEqual(images[1]["status"], "failed")
        self.assertIn("deadline", str(images[1]["reason"]).lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
