"""Engine B: fact extraction, deterministic financial/document checks, guarded explanation."""

from ai.compliance.documents import (
    DocumentCheck,
    MissingItemDraft,
    OutcomeMissingItems,
    RequiredDocumentView,
    RuleOutcomeView,
    check_required_documents,
    missing_items_for_outcome,
)
from ai.compliance.explanation import (
    ExplanationPayload,
    ExplanationResult,
    ResultExplanation,
    explain_results,
)
from ai.compliance.facts import (
    ALLOWED_FIELD_KEYS,
    CandidateFact,
    ExtractedFactCandidate,
    FactExtractionResult,
    extract_facts,
)
from ai.compliance.financial import (
    FinancialCheck,
    FinancialValidation,
    FundingConditionInput,
    validate_finances,
)

__all__ = [
    "ALLOWED_FIELD_KEYS",
    "CandidateFact",
    "DocumentCheck",
    "ExplanationPayload",
    "ExplanationResult",
    "ExtractedFactCandidate",
    "FactExtractionResult",
    "FinancialCheck",
    "FinancialValidation",
    "FundingConditionInput",
    "MissingItemDraft",
    "OutcomeMissingItems",
    "RequiredDocumentView",
    "ResultExplanation",
    "RuleOutcomeView",
    "check_required_documents",
    "explain_results",
    "extract_facts",
    "missing_items_for_outcome",
    "validate_finances",
]
