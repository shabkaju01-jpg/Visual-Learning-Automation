"""
image_generation/service.py

ImageGenerationService — orchestrates image generation for a single build.
"""
from __future__ import annotations

import logging
import time
from pathlib import Path

from . import constants
from .config import ImageGenerationConfig, get_config
from .exceptions import (
    GeminiAPIError,
    GeminiAuthError,
    GeminiBillingError,
    GeminiDependencyError,
    GeminiRateLimitError,
    GeminiTimeoutError,
    ImageGenerationError,
    ManualImageError,
)
from .metadata import ImageMetadataRepository
from .validation import ImageValidationService

logger = logging.getLogger(__name__)


class ImageGenerationService:
    """Orchestrator called once per build by local_builder.py."""

    def __init__(self, config: ImageGenerationConfig | None = None) -> None:
        self._config = config if config is not None else get_config()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run(self, request: dict, folder: Path) -> dict:
        """Run image generation for all illustration prompts in *request*.

        Parameters
        ----------
        request : dict
            The raw build request payload.
        folder : Path
            Output folder (already created by local_builder.py).

        Returns
        -------
        dict
            Keys:
            - image_generation_mode  (absent when provider is None/"none")
            - image_generation_reason  (only when mode == "skipped")
            - image_filenames
            - manifest_data
        """
        image_provider = request.get("image_provider")

        # Short-circuit: no provider requested
        if image_provider is None or image_provider == "none":
            # NOTE: image_generation_mode is NOT set in this return dict (backward compat)
            return {"image_filenames": [], "manifest_data": None}

        # Attempt to build the provider
        provider_result = self._make_provider(request)
        if isinstance(provider_result, dict):
            # _make_provider returned an early-exit result dict
            return provider_result
        provider = provider_result

        # Collect illustration prompts
        prompts: list[str] = (
            request.get("content", {}).get("illustration_prompts", []) or []
        )
        model = self._config.model if image_provider == "gemini" else None

        # Total budget guard — compute one absolute deadline for the entire run
        deadline = time.monotonic() + self._config.total_timeout_secs
        results: list[dict] = []
        image_filenames: list[str] = []

        for i, prompt in enumerate(prompts, start=1):
            # Check total budget before each call
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                attempted_count = i - 1
                logger.warning(
                    "Image generation total budget exceeded after %d image(s); "
                    "marking remaining %d image(s) as failed.",
                    attempted_count,
                    len(prompts) - attempted_count,
                )
                # prompts[i - 1:] captures the current (not-yet-attempted) prompt
                # and all remaining prompts. See design.md for why i-1 not i.
                for remaining_i, remaining_prompt in enumerate(prompts[i - 1:], start=i):
                    results.append({
                        "index": remaining_i,
                        "prompt": remaining_prompt,
                        "filename": None,
                        "status": "failed",
                        "reason": "generation_budget_exceeded",
                        "size_bytes": None,
                    })
                break

            # Per-request timeout: share the remaining budget across remaining prompts
            remaining_prompts = len(prompts) - (i - 1)
            per_request_timeout = min(
                float(self._config.request_timeout_secs),
                max(0.1, deadline - time.monotonic()) / max(1, remaining_prompts),
            )

            try:
                raw = self._call_with_retry(provider, prompt, i, per_request_timeout, deadline)
                ImageValidationService.validate(raw)
                ext = "jpg" if raw[:3] == b"\xff\xd8\xff" else "png"
                filename = f"illustration_{i}.{ext}"
                (folder / filename).write_bytes(raw)
                results.append({
                    "index": i,
                    "prompt": prompt,
                    "filename": filename,
                    "status": "ok",
                    "reason": None,
                    "size_bytes": len(raw),
                })
                image_filenames.append(filename)

            except GeminiBillingError as exc:
                # Non-retryable: cancel all remaining images immediately
                logger.error("%s", constants.MSG_BILLING_REQUIRED)
                results.append({
                    "index": i,
                    "prompt": prompt,
                    "filename": None,
                    "status": "skipped",
                    "reason": "api_billing_required",
                    "size_bytes": None,
                })
                for remaining_i, remaining_prompt in enumerate(prompts[i:], start=i + 1):
                    results.append({
                        "index": remaining_i,
                        "prompt": remaining_prompt,
                        "filename": None,
                        "status": "skipped",
                        "reason": "api_billing_required",
                        "size_bytes": None,
                    })
                manifest_data = ImageMetadataRepository(folder).record(
                    "skipped", model, results
                )
                return {
                    "image_generation_mode": "skipped",
                    "image_generation_reason": "api_billing_required",
                    "image_filenames": [],
                    "manifest_data": manifest_data,
                }

            except OSError as exc:
                results.append({
                    "index": i,
                    "prompt": prompt,
                    "filename": None,
                    "status": "failed",
                    "reason": f"disk_write_error: {exc}",
                    "size_bytes": None,
                })

            except ImageGenerationError as exc:
                results.append({
                    "index": i,
                    "prompt": prompt,
                    "filename": None,
                    "status": "failed",
                    "reason": str(exc),
                    "size_bytes": None,
                })

        # Determine overall mode
        mode = self._determine_mode(results, provider)

        manifest_data = ImageMetadataRepository(folder).record(mode, model, results)

        result: dict = {
            "image_generation_mode": mode,
            "image_filenames": image_filenames,
            "manifest_data": manifest_data,
        }
        # image_generation_reason is omitted when mode is not "skipped"
        return result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _make_provider(self, request: dict):
        """Construct and return the appropriate provider, or return an early-exit dict.

        Returns either an ImageGenerationProvider instance or a dict
        (early-exit result) when provider construction is not possible.
        """
        image_provider = request.get("image_provider")

        if image_provider == "manual":
            from .providers.manual import ManualImageProvider
            return ManualImageProvider(request.get("manual_images", []))

        if image_provider == "gemini":
            if self._config.api_key is None:
                logger.warning("%s", constants.MSG_NO_API_KEY)
                return {
                    "image_generation_mode": "skipped",
                    "image_generation_reason": "no_api_key",
                    "image_filenames": [],
                    "manifest_data": None,
                }
            try:
                from .providers.gemini import GeminiImageProvider
                return GeminiImageProvider(self._config)
            except GeminiDependencyError:
                logger.error("%s", constants.MSG_DEPENDENCY_MISSING)
                return {
                    "image_generation_mode": "skipped",
                    "image_generation_reason": "dependency_missing",
                    "image_filenames": [],
                    "manifest_data": None,
                }

        raise ValueError(f"Unknown image_provider value: {image_provider!r}")

    def _call_with_retry(self, provider, prompt: str, index: int, timeout: float = 90.0, deadline: float | None = None) -> bytes:
        """Call provider.generate with exponential back-off for retryable errors.

        Retries on GeminiRateLimitError and GeminiTimeoutError only.
        Backoff: min(2**attempt, 60) seconds (1s, 2s, 4s for attempts 0, 1, 2).
        The deadline (absolute monotonic timestamp) is enforced before every sleep,
        before every retry attempt, and before every SDK call.
        The timeout parameter is the maximum cap; the actual per-call timeout
        shrinks to min(timeout, deadline - now) so it never exceeds the remaining budget.
        """
        max_retries = self._config.max_retries
        for attempt in range(max_retries + 1):
            try:
                # Recompute timeout for this attempt from remaining deadline
                if deadline is not None:
                    remaining_at_call = deadline - time.monotonic()
                    if remaining_at_call <= 0:
                        raise GeminiTimeoutError("Generation deadline exceeded before SDK call")
                    call_timeout = min(timeout, remaining_at_call)
                else:
                    call_timeout = timeout
                return provider.generate(prompt, index, timeout=call_timeout)
            except GeminiRateLimitError:
                if attempt == max_retries:
                    raise
                sleep_secs = min(2 ** attempt, 60)
                logger.warning(
                    "Rate limit on image %d (attempt %d/%d); retrying in %ds",
                    index, attempt + 1, max_retries + 1, sleep_secs,
                )
                # Enforce deadline before sleeping
                if deadline is not None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise GeminiTimeoutError("Generation deadline exceeded during retry backoff")
                    actual_sleep = min(sleep_secs, remaining)
                else:
                    actual_sleep = sleep_secs
                time.sleep(actual_sleep)
                # Re-check deadline after waking
                if deadline is not None and deadline - time.monotonic() <= 0:
                    raise GeminiTimeoutError("Generation deadline exceeded after backoff sleep")
            except GeminiTimeoutError:
                if attempt == max_retries:
                    raise
                sleep_secs = min(2 ** attempt, 60)
                logger.warning(
                    "Timeout on image %d (attempt %d/%d); retrying in %ds",
                    index, attempt + 1, max_retries + 1, sleep_secs,
                )
                # Enforce deadline before sleeping
                if deadline is not None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise GeminiTimeoutError("Generation deadline exceeded during retry backoff")
                    actual_sleep = min(sleep_secs, remaining)
                else:
                    actual_sleep = sleep_secs
                time.sleep(actual_sleep)
                # Re-check deadline after waking
                if deadline is not None and deadline - time.monotonic() <= 0:
                    raise GeminiTimeoutError("Generation deadline exceeded after backoff sleep")
            except (GeminiBillingError, GeminiAuthError, GeminiAPIError, ManualImageError):
                raise  # non-retryable

        # Should never reach here (loop always raises on the last attempt)
        raise ImageGenerationError("Retry loop exhausted without returning or raising")

    @staticmethod
    def _determine_mode(results: list[dict], provider) -> str:
        """Determine the overall generation mode from per-image results."""
        if not results:
            return "skipped"

        ok_count = sum(1 for r in results if r["status"] == "ok")
        other_count = sum(1 for r in results if r["status"] in ("failed", "skipped"))

        if ok_count > 0 and other_count == 0:
            return provider.provider_name  # "gemini" or "manual"
        if ok_count > 0 and other_count > 0:
            return "partial"
        if ok_count == 0 and other_count > 0:
            return "failed"
        return "skipped"
