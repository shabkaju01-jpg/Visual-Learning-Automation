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


def _redact_key(key: str) -> str:
    """Return a redacted version of an API key for safe logging/exceptions."""
    if not key or len(key) < 8:
        return "***"
    return f"***{key[-4:]}"


class GeminiImageProvider:
    """Calls the Gemini API via the google-genai SDK to generate images."""

    def __init__(self, config: ImageGenerationConfig) -> None:
        try:
            from google import genai  # noqa: PLC0415 — intentionally deferred
        except ImportError as exc:
            raise GeminiDependencyError(
                "google-genai package not installed — run: pip install google-genai"
            ) from None

        try:
            self._client = genai.Client(api_key=config.api_key)
        except TypeError as exc:
            raise GeminiDependencyError(
                "google-genai SDK does not support api_key= constructor argument. "
                "Install google-genai>=0.8"
            ) from None

        self._config = config
        self._model = config.model
        self._image_size = config.image_size
        self._aspect_ratio = config.aspect_ratio

    def generate(self, prompt: str, index: int, timeout: float = 90.0) -> bytes:
        """Generate image bytes for the given prompt.

        Makes exactly one attempt. Retry logic lives in ImageGenerationService.

        Parameters
        ----------
        prompt : str
            The illustration prompt text.
        index : int
            1-based position in the prompts list (used for logging).
        timeout : float
            Per-request timeout in seconds. Passed to the SDK call.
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
                timeout=timeout,
            )
        except Exception as exc:
            self._map_exception(exc, self._config.api_key)

        # Guard the response — model may return a text-only or refusal response
        if interaction.output_image is None or interaction.output_image.data is None:
            raise GeminiAPIError(
                message="API returned no image data (model may have refused the prompt)",
                status_code=None,
            )

        return base64.b64decode(interaction.output_image.data)

    @staticmethod
    def _map_exception(exc: Exception, api_key: str | None = None) -> None:
        """Map an SDK/HTTP exception to a domain exception and raise it.

        Status code and message inspection only — no google.api_core imports.
        Parentheses on the billing condition are REQUIRED for correct
        operator precedence (see design.md for the full explanation).

        The API key is redacted from the exception message before propagation.

        Exception chains are suppressed with `from None`: the original SDK
        exception may embed the raw API key in its args, and chaining it onto
        the domain exception would expose the credential through `__cause__`,
        `__context__`, and traceback logging. Classification information is
        preserved in the domain exception's message and status code, so no
        diagnostic value is lost by suppressing the chain.
        """
        status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
        raw_message = str(exc)

        # Redact the API key from the exception message if present
        if api_key:
            raw_message = raw_message.replace(api_key, _redact_key(api_key))

        message = raw_message.lower()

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
            raise GeminiBillingError(raw_message) from None

        # Auth errors: 401/403 without billing language
        if (status in (401, 403)
                or "unauthenticated" in message
                or "unauthorized" in message):
            raise GeminiAuthError(raw_message) from None

        # Rate limit: 429 without billing language
        if status == 429:
            raise GeminiRateLimitError(raw_message) from None

        # Timeout
        if (status == 408
                or isinstance(exc, TimeoutError)
                or "timeout" in message
                or "deadline" in message):
            raise GeminiTimeoutError(raw_message) from None

        # Fallback
        raise GeminiAPIError(message=raw_message, status_code=status) from None

    @property
    def provider_name(self) -> str:
        return "gemini"
