"""SchemeWise AI intelligence library.

Engine A (planning) and Engine B (compliance) share ingestion, embedding,
retrieval and provider adapters. The deterministic evaluator in the backend is
the only writer of compliance statuses; this package extracts, ranks, cites and
explains, but never overrides a rule outcome.
"""

from ai.config import AIConfig
from ai.errors import (
    AIError,
    AIUnavailable,
    DocumentExtractionError,
    OCRUnavailable,
    PromptInjectionDetected,
    ProviderResponseInvalid,
    ProviderTimeout,
)

__all__ = [
    "AIConfig",
    "AIError",
    "AIUnavailable",
    "DocumentExtractionError",
    "OCRUnavailable",
    "PromptInjectionDetected",
    "ProviderResponseInvalid",
    "ProviderTimeout",
]
