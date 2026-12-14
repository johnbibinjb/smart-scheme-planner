"""Deterministic text helpers used by planning, retrieval and prompts."""

from __future__ import annotations

from ai.text import (
    clean_text,
    compact_list,
    jaccard,
    overlap_terms,
    split_sentences,
    tokens,
    truncate,
)


def test_clean_text_normalises_unicode_whitespace_and_control_characters() -> None:
    raw = "Synthetic\u00a0text\r\nwith\x00control   spaces\n\n\n\nand blank lines"
    cleaned = clean_text(raw)

    assert "\u00a0" not in cleaned
    assert "\x00" not in cleaned
    assert "\r" not in cleaned
    assert cleaned == "Synthetic text\nwith control spaces\n\nand blank lines"


def test_truncate_marks_the_cut() -> None:
    assert truncate("short", 10) == "short"
    result = truncate("synthetic text that is longer than the limit", 20)
    assert len(result) <= 20
    assert result.endswith("...")


def test_tokens_remove_stopwords_and_short_values() -> None:
    values = tokens("The project scheme will install solar rooftop panels in a village")
    assert "solar" in values
    assert "rooftop" in values
    assert "project" not in values
    assert "the" not in values


def test_overlap_and_jaccard_are_sorted_and_deterministic() -> None:
    left = {"solar", "rooftop", "panels"}
    right = {"solar", "panels", "drainage"}

    assert overlap_terms(left, right) == ["panels", "solar"]
    assert jaccard(left, right) == 0.5
    assert jaccard(set(), right) == 0.0


def test_split_sentences_is_stable() -> None:
    assert split_sentences("First sentence. Second sentence! Third?") == [
        "First sentence.",
        "Second sentence!",
        "Third?",
    ]
    assert split_sentences("   ") == []


def test_compact_list_removes_duplicates_and_respects_the_limit() -> None:
    assert compact_list(["a", "a", "b", "c"], limit=2) == ["a", "b"]
