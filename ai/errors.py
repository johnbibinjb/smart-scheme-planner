"""Typed failures raised by the AI layer.

The backend maps these to safe API errors. No exception message may contain a
credential, raw document text, or a model prompt.
"""

from __future__ import annotations


class AIError(RuntimeError):
    """Base class for expected AI-layer failures."""


class AIUnavailable(AIError):
    """The configured provider or optional dependency is not available."""


class DocumentExtractionError(AIError):
    """A document could not be processed safely."""


class OCRUnavailable(AIError):
    """Tesseract or its Python adapter is not installed."""


class PromptInjectionDetected(AIError):
    """A document contained instruction-like text that must be quarantined."""


class ProviderTimeout(AIError):
    """The provider did not answer within the configured deadline."""


class ProviderResponseInvalid(AIError):
    """The provider returned content that failed schema validation."""


__all__ = [
    "AIError",
    "AIUnavailable",
    "DocumentExtractionError",
    "OCRUnavailable",
    "PromptInjectionDetected",
    "ProviderResponseInvalid",
    "ProviderTimeout",
]
