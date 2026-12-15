"""
tests/phase1/test_gemini_provider.py

Unit tests for GeminiImageProvider with fully mocked google-genai SDK.
No real network calls are made.
"""
from __future__ import annotations

import base64
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

# Ensure the worktree root is on sys.path so imports resolve
_WORKTREE = Path(__file__).resolve().parent.parent.parent
if str(_WORKTREE) not in sys.path:
    sys.path.insert(0, str(_WORKTREE))

from image_generation.config import ImageGenerationConfig
from image_generation.exceptions import (
    GeminiAPIError,
    GeminiAuthError,
    GeminiBillingError,
    GeminiRateLimitError,
    GeminiTimeoutError,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_config(api_key="test-key-abc") -> ImageGenerationConfig:
    return ImageGenerationConfig(
        api_key=api_key,
        model="gemini-nano-banana-2.1",
        image_size="1K",
        aspect_ratio="4:3",
        max_retries=3,
        request_timeout_secs=90,
        total_timeout_secs=300,
    )


def _valid_png_bytes(size: int = 8192) -> bytes:
    """Return a minimal valid PNG byte string with correct magic and padded to *size* bytes."""
    # PNG magic + IHDR chunk (13 bytes payload: 4 width, 4 height, 1 bit depth, ...)
    # We just need magic bytes + enough padding to pass the 4096-byte size check.
    header = b"\x89PNG\r\n\x1a\n"  # 8-byte PNG signature
    padding = b"\x00" * (size - len(header))
    return header + padding


def _valid_png_base64(size: int = 8192) -> str:
    return base64.b64encode(_valid_png_bytes(size)).decode()


class _FakeSDKException(Exception):
    """Minimal stand-in for google.api_core or genai HTTP exceptions."""
    def __init__(self, msg, status_code=None):
        super().__init__(msg)
        self.status_code = status_code


def _genai_types_stub():
    """Minimal google.genai.types stand-in exposing HttpOptions/HttpRetryOptions."""
    types_mod = types.ModuleType("google.genai.types")

    class HttpOptions:
        def __init__(self, timeout=None, retry_options=None):
            self.timeout = timeout
            self.retry_options = retry_options

    class HttpRetryOptions:
        def __init__(self, attempts=None):
            self.attempts = attempts

    types_mod.HttpOptions = HttpOptions
    types_mod.HttpRetryOptions = HttpRetryOptions
    return types_mod


def _build_mock_genai(output_data: bytes | None = None, side_effect=None):
    """Return a mock google.genai module suitable for injection into sys.modules.

    Parameters
    ----------
    output_data : bytes | None
        Raw bytes that the mock interaction will return as output_image.data
        (after base64-encoding, since the provider calls base64.b64decode on it).
        Pass None to simulate a missing output_image.
    side_effect : Exception | None
        If given, the interactions.create call raises this instead.
    """
    genai_mod = types.ModuleType("google.genai")

    client_instance = MagicMock()

    if side_effect is not None:
        client_instance.interactions.create.side_effect = side_effect
    elif output_data is None:
        # output_image is None → triggers GeminiAPIError
        interaction = MagicMock()
        interaction.output_image = None
        client_instance.interactions.create.return_value = interaction
    else:
        encoded = base64.b64encode(output_data).decode()
        interaction = MagicMock()
        interaction.output_image = MagicMock()
        interaction.output_image.data = encoded
        client_instance.interactions.create.return_value = interaction

    client_cls = MagicMock(return_value=client_instance)
    genai_mod.Client = client_cls
    genai_mod.types = _genai_types_stub()

    # Wrap in google package stub so "from google import genai" works
    google_mod = types.ModuleType("google")
    google_mod.genai = genai_mod
    return google_mod, genai_mod


def _install_genai(output_data=None, side_effect=None):
    """Inject fake google / google.genai into sys.modules and return a cleanup callable."""
    google_mod, genai_mod = _build_mock_genai(output_data=output_data, side_effect=side_effect)
    sys.modules["google"] = google_mod
    sys.modules["google.genai"] = genai_mod
    sys.modules["google.genai.types"] = genai_mod.types
    # Evict the real provider so its deferred import picks up our stub
    sys.modules.pop("image_generation.providers.gemini", None)

    def _cleanup():
        sys.modules.pop("google", None)
        sys.modules.pop("google.genai", None)
        sys.modules.pop("google.genai.types", None)
        sys.modules.pop("image_generation.providers.gemini", None)

    return _cleanup


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestGeminiProviderSuccess(unittest.TestCase):
    """Happy-path: generate() returns valid bytes."""

    def test_generate_returns_bytes(self):
        raw = _valid_png_bytes()
        cleanup = _install_genai(output_data=raw)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config())
            result = provider.generate("An educational diagram", 1)
            self.assertIsInstance(result, bytes)
            self.assertEqual(result, raw)
        finally:
            cleanup()

    def test_generate_provider_name(self):
        raw = _valid_png_bytes()
        cleanup = _install_genai(output_data=raw)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config())
            self.assertEqual(provider.provider_name, "gemini")
        finally:
            cleanup()


class TestInteractionsRequestShapeSdk2(unittest.TestCase):
    """SDK 2.x request shape: client.interactions.create() with image response_format."""

    def test_create_uses_interactions_api_with_image_response_format(self):
        """interactions.create receives model, input, response_format dict and timeout."""
        raw = _valid_png_bytes()
        cleanup = _install_genai(output_data=raw)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            config = _make_config()
            provider = GeminiImageProvider(config)
            provider.generate("An educational diagram", 1, timeout=90.0)

            create_call = provider._client.interactions.create
            self.assertTrue(create_call.called, "interactions.create must be called")
            kwargs = create_call.call_args.kwargs
            self.assertEqual(kwargs.get("model"), config.model)
            self.assertEqual(kwargs.get("input"), "An educational diagram")
            self.assertEqual(
                kwargs.get("response_format"),
                {
                    "type": "image",
                    "mime_type": "image/jpeg",
                    "aspect_ratio": config.aspect_ratio,
                    "image_size": config.image_size,
                },
            )
            self.assertEqual(kwargs.get("timeout"), 90.0)
        finally:
            cleanup()

    def test_create_call_has_no_legacy_or_deprecated_arguments(self):
        """No generate_content/response_modalities/response_mime_type in the call."""
        raw = _valid_png_bytes()
        cleanup = _install_genai(output_data=raw)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config())
            provider.generate("prompt", 1)
            kwargs = provider._client.interactions.create.call_args.kwargs
            self.assertEqual(
                set(kwargs.keys()),
                {"model", "input", "response_format", "timeout"},
                "interactions.create kwargs must be exactly the 2.x image shape",
            )
            # Legacy/deprecated surfaces must never be used.
            self.assertFalse(hasattr(provider._client, "models") and
                             provider._client.models.generate_content.called)
        finally:
            cleanup()

    def test_client_constructed_with_api_key_kwarg(self):
        """genai.Client receives api_key plus the retry/timeout HttpOptions."""
        raw = _valid_png_bytes()
        cleanup = _install_genai(output_data=raw)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            config = _make_config()
            GeminiImageProvider(config)
            client_cls = sys.modules["google.genai"].Client
            self.assertTrue(client_cls.called, "genai.Client must be constructed")
            kwargs = client_cls.call_args.kwargs
            self.assertEqual(set(kwargs.keys()), {"api_key", "http_options"})
            self.assertEqual(kwargs["api_key"], config.api_key)
            http_options = kwargs["http_options"]
            self.assertEqual(http_options.timeout, config.request_timeout_secs * 1000)
            self.assertEqual(http_options.retry_options.attempts, 0)
        finally:
            cleanup()


class TestProviderCallBounded(unittest.TestCase):
    """generate() must return within the caller's per-request timeout."""

    def test_sdk_call_overrun_maps_to_timeout_error(self):
        """A create() that never returns is bounded by generate(timeout)."""
        import time as _time
        google_mod = types.ModuleType("google")
        genai_mod = types.ModuleType("google.genai")
        client_instance = MagicMock()

        def _slow_create(**kwargs):
            _time.sleep(3.0)
            return MagicMock()

        client_instance.interactions.create = MagicMock(side_effect=_slow_create)
        genai_mod.Client = MagicMock(return_value=client_instance)
        genai_mod.types = _genai_types_stub()
        google_mod.genai = genai_mod
        sys.modules["google"] = google_mod
        sys.modules["google.genai"] = genai_mod
        sys.modules["google.genai.types"] = genai_mod.types
        sys.modules.pop("image_generation.providers.gemini", None)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            from image_generation.exceptions import GeminiTimeoutError
            provider = GeminiImageProvider(_make_config())
            started = _time.monotonic()
            with self.assertRaises(GeminiTimeoutError):
                provider.generate("prompt", 1, timeout=0.3)
            elapsed = _time.monotonic() - started
            self.assertLess(elapsed, 2.0, "generate() must bound the SDK call by its timeout")
        finally:
            sys.modules.pop("google", None)
            sys.modules.pop("google.genai", None)
            sys.modules.pop("google.genai.types", None)
            sys.modules.pop("image_generation.providers.gemini", None)


class TestGeminiProviderAuthError(unittest.TestCase):
    """HTTP 403 'Permission denied' (no billing keyword) → GeminiAuthError, no retry."""

    def test_permission_denied_raises_auth_error(self):
        exc = _FakeSDKException("Permission denied", status_code=403)
        cleanup = _install_genai(side_effect=exc)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config())
            with self.assertRaises(GeminiAuthError):
                provider.generate("prompt", 1)
        finally:
            cleanup()

    def test_401_raises_auth_error(self):
        exc = _FakeSDKException("Unauthorized", status_code=401)
        cleanup = _install_genai(side_effect=exc)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config())
            with self.assertRaises(GeminiAuthError):
                provider.generate("prompt", 1)
        finally:
            cleanup()

    def test_permission_denied_does_not_raise_billing_error(self):
        exc = _FakeSDKException("Permission denied: request had insufficient authentication scopes", status_code=403)
        cleanup = _install_genai(side_effect=exc)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config())
            with self.assertRaises(GeminiAuthError):
                provider.generate("prompt", 1)
            # Must NOT raise GeminiBillingError
        finally:
            cleanup()


class TestGeminiProviderBillingError(unittest.TestCase):
    """HTTP 403 with 'billing not enabled' → GeminiBillingError, no retry."""

    def test_billing_not_enabled_403_raises_billing_error(self):
        exc = _FakeSDKException("billing not enabled for this project", status_code=403)
        cleanup = _install_genai(side_effect=exc)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config())
            with self.assertRaises(GeminiBillingError):
                provider.generate("prompt", 1)
        finally:
            cleanup()

    def test_billing_keyword_401_raises_billing_error(self):
        exc = _FakeSDKException("Please enable billing for this project", status_code=401)
        cleanup = _install_genai(side_effect=exc)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config())
            with self.assertRaises(GeminiBillingError):
                provider.generate("prompt", 1)
        finally:
            cleanup()

    def test_upgrade_keyword_429_raises_billing_error(self):
        """'upgrade' with 429 → GeminiBillingError (not GeminiRateLimitError)."""
        exc = _FakeSDKException("Please upgrade your plan to continue", status_code=429)
        cleanup = _install_genai(side_effect=exc)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config())
            with self.assertRaises(GeminiBillingError):
                provider.generate("prompt", 1)
        finally:
            cleanup()


class TestGeminiProviderRateLimitError(unittest.TestCase):
    """HTTP 429 without billing keyword → GeminiRateLimitError."""

    def test_429_no_billing_keyword_raises_rate_limit(self):
        exc = _FakeSDKException("Too Many Requests", status_code=429)
        cleanup = _install_genai(side_effect=exc)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config())
            with self.assertRaises(GeminiRateLimitError):
                provider.generate("prompt", 1)
        finally:
            cleanup()


class TestGeminiProviderTimeoutError(unittest.TestCase):
    """Request timeout → GeminiTimeoutError."""

    def test_timeout_error_raises_gemini_timeout(self):
        exc = TimeoutError("Request timed out")
        cleanup = _install_genai(side_effect=exc)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config())
            with self.assertRaises(GeminiTimeoutError):
                provider.generate("prompt", 1)
        finally:
            cleanup()

    def test_timeout_message_raises_gemini_timeout(self):
        exc = _FakeSDKException("deadline exceeded after 90 seconds", status_code=None)
        cleanup = _install_genai(side_effect=exc)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config())
            with self.assertRaises(GeminiTimeoutError):
                provider.generate("prompt", 1)
        finally:
            cleanup()


class TestGeminiProviderEmptyResponse(unittest.TestCase):
    """Empty response body / output_image is None → GeminiAPIError."""

    def test_output_image_none_raises_api_error(self):
        cleanup = _install_genai(output_data=None)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config())
            with self.assertRaises(GeminiAPIError):
                provider.generate("prompt", 1)
        finally:
            cleanup()

    def test_output_image_data_none_raises_api_error(self):
        """output_image is present but .data is None → GeminiAPIError."""
        google_mod = types.ModuleType("google")
        genai_mod = types.ModuleType("google.genai")
        client_instance = MagicMock()
        interaction = MagicMock()
        interaction.output_image = MagicMock()
        interaction.output_image.data = None
        client_instance.interactions.create.return_value = interaction
        genai_mod.Client = MagicMock(return_value=client_instance)
        genai_mod.types = _genai_types_stub()
        google_mod.genai = genai_mod
        sys.modules["google"] = google_mod
        sys.modules["google.genai"] = genai_mod
        sys.modules.pop("image_generation.providers.gemini", None)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config())
            with self.assertRaises(GeminiAPIError):
                provider.generate("prompt", 1)
        finally:
            sys.modules.pop("google", None)
            sys.modules.pop("google.genai", None)
            sys.modules.pop("google.genai.types", None)
            sys.modules.pop("image_generation.providers.gemini", None)


class TestGeminiProviderNoCandidates(unittest.TestCase):
    """response.candidates missing (SDK returns no image data) → GeminiAPIError."""

    def test_no_output_image_raises_api_error(self):
        """When the interaction has no output_image at all, GeminiAPIError is raised."""
        google_mod = types.ModuleType("google")
        genai_mod = types.ModuleType("google.genai")
        client_instance = MagicMock()
        interaction = MagicMock()
        # Explicitly set output_image to None to simulate missing image data
        interaction.output_image = None
        client_instance.interactions.create.return_value = interaction
        genai_mod.Client = MagicMock(return_value=client_instance)
        genai_mod.types = _genai_types_stub()
        google_mod.genai = genai_mod
        sys.modules["google"] = google_mod
        sys.modules["google.genai"] = genai_mod
        sys.modules.pop("image_generation.providers.gemini", None)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config())
            with self.assertRaises(GeminiAPIError):
                provider.generate("prompt", 1)
        finally:
            sys.modules.pop("google", None)
            sys.modules.pop("google.genai", None)
            sys.modules.pop("google.genai.types", None)
            sys.modules.pop("image_generation.providers.gemini", None)


class TestGeminiProviderEnvIsolation(unittest.TestCase):
    """Tests that require GEMINI_API_KEY absent use patch.dict(os.environ, clear=True)."""

    def test_config_api_key_none_when_env_unset(self):
        """With GEMINI_API_KEY absent from env, config.api_key is None."""
        from image_generation.config import _load_config
        with patch.dict(os.environ, {}, clear=True):
            # Ensure GEMINI_API_KEY is not present
            os.environ.pop("GEMINI_API_KEY", None)
            cfg = _load_config()
            self.assertIsNone(cfg.api_key)

    def test_config_api_key_none_when_env_empty_string(self):
        """With GEMINI_API_KEY='', config.api_key is None."""
        from image_generation.config import _load_config
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            cfg = _load_config()
            self.assertIsNone(cfg.api_key)


# ---------------------------------------------------------------------------
# Tests: SDK 2.x — config model/size surfaces (2.x Interactions enums)
# ---------------------------------------------------------------------------

class TestSdk2ConfigModelAndSizeValidation(unittest.TestCase):
    """GEMINI_IMAGE_MODEL / GEMINI_IMAGE_SIZE validation matches the 2.x enums."""

    def test_8k_image_size_is_invalid_and_resets_to_default(self):
        """8K is not a 2.x image_size value → resets to the default 1K."""
        import os
        from image_generation.config import _load_config
        with patch.dict(os.environ, {"GEMINI_IMAGE_SIZE": "8K"}, clear=True):
            config = _load_config()
        self.assertEqual(config.image_size, "1K")

    def test_512_image_size_is_valid(self):
        """512 is a documented 2.x image_size value and is accepted."""
        import os
        from image_generation.config import _load_config
        with patch.dict(os.environ, {"GEMINI_IMAGE_SIZE": "512"}, clear=True):
            config = _load_config()
        self.assertEqual(config.image_size, "512")

    def test_nano_banana_3_model_is_not_valid_in_2x_and_resets_to_default(self):
        """gemini-nano-banana-3 is absent from the 2.x model enum → default model."""
        import os
        from image_generation.config import _load_config
        with patch.dict(os.environ, {"GEMINI_IMAGE_MODEL": "gemini-nano-banana-3"}, clear=True):
            config = _load_config()
        self.assertEqual(config.model, "gemini-nano-banana-2.1")

    def test_default_model_is_a_verified_2x_enum_id(self):
        """With no GEMINI_IMAGE_MODEL set, the default is gemini-nano-banana-2.1."""
        import os
        from image_generation.config import _load_config
        with patch.dict(os.environ, {}, clear=True):
            config = _load_config()
        self.assertEqual(config.model, "gemini-nano-banana-2.1")


# ---------------------------------------------------------------------------
# Tests: R5-02 — os.environ not mutated; TypeError raises GeminiDependencyError
# ---------------------------------------------------------------------------

class TestConstructorNoEnvMutation(unittest.TestCase):
    """GeminiImageProvider constructor must never write to os.environ."""

    def test_constructor_does_not_mutate_environ(self):
        """When genai.Client raises TypeError, os.environ must be unchanged."""
        google_mod = types.ModuleType("google")
        genai_mod = types.ModuleType("google.genai")

        def _client_raises_type_error(**kwargs):
            raise TypeError("unexpected keyword argument 'api_key'")

        genai_mod.Client = _client_raises_type_error
        genai_mod.types = _genai_types_stub()
        google_mod.genai = genai_mod
        sys.modules["google"] = google_mod
        sys.modules["google.genai"] = genai_mod
        sys.modules.pop("image_generation.providers.gemini", None)

        env_before = dict(os.environ)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            from image_generation.exceptions import GeminiDependencyError
            with self.assertRaises(GeminiDependencyError):
                GeminiImageProvider(_make_config("TEST-ENVIRON-KEY-XYZ"))
        finally:
            sys.modules.pop("google", None)
            sys.modules.pop("google.genai", None)
            sys.modules.pop("google.genai.types", None)
            sys.modules.pop("image_generation.providers.gemini", None)

        env_after = dict(os.environ)
        self.assertEqual(env_before, env_after, "os.environ must not be modified on TypeError")
        # The constructor must never inject or rewrite GEMINI_API_KEY: if the
        # variable was absent before construction it must remain absent, and if
        # the harness itself exposes one (e.g. a persistent user env var), its
        # value must be byte-for-byte unchanged afterwards.
        if "GEMINI_API_KEY" in env_before:
            self.assertEqual(
                env_after.get("GEMINI_API_KEY"),
                env_before["GEMINI_API_KEY"],
                "GEMINI_API_KEY must not be rewritten by the constructor",
            )
        else:
            self.assertNotIn("GEMINI_API_KEY", os.environ)

    def test_constructor_raises_dependency_error_on_type_error(self):
        """When genai.Client raises TypeError, GeminiDependencyError is raised (not swallowed)."""
        google_mod = types.ModuleType("google")
        genai_mod = types.ModuleType("google.genai")

        def _client_raises_type_error(**kwargs):
            raise TypeError("unexpected keyword argument 'api_key'")

        genai_mod.Client = _client_raises_type_error
        genai_mod.types = _genai_types_stub()
        google_mod.genai = genai_mod
        sys.modules["google"] = google_mod
        sys.modules["google.genai"] = genai_mod
        sys.modules.pop("image_generation.providers.gemini", None)

        try:
            from image_generation.providers.gemini import GeminiImageProvider
            from image_generation.exceptions import GeminiDependencyError
            with self.assertRaises(GeminiDependencyError) as ctx:
                GeminiImageProvider(_make_config())
            self.assertIn("api_key=", str(ctx.exception))
        finally:
            sys.modules.pop("google", None)
            sys.modules.pop("google.genai", None)
            sys.modules.pop("google.genai.types", None)
            sys.modules.pop("image_generation.providers.gemini", None)


# ---------------------------------------------------------------------------
# Tests: R5-04 — API key redaction
# ---------------------------------------------------------------------------

class TestRedactKey(unittest.TestCase):
    """Unit tests for the _redact_key() helper."""

    def test_redact_key_long(self):
        """Key 'abcdefghij' (10 chars) → '***ghij'."""
        from image_generation.providers.gemini import _redact_key
        self.assertEqual(_redact_key("abcdefghij"), "***ghij")

    def test_redact_key_short(self):
        """Key 'abc' (3 chars, < 8) → '***'."""
        from image_generation.providers.gemini import _redact_key
        self.assertEqual(_redact_key("abc"), "***")

    def test_redact_key_empty(self):
        """Key '' → '***'."""
        from image_generation.providers.gemini import _redact_key
        self.assertEqual(_redact_key(""), "***")


class TestApiKeyRedaction(unittest.TestCase):
    """API key must not appear in exception messages or log output."""

    def test_api_key_not_in_exception_message(self):
        """Mock SDK raising an exception whose message contains the fake key.

        The caught GeminiAuthError message must NOT contain the raw key.
        """
        fake_key = "FAKE-KEY-1234"
        exc = _FakeSDKException(
            f"The API key {fake_key} is invalid or expired",
            status_code=401,
        )
        cleanup = _install_genai(side_effect=exc)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            from image_generation.exceptions import GeminiAuthError
            provider = GeminiImageProvider(_make_config(api_key=fake_key))
            with self.assertRaises(GeminiAuthError) as ctx:
                provider.generate("prompt", 1)
            self.assertNotIn(
                fake_key,
                str(ctx.exception),
                f"Raw API key '{fake_key}' must not appear in exception: {ctx.exception}",
            )
        finally:
            cleanup()

    def test_api_key_not_in_log_output(self):
        """Log calls during a failed generation must not contain the raw API key."""
        fake_key = "FAKE-KEY-5678"
        exc = _FakeSDKException(
            f"Authentication failed for key {fake_key}",
            status_code=401,
        )
        cleanup = _install_genai(side_effect=exc)
        log_messages = []

        try:
            from image_generation.providers.gemini import GeminiImageProvider, logger as gemini_logger
            from image_generation.exceptions import GeminiAuthError

            original_handlers = gemini_logger.handlers[:]
            import logging as _logging

            class _CapturingHandler(_logging.Handler):
                def emit(self, record):
                    log_messages.append(self.format(record))

            handler = _CapturingHandler()
            gemini_logger.addHandler(handler)
            gemini_logger.setLevel(_logging.DEBUG)
            try:
                provider = GeminiImageProvider(_make_config(api_key=fake_key))
                try:
                    provider.generate("prompt", 1)
                except GeminiAuthError:
                    pass
            finally:
                gemini_logger.removeHandler(handler)

        finally:
            cleanup()

        for msg in log_messages:
            self.assertNotIn(
                fake_key,
                msg,
                f"Raw API key '{fake_key}' must not appear in log: {msg}",
            )


# ---------------------------------------------------------------------------
# Tests: Revision 8 — exception chain suppression (API key leakage via __cause__)
# ---------------------------------------------------------------------------

class TestNoCauseOnDomainErrors(unittest.TestCase):
    """Domain exceptions raised by _map_exception must not chain the SDK exception."""

    _CASES = [
        ("auth", _FakeSDKException("Permission denied", status_code=403), GeminiAuthError),
        ("billing", _FakeSDKException("billing not enabled for this project", status_code=403), GeminiBillingError),
        ("rate_limit", _FakeSDKException("Too Many Requests", status_code=429), GeminiRateLimitError),
        ("api_error", _FakeSDKException("Internal error", status_code=500), GeminiAPIError),
    ]

    def _raise_and_capture(self, sdk_exc, expected_type):
        cleanup = _install_genai(side_effect=sdk_exc)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config())
            with self.assertRaises(expected_type) as ctx:
                provider.generate("prompt", 1)
            return ctx.exception
        finally:
            cleanup()

    def test_no_cause_on_auth_error(self):
        exc = self._raise_and_capture(self._CASES[0][1], GeminiAuthError)
        self.assertIsInstance(exc, GeminiAuthError)
        self.assertIsNone(exc.__cause__, "__cause__ must be None on GeminiAuthError")
        self.assertIsNone(exc.__context__, "__context__ must be None on GeminiAuthError")

    def test_no_cause_on_billing_error(self):
        exc = self._raise_and_capture(self._CASES[1][1], GeminiBillingError)
        self.assertIsInstance(exc, GeminiBillingError)
        self.assertIsNone(exc.__cause__, "__cause__ must be None on GeminiBillingError")
        self.assertIsNone(exc.__context__, "__context__ must be None on GeminiBillingError")

    def test_no_cause_on_rate_limit_error(self):
        exc = self._raise_and_capture(self._CASES[2][1], GeminiRateLimitError)
        self.assertIsInstance(exc, GeminiRateLimitError)
        self.assertIsNone(exc.__cause__, "__cause__ must be None on GeminiRateLimitError")
        self.assertIsNone(exc.__context__, "__context__ must be None on GeminiRateLimitError")

    def test_no_cause_on_api_error(self):
        exc = self._raise_and_capture(self._CASES[3][1], GeminiAPIError)
        self.assertIsInstance(exc, GeminiAPIError)
        self.assertIsNone(exc.__cause__, "__cause__ must be None on GeminiAPIError")
        self.assertIsNone(exc.__context__, "__context__ must be None on GeminiAPIError")


class TestApiKeyNotInChainOrTraceback(unittest.TestCase):
    """The raw API key must not survive in __cause__, tracebacks, or metadata JSON."""

    def _failing_provider_exception(self, fake_key):
        """Domain exception as production would raise it: message pre-redacted."""
        redacted = f"API key {fake_key}".replace(fake_key, "***" + fake_key[-4:])
        return GeminiAuthError(redacted)

    def test_api_key_not_in_cause(self):
        """SDK exception message contains the key; the domain error's __cause__ must be None."""
        fake_key = "FAKE-KEY-CAUS-9876"
        sdk_exc = _FakeSDKException(
            f"Invalid API key {fake_key} supplied", status_code=401
        )
        cleanup = _install_genai(side_effect=sdk_exc)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config(api_key=fake_key))
            with self.assertRaises(GeminiAuthError) as ctx:
                provider.generate("prompt", 1)
            exc = ctx.exception
        finally:
            cleanup()

        self.assertIsNone(exc.__cause__, "__cause__ must be None — chained SDK exception may embed the API key")
        self.assertIsNone(exc.__context__, "__context__ must be None — implicit chaining may embed the API key")
        self.assertNotIn(fake_key, repr(getattr(exc, "__cause__", None)))
        self.assertNotIn(fake_key, repr(getattr(exc, "__context__", None)))

    def test_api_key_not_in_context(self):
        """exc.__context__ must be None so the SDK exception cannot be walked to find the key."""
        fake_key = "FAKE-KEY-CTXT-2468"
        # Auth path: SDK exception message contains the raw key.
        sdk_exc = _FakeSDKException(
            f"Invalid API key {fake_key} supplied", status_code=401
        )
        cleanup = _install_genai(side_effect=sdk_exc)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config(api_key=fake_key))
            with self.assertRaises(GeminiAuthError) as ctx:
                provider.generate("prompt", 1)
            exc = ctx.exception
        finally:
            cleanup()

        self.assertIsNone(exc.__context__, "__context__ must be None on the auth path")
        self.assertNotIn(fake_key, repr(exc.__context__))

        # Fallback path: unmapped SDK exception message contains the raw key.
        sdk_exc = _FakeSDKException(
            f"Server error while using key {fake_key}", status_code=500
        )
        cleanup = _install_genai(side_effect=sdk_exc)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config(api_key=fake_key))
            with self.assertRaises(GeminiAPIError) as ctx:
                provider.generate("prompt", 1)
            exc = ctx.exception
        finally:
            cleanup()

        self.assertIsNone(exc.__context__, "__context__ must be None on the fallback path")
        self.assertNotIn(fake_key, repr(exc.__context__))

    def test_api_key_not_in_traceback(self):
        """Formatted traceback of the domain error must not contain the raw API key."""
        import traceback
        fake_key = "FAKE-KEY-TRAC-4321"
        sdk_exc = _FakeSDKException(
            f"Request failed while using key {fake_key}", status_code=500
        )
        cleanup = _install_genai(side_effect=sdk_exc)
        try:
            from image_generation.providers.gemini import GeminiImageProvider
            provider = GeminiImageProvider(_make_config(api_key=fake_key))
            try:
                provider.generate("prompt", 1)
            except GeminiAPIError:
                formatted = traceback.format_exc()
        finally:
            cleanup()

        self.assertNotIn(
            fake_key,
            formatted,
            f"Raw API key must not appear in the formatted traceback:\n{formatted}",
        )

    def test_api_key_not_in_metadata_json(self):
        """Full service run with a failing provider: metadata JSON must not contain the key."""
        import json
        fake_key = "FAKE-KEY-META-5555"
        config = ImageGenerationConfig(
            api_key=fake_key,
            model="gemini-nano-banana-2.1",
            image_size="1K",
            aspect_ratio="4:3",
            max_retries=0,
            request_timeout_secs=90,
            total_timeout_secs=300,
        )
        # Provider mirrors production behaviour: the SDK message containing the raw
        # key is redacted before the domain exception is raised, and the chain is
        # suppressed, so nothing downstream can capture the raw key.
        domain_exc = self._failing_provider_exception(fake_key)

        provider = MagicMock()
        provider.provider_name = "gemini"
        provider.generate.side_effect = domain_exc

        request = {
            "image_provider": "gemini",
            "content": {"illustration_prompts": ["Prompt with key-relevant failure"]},
        }

        import tempfile
        from image_generation.service import ImageGenerationService
        svc = ImageGenerationService(config=config)
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(svc, "_make_provider", return_value=provider):
                svc.run(request, Path(tmp))
            metadata_path = Path(tmp) / "image_generation_metadata.json"
            self.assertTrue(metadata_path.exists(), "metadata JSON must be written")
            metadata_text = metadata_path.read_text(encoding="utf-8")

        self.assertNotIn(
            fake_key,
            metadata_text,
            f"Raw API key must not appear in image_generation_metadata.json:\n{metadata_text}",
        )
        # Sanity: the failure is actually recorded in the manifest
        metadata = json.loads(metadata_text)
        self.assertEqual(metadata["images"][0]["status"], "failed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
