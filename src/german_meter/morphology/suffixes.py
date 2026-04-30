"""Suffix inventories used by stress fallback rules."""

from __future__ import annotations

UNSTRESSED_DERIVATIONAL_SUFFIXES = ("ung", "heit", "keit", "lich", "isch")
STRESS_ATTRACTING_SUFFIXES = ("ion", "ität", "ei")


def detect_suffix_type(word: str) -> str:
    """Return suffix class for the given lower-cased word."""

    lower = word.lower()
    if any(lower.endswith(suffix) for suffix in STRESS_ATTRACTING_SUFFIXES):
        return "stress_attracting"
    if any(lower.endswith(suffix) for suffix in UNSTRESSED_DERIVATIONAL_SUFFIXES):
        return "unstressed"
    return "none"
