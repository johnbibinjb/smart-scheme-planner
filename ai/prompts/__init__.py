"""Versioned prompt templates and untrusted-content guard rails."""

from ai.prompts.templates import (
    EXPLANATION_SYSTEM_PROMPT,
    FACT_SYSTEM_PROMPT,
    PROMPT_VERSION,
    REQUIREMENT_SYSTEM_PROMPT,
    detect_injection_patterns,
    render_explanation_prompt,
    render_fact_prompt,
    render_pages,
    render_requirement_prompt,
    wrap_untrusted_document,
)

__all__ = [
    "EXPLANATION_SYSTEM_PROMPT",
    "FACT_SYSTEM_PROMPT",
    "PROMPT_VERSION",
    "REQUIREMENT_SYSTEM_PROMPT",
    "detect_injection_patterns",
    "render_explanation_prompt",
    "render_fact_prompt",
    "render_pages",
    "render_requirement_prompt",
    "wrap_untrusted_document",
]
