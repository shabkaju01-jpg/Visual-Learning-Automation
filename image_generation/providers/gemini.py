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
import threading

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
        # Domain errors are raised outside the active except block: raising
        # inside a handler makes Python attach the handled exception to the
        # domain error's __context__ even when `from None` suppresses its
        # display. Neither the ImportError nor the TypeError can carry the API
        # key, but raising outside the handler keeps __context__ None on every
        # domain error this class emits.
        dependency_error = None
        try:
            from google import genai  # noqa: PLC0415 — intentionally deferred
            from google.genai import types  # noqa: PLC0415 — deferred with genai
        except ImportError:
            dependency_error = GeminiDependencyError(
                "google-genai package not installed — run: pip install google-genai"
            )
        if dependency_error is not None:
            raise dependency_error

        # SDK 2.x honours server Retry-After headers: a live 429 carried
        # Retry-After: 9847, which made interactions.create() sleep for hours
        # inside generate() and bypass the service retry loop and its total
        # deadline. retry attempts=0 disables every SDK-side retry (the GAOS
        # layer maps attempts to its retry count), so ImageGenerationService
        # owns every retry and its backoff stays bounded. The HttpOptions
        # timeout is in milliseconds and bounds each HTTP hop; the per-call
        # numeric timeout passed to interactions.create() remains the
        # whole-call continuation budget.
        try:
            self._client = genai.Client(
                api_key=config.api_key,
                http_options=types.HttpOptions(
                    timeout=max(1, int(config.request_timeout_secs) * 1000),
                    retry_options=types.HttpRetryOptions(attempts=0),
                ),
            )
        except TypeError:
            dependency_error = GeminiDependencyError(
                "google-genai SDK does not support api_key= constructor argument. "
                "Install google-genai>=2.0,<3"
            )
        if dependency_error is not None:
            raise dependency_error

        self._config = config
        self._model = config.model
        self._image_size = config.image_size
        self._aspect_ratio = config.aspect_ratio

    def _create_interaction(self, prompt: str, timeout: float):
        """Run the SDK create call on a daemon thread (bounded by generate())."""
        return self._client.interactions.create(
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
        mapped_error = None
        try:
            # The 2.x SDK can sit inside its own Retry-After handling for
            # hours (a live 429 carried Retry-After: 9847) even with SDK-side
            # retries disabled, which would bypass the service retry loop and
            # its total deadline. The daemon thread plus join(timeout) bounds
            # generate() to the caller's per-request timeout; an overrun maps
            # to GeminiTimeoutError exactly like an SDK timeout.
            outcome: dict = {}

            def _call() -> None:
                try:
                    outcome["interaction"] = self._create_interaction(prompt, timeout)
                except BaseException as exc:  # surfaced below, never swallowed
                    outcome["exc"] = exc

            worker = threading.Thread(target=_call, daemon=True)
            worker.start()
            worker.join(timeout)
            if worker.is_alive():
                raise TimeoutError(
                    "google-genai interactions.create exceeded the per-request "
                    f"timeout of {timeout}s without returning"
                )
            if "exc" in outcome:
                raise outcome["exc"]
            interaction = outcome["interaction"]
        except Exception as exc:
            mapped_error = self._map_exception(exc, self._config.api_key)
        if mapped_error is not None:
            # Raised outside the except block, where no exception is being
            # handled: Python assigns no implicit __context__, so the mapped
            # domain error carries neither __cause__ nor __context__ pointing
            # at the raw SDK exception.
            raise mapped_error

        # Guard the response — model may return a text-only or refusal response
        if interaction.output_image is None or interaction.output_image.data is None:
            raise GeminiAPIError(
                message="API returned no image data (model may have refused the prompt)",
                status_code=None,
            )

        return base64.b64decode(interaction.output_image.data)

    @staticmethod
    def _map_exception(exc: Exception, api_key: str | None = None) -> Exception:
        """Map an SDK/HTTP exception to a domain exception and return it.

        The caller raises the returned exception outside the active except
        block, so it carries no __cause__ and no __context__ reference to the
        SDK exception. Status code and message inspection only — no
        google.api_core imports. Parentheses on the billing condition are
        REQUIRED for correct operator precedence (see design.md for the full
        explanation).

        The API key is redacted from the exception message before propagation,
        and the original SDK exception is never chained onto the returned
        domain exception: the SDK exception may embed the raw API key in its
        args, so keeping it reachable through __cause__, __context__, or
        traceback formatting would expose the credential. Classification
        information is preserved in the domain exception's message and status
        code, so no diagnostic value is lost by detaching the chain.
        """
        status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
        raw_message = str(exc)

        # Redact the API key from the exception message if present
        if api_key:
            raw_message = raw_message.replace(api_key, _redact_key(api_key))

        message = raw_message.lower()

        # Billing errors: billing-specific keyword AND matching HTTP status.
        # "permission" is intentionally NOT in _BILLING_KEYWORDS — it is auth
        # language, not billing language. HTTP 403 "Permission denied" must map
        # to GeminiAuthError (a revoked or invalid key), not GeminiBillingError.
        #
        # Parentheses on the outer condition are REQUIRED:
        # Without them, Python's 'and'-before-'or' precedence would parse this as
        # ("billing" in message) OR ("upgrade" in message) OR
        # ("enable billing" in message AND status in (...))
        # which raises GeminiBillingError for ANY error mentioning "billing" or
        # "upgrade" regardless of HTTP status code.
        if (any(kw in message for kw in _BILLING_KEYWORDS)
                and status in (401, 403, 429)):
            return GeminiBillingError(raw_message)

        # Auth errors: 401/403 without billing language
        if (status in (401, 403)
                or "unauthenticated" in message
                or "unauthorized" in message):
            return GeminiAuthError(raw_message)

        # Rate limit: 429 without billing language
        if status == 429:
            return GeminiRateLimitError(raw_message)

        # Timeout
        if (status == 408
                or isinstance(exc, TimeoutError)
                or "timeout" in message
                or "deadline" in message):
            return GeminiTimeoutError(raw_message)

        # Fallback
        return GeminiAPIError(message=raw_message, status_code=status)

    @property
    def provider_name(self) -> str:
        return "gemini"
