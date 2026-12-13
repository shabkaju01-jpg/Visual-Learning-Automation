"""
image_generation/exceptions.py

Domain exception hierarchy for the image generation package.
All exceptions inherit from ImageGenerationError.
"""


class ImageGenerationError(Exception):
    """Base class for all image generation errors. Never raised directly."""


class GeminiDependencyError(ImageGenerationError):
    """Raised when google-genai is not installed or its Client() cannot be constructed."""


class GeminiAuthError(ImageGenerationError):
    """Raised when the API key is rejected (HTTP 401/403, no billing keywords in message)."""


class GeminiBillingError(ImageGenerationError):
    """Raised when billing is not enabled (billing keyword in message AND status 401/403/429)."""


class GeminiRateLimitError(ImageGenerationError):
    """Raised on transient rate limit (HTTP 429, retryable, no billing keywords)."""


class GeminiTimeoutError(ImageGenerationError):
    """Raised when a request exceeds the configured timeout."""


class GeminiAPIError(ImageGenerationError):
    """Raised for any other non-retryable API error.

    Attributes
    ----------
    status_code : int | None
        HTTP status code, or None when unavailable.
    message : str
        Human-readable error message.
    """

    def __init__(self, message: str, status_code=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class GeminiResponseError(ImageGenerationError):
    """Raised when the API response is structurally unexpected."""


class ImageValidationError(ImageGenerationError):
    """Raised when returned bytes fail magic-byte, size, or dimension check."""


class ManualImageError(ImageGenerationError):
    """Raised when a manually-supplied image is malformed or its index is out of bounds."""


class ProviderNotAvailableError(ImageGenerationError):
    """Raised when a requested provider cannot be constructed."""
