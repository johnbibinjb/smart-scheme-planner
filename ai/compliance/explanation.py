"""Guarded Gemini explanations for deterministic compliance results.

The deterministic status is immutable. Any model output that contradicts the
recorded status is discarded, and the recorded reason becomes the explanation.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from ai.errors import AIError
from ai.llm.gemini import GeminiClient
from ai.prompts.templates import PROMPT_VERSION, render_explanation_prompt
from ai.text import clean_text, truncate

logger = logging.getLogger("schemewise.ai.explanation")

APPROVAL_LANGUAGE = re.compile(
    r"\b(approved|sanctioned|eligible|cleared|certified)\b", re.IGNORECASE
)
NEGATION = re.compile(r"\b(not|no|never|neither|nor|cannot|isn't|is not)\b", re.IGNORECASE)
NO_KEY_LIMITATION = (
    "AI explanations were not generated because no Gemini key is configured; "
    "recorded reasons are shown instead."
)
INVALID_OUTPUT_LIMITATION = (
    "The explanation model was unavailable or returned invalid output; "
    "recorded rule reasons are shown instead."
)


class ExplanationItem(BaseModel):
    rule_code: str = Field(min_length=3, max_length=80)
    explanation: str = Field(min_length=3, max_length=2_000)
    corrective_actions: list[str] = Field(default_factory=list, max_length=8)


class ExplanationPayload(BaseModel):
    explanations: list[ExplanationItem] = Field(default_factory=list, max_length=200)
    limitations: list[str] = Field(default_factory=list, max_length=20)


@dataclass(frozen=True)
class ResultExplanation:
    rule_code: str
    explanation: str
    corrective_actions: tuple[str, ...] = ()
    model: str | None = None


@dataclass(frozen=True)
class ExplanationResult:
    explanations: dict[str, ResultExplanation] = field(default_factory=dict)
    limitations: tuple[str, ...] = ()
    prompt_version: str = PROMPT_VERSION


def explain_results(
    *,
    project: Mapping[str, Any],
    scheme: Mapping[str, Any],
    results: Sequence[Mapping[str, Any]],
    citations: Sequence[Mapping[str, Any]],
    gemini: GeminiClient,
) -> ExplanationResult:
    deterministic = {
        str(result.get("rule_code")): _deterministic_explanation(result)
        for result in results
        if result.get("rule_code")
    }
    if not gemini.available or not deterministic:
        return ExplanationResult(
            explanations=deterministic,
            limitations=(NO_KEY_LIMITATION,) if not gemini.available else (),
            prompt_version=PROMPT_VERSION,
        )

    try:
        system, user = render_explanation_prompt(
            project=project,
            scheme=scheme,
            results=list(results),
            citations=list(citations),
        )
        payload = ExplanationPayload.model_validate(
            gemini.generate_json(system_prompt=system, user_prompt=user)
        )
    except (AIError, ValidationError, ValueError) as exc:
        logger.warning("Gemini explanation failed: %s", type(exc).__name__)
        return ExplanationResult(
            explanations=deterministic,
            limitations=(INVALID_OUTPUT_LIMITATION,),
            prompt_version=PROMPT_VERSION,
        )

    by_code = {str(result.get("rule_code")): result for result in results}
    merged = dict(deterministic)
    limitations = list(payload.limitations)
    for item in payload.explanations:
        result = by_code.get(item.rule_code)
        if result is None:
            continue
        status = str(result.get("status") or "")
        explanation = clean_text(item.explanation)
        if _contradicts(status, explanation):
            limitations.append(
                f"The model explanation for {item.rule_code} contradicted the recorded "
                "status and was discarded."
            )
            continue
        actions = tuple(
            action
            for action in (clean_text(value) for value in item.corrective_actions)
            if action
        )
        merged[item.rule_code] = ResultExplanation(
            rule_code=item.rule_code,
            explanation=truncate(explanation, 1_200),
            corrective_actions=actions[:5],
            model=gemini.model_name,
        )

    return ExplanationResult(
        explanations=merged,
        limitations=tuple(dict.fromkeys(limitations)),
        prompt_version=PROMPT_VERSION,
    )


def _deterministic_explanation(result: Mapping[str, Any]) -> ResultExplanation:
    code = str(result.get("rule_code") or "")
    status = str(result.get("status") or "PENDING")
    reason = clean_text(str(result.get("reason") or "No reason was recorded."))
    return ResultExplanation(
        rule_code=code,
        explanation=f"Rule {code} recorded {status}. {reason}",
    )


def _contradicts(status: str, explanation: str) -> bool:
    lowered = explanation.lower()
    if status == "PASS":
        if re.search(r"\b(fail|failed|does not meet|not met|non-compliant)\b", lowered):
            return True
        if re.search(r"\b(not\s+(eligible|approved|compliant))\b", lowered):
            return True
    elif status == "FAIL":
        if re.search(r"\b(pass|passed|compliant|eligible)\b", lowered) and not NEGATION.search(
            lowered
        ):
            return True
    elif (
        status == "PENDING"
        and re.search(r"\b(pass|passed|satisfied|compliant|approved)\b", lowered)
        and not NEGATION.search(lowered)
    ):
        return True
    return bool(APPROVAL_LANGUAGE.search(lowered) and not NEGATION.search(lowered))


__all__ = [
    "ExplanationPayload",
    "ExplanationResult",
    "ResultExplanation",
    "explain_results",
]
