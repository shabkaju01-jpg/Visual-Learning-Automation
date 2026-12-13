"""
image_generation/constants.py

Acceptance-tested log message strings as named constants.
Both service.py and the acceptance criteria reference these constants,
so wording changes cannot silently break tests.
"""

# Acceptance-tested log strings — do NOT paraphrase these
MSG_NO_API_KEY = (
    "Image generation disabled: GEMINI_API_KEY environment variable is not set"
)
MSG_BILLING_REQUIRED = (
    "Image generation not available: Gemini API requires a paid tier"
)
MSG_DEPENDENCY_MISSING = (
    "google-genai package not installed — run: pip install google-genai"
)
