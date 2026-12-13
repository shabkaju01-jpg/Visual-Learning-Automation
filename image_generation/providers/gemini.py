"""
image_generation/providers/gemini.py

GeminiImageProvider — calls the google-genai SDK to generate images.

IMPORTANT: No google.genai import at module level. The import lives
inside __init__ only. Any module-level import of google.genai silently
breaks the lazy-import protection that allows the package to be imported
even when google-genai is not installed.
"""
from __future__ import annotations

import base64
import logging

from ..config import ImageGenerationConfig
from ..exceptions import (
    GeminiAPIError,
    GeminiAuthError,
    GeminiBillingError,
    GeminiDependencyError,
    GeminiRateLimitError,
    GeminiTimeoutError,
)

logger = logging.getLogger(__name__)

# Billing keywords — "permission" is intentionally excluded.
# HTTP 403 "Permission denied" is an auth failure, not a billing restriction.
_BILLING_KEYWORDS = {"billing", "upgrade", "enable billing"}


class GeminiImageProvider:
    """Calls the Gemini API via the google-genai SDK to generate images."""

    def __init__(self, config: ImageGenerationConfig) -> None:
        try:
            from google import genai  # noqa: PLC0415 — intentionally deferred
        except ImportError as exc:
            raise GeminiDependencyError(
                "google-genai package not installed — run: pip install google-genai"
            ) from exc

        try:
            self._client = genai.Client(api_key=config.api_key)
        except TypeError:
            # SDK version does not accept api_key kwarg.
            # Set the env var so the SDK reads it from the environment.
            # This permanently mutates os.environ for the process lifetime.
            # This is intentional: the key should remain available for all
            # subsequent SDK calls in this process. Under tests that inject a
            # fake key via ImageGenerationConfig while GEMINI_API_KEY is unset,
            # this fallback will set GEMINI_API_KEY in the test process
            # environment — test cases that rely on GEMINI_API_KEY being absent
            # must run before any GeminiImageProvider construction, or use
            # unittest.mock.patch.dict(os.environ, clear=True) to isolate.
            import os as _os
            _os.environ["GEMINI_API_KEY"] = config.api_key
            try:
                self._client = genai.Client()
            except Exception as inner:
                raise GeminiDependencyError(
                    f"SDK Client() construction failed after api_key fallback: {inner}"
                ) from inner

        self._model = config.model
        self._image_size = config.image_size
        self._aspect_ratio = config.aspect_ratio

    def generate(self, prompt: str, index: int) -> bytes:
        """Generate image bytes for the given prompt.

        Makes exactly one attempt. Retry logic lives in ImageGenerationService.
        """
        try:
            interaction = self._client.interactions.create(
                model=self._model,
                input=prompt,
                response_format={
                    "type": "image",
                    "mime_type": "image/jpeg",
                    "aspect_ratio": self._aspect_ratio,
                    "image_size": self._image_size,
                },
            )
        except Exception as exc:
            self._map_exception(exc)

        # Guard the response — model may return a text-only or refusal response
        if interaction.output_image is None or interaction.output_image.data is None:
            raise GeminiAPIError(
                message="API returned no image data (model may have refused the prompt)",
                status_code=None,
            )

        return base64.b64decode(interaction.output_image.data)

    @staticmethod
    def _map_exception(exc: Exception) -> None:
        """Map an SDK/HTTP exception to a domain exception and raise it.

        Status code and message inspection only — no google.api_core imports.
        Parentheses on the billing condition are REQUIRED for correct
        operator precedence (see design.md for the full explanation).
        """
        status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
        message = str(exc).lower()

        # Billing errors: billing-specific keyword AND matching HTTP status.
        # "permission" is intentionally NOT in _BILLING_KEYWORDS — it is auth
        # language, not billing language. HTTP 403 "Permission denied" must
        # raise GeminiAuthError (a revoked or invalid key), not GeminiBillingError.
        #
        # Parentheses on the outer condition are REQUIRED:
        # Without them, Python's 'and'-before-'or' precedence would parse this as
        # ("billing" in message) OR ("upgrade" in message) OR
        # ("enable billing" in message AND status in (...))
        # which raises GeminiBillingError for ANY error mentioning "billing" or
        # "upgrade" regardless of HTTP status code.
        if (any(kw in message for kw in _BILLING_KEYWORDS)
                and status in (401, 403, 429)):
            raise GeminiBillingError(str(exc)) from exc

        # Auth errors: 401/403 without billing language
        if (status in (401, 403)
                or "unauthenticated" in message
                or "unauthorized" in message):
            raise GeminiAuthError(str(exc)) from exc

        # Rate limit: 429 without billing language
        if status == 429:
            raise GeminiRateLimitError(str(exc)) from exc

        # Timeout
        if (status == 408
                or isinstance(exc, TimeoutError)
                or "timeout" in message
                or "deadline" in message):
            raise GeminiTimeoutError(str(exc)) from exc

        # Fallback
        raise GeminiAPIError(message=str(exc), status_code=status) from exc

    @property
    def provider_name(self) -> str:
        return "gemini"
