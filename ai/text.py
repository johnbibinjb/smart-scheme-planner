"""Small, deterministic text helpers shared by planning and retrieval."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Sequence

CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
WHITESPACE = re.compile(r"[ \t\u00a0]+")
BLANK_LINES = re.compile(r"\n{3,}")
TOKEN = re.compile(r"[a-z0-9][a-z0-9._-]{1,}")
SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+")

STOPWORDS = frozenset(
    ["a", "an", "the", "and", "or", "but", "if", "then", "than", "that", "this", "these", "those", "with", "without", "for", "from", "into", "onto", "over", "under", "within", "across", "per", "via", "by", "to", "of", "in", "on", "at", "as", "is", "are", "was", "were", "be", "been", "being", "has", "have", "had", "do", "does", "did", "not", "no", "nor", "so", "such", "it", "its", "their", "there", "here", "which", "who", "whom", "whose", "what", "when", "where", "why", "how", "all", "any", "both", "each", "few", "more", "most", "other", "some", "only", "own", "same", "very", "can", "will", "just", "should", "would", "could", "may", "might", "must", "shall", "project", "scheme", "proposed", "plan", "activity", "activities", "objective", "objectives", "government", "department", "tamil", "nadu", "district", "block", "panchayat", "village", "india", "central", "state", "fund", "funds", "funding", "support"]
)


def clean_text(value: str) -> str:
    """Normalise whitespace and remove characters that can break logs or prompts."""

    normalised = unicodedata.normalize("NFKC", value or "")
    normalised = normalised.replace("\r\n", "\n").replace("\r", "\n")
    normalised = CONTROL_CHARACTERS.sub(" ", normalised)
    normalised = WHITESPACE.sub(" ", normalised)
    normalised = BLANK_LINES.sub("\n\n", normalised)
    return normalised.strip()


def truncate(value: str, limit: int) -> str:
    value = value or ""
    if len(value) <= limit:
        return value
    return value[: max(0, limit - 3)].rstrip() + "..."


def tokens(value: str) -> set[str]:
    lowered = unicodedata.normalize("NFKC", value or "").lower()
    return {
        token
        for token in TOKEN.findall(lowered)
        if token not in STOPWORDS and len(token) > 2
    }


def jaccard(left: Iterable[str], right: Iterable[str]) -> float:
    left_set = {item for item in left if item}
    right_set = {item for item in right if item}
    if not left_set or not right_set:
        return 0.0
    union = left_set | right_set
    return round(len(left_set & right_set) / len(union), 4)


def overlap_terms(left: Iterable[str], right: Iterable[str]) -> list[str]:
    return sorted({item for item in left if item} & {item for item in right if item})


def split_sentences(value: str) -> list[str]:
    cleaned = clean_text(value)
    if not cleaned:
        return []
    return [sentence.strip() for sentence in SENTENCE_BREAK.split(cleaned) if sentence.strip()]


def compact_list(values: Sequence[str], *, limit: int = 12) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        cleaned = clean_text(value)
        if not cleaned or cleaned in seen:
            continue
        seen.add(cleaned)
        result.append(cleaned)
        if len(result) >= limit:
            break
    return result


__all__ = [
    "clean_text",
    "compact_list",
    "jaccard",
    "overlap_terms",
    "split_sentences",
    "tokens",
    "truncate",
]
