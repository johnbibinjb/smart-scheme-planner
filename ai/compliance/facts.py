"""Candidate project-fact extraction from DPR pages.

Facts are always *candidates*. The backend stores them as ``extracted`` and the
deterministic evaluator only consumes officer-confirmed or corrected values.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from ai.errors import AIError
from ai.llm.gemini import GeminiClient
from ai.prompts.templates import (
    PROMPT_VERSION,
    detect_injection_patterns,
    render_fact_prompt,
)
from ai.text import clean_text

logger = logging.getLogger("schemewise.ai.facts")

ALLOWED_FIELD_KEYS = frozenset(
    {
        "project_name",
        "project_location",
        "department",
        "project_category",
        "objective",
        "activity",
        "project_cost",
        "funding_requirement",
        "beneficiary",
        "implementation_period",
        "required_approval",
        "supporting_document",
    }
)

FALLBACK_LIMITATION = (
    "The extraction model returned an invalid or unavailable response; "
    "only conservative local extraction was used."
)
INJECTION_LIMITATION = (
    "Instruction-like text was found in the DPR. It was not followed and is "
    "flagged for officer review."
)

COST_PATTERN = re.compile(
    r"(?:project\s+)?(?:cost|outlay|estimate|amount|fund)\s*(?:of|is|:)?\s*"
    r"(?:rs\.?|inr|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)\s*"
    r"(crore|lakh|lakhs|thousand)?",
    re.IGNORECASE,
)


class CandidateFact(BaseModel):
    field_key: str
    value_text: str | None = None
    value_num: float | None = None
    page_no: int = Field(ge=1)
    evidence_text: str = ""
    confidence: float = Field(ge=0.0, le=1.0)


class FactExtractionPayload(BaseModel):
    facts: list[CandidateFact] = Field(default_factory=list, max_length=100)
    limitations: list[str] = Field(default_factory=list, max_length=20)


@dataclass(frozen=True)
class ExtractedFactCandidate:
    field_key: str
    value_text: str | None
    value_num: Decimal | None
    page_no: int
    evidence_text: str
    confidence: Decimal
    verification_status: str = "extracted"


@dataclass(frozen=True)
class FactExtractionResult:
    facts: tuple[ExtractedFactCandidate, ...] = ()
    model: str = "heuristic"
    prompt_version: str = PROMPT_VERSION
    limitations: tuple[str, ...] = ()
    injection_warnings: tuple[str, ...] = field(default_factory=tuple)


def extract_facts(
    *,
    project: Mapping[str, Any],
    pages: Sequence[Mapping[str, Any]],
    gemini: GeminiClient,
) -> FactExtractionResult:
    page_text = {
        int(page.get("page_no") or 0): clean_text(str(page.get("text") or ""))
        for page in pages
        if page.get("page_no")
    }
    injection = [
        warning
        for text in page_text.values()
        for warning in detect_injection_patterns(text)
    ]
    unique_injection = tuple(dict.fromkeys(injection))

    if not gemini.available:
        return _heuristic_extract(project, page_text, unique_injection)

    try:
        system, user = render_fact_prompt(project=project, pages=list(pages))
        payload = gemini.generate_json(system_prompt=system, user_prompt=user)
        parsed = FactExtractionPayload.model_validate(payload)
    except (AIError, ValidationError, ValueError) as exc:
        logger.warning("Gemini fact extraction failed: %s", type(exc).__name__)
        fallback = _heuristic_extract(project, page_text, unique_injection)
        return FactExtractionResult(
            facts=fallback.facts,
            model=fallback.model,
            limitations=(FALLBACK_LIMITATION, *fallback.limitations),
            injection_warnings=fallback.injection_warnings,
        )

    limitations = list(parsed.limitations)
    accepted: list[ExtractedFactCandidate] = []
    seen: set[tuple[str, str]] = set()
    for fact in parsed.facts:
        if fact.field_key not in ALLOWED_FIELD_KEYS:
            continue
        source = page_text.get(fact.page_no, "")
        confidence = fact.confidence
        evidence = clean_text(fact.evidence_text)
        if not source:
            limitations.append(f"Page {fact.page_no} was not present; a fact was ignored.")
            continue
        if evidence and _normalise(evidence) not in _normalise(source):
            confidence = round(confidence * 0.5, 4)
            limitations.append(
                f"Evidence for {fact.field_key} on page {fact.page_no} could not be "
                "matched verbatim; its confidence was reduced."
            )
        if confidence <= 0.05:
            continue
        key = (fact.field_key, (fact.value_text or str(fact.value_num or "")).strip())
        if key in seen:
            continue
        seen.add(key)
        accepted.append(
            ExtractedFactCandidate(
                field_key=fact.field_key,
                value_text=clean_text(fact.value_text) if fact.value_text else None,
                value_num=_decimal(fact.value_num),
                page_no=fact.page_no,
                evidence_text=evidence,
                confidence=Decimal(str(round(confidence, 4))),
            )
        )

    if unique_injection:
        limitations.append(INJECTION_LIMITATION)
    return FactExtractionResult(
        facts=tuple(accepted),
        model=gemini.model_name,
        limitations=tuple(dict.fromkeys(limitations)),
        injection_warnings=unique_injection,
    )


def _heuristic_extract(
    project: Mapping[str, Any],
    page_text: Mapping[int, str],
    injection_warnings: tuple[str, ...],
) -> FactExtractionResult:
    """Conservative local extraction used when no model is configured.

    It never guesses a value that is not explicitly typed in the page text.
    """

    facts: list[ExtractedFactCandidate] = []
    limitations: list[str] = []
    for page_no, text in page_text.items():
        match = COST_PATTERN.search(text)
        if not match:
            continue
        amount = _decimal(match.group(1).replace(",", ""))
        if amount is None:
            continue
        multiplier = (match.group(2) or "").lower()
        factor = {
            "crore": Decimal(10_000_000),
            "lakh": Decimal(100_000),
            "lakhs": Decimal(100_000),
            "thousand": Decimal(1_000),
        }.get(multiplier, Decimal(1))
        facts.append(
            ExtractedFactCandidate(
                field_key="project_cost",
                value_text=match.group(0).strip(),
                value_num=(amount * factor).quantize(Decimal("0.01")),
                page_no=page_no,
                evidence_text=match.group(0).strip(),
                confidence=Decimal("0.35"),
            )
        )
        limitations.append(
            "Project cost was read by a local pattern matcher and requires officer "
            "verification before it is used in a rule."
        )
        break

    if injection_warnings:
        limitations.append(INJECTION_LIMITATION)

    if not any(fact.field_key == "project_name" for fact in facts):
        known_name = str(project.get("title") or "").strip()
        if known_name:
            limitations.append(
                "The project name is taken from the application record, not the DPR."
            )

    return FactExtractionResult(
        facts=tuple(facts),
        model="heuristic",
        limitations=tuple(dict.fromkeys(limitations)),
        injection_warnings=injection_warnings,
    )


def _decimal(value: Any) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _normalise(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").lower()).strip()


__all__ = [
    "ALLOWED_FIELD_KEYS",
    "CandidateFact",
    "ExtractedFactCandidate",
    "FactExtractionResult",
    "extract_facts",
]
