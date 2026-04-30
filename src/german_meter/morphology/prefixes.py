"""Prefix inventories used by stress fallback rules."""

from __future__ import annotations

import re

UNSTRESSED_PREFIXES = ("be", "ver", "er", "zer", "ge")
SEPARABLE_PREFIXES = ("an", "auf", "ein", "aus", "vor", "zu")
# Prefixes that typically carry stress (e.g., über- in überall, Überblick)
STRESSED_PREFIXES = ("über", "ab", "ad")
_VOWEL_RE = re.compile(r"[aeiouyäöü]", re.IGNORECASE)
_ALLOWED_ONSET_CLUSTERS = {
    "bl", "br", "ch", "chr", "dr", "fl", "fr", "gl", "gr", "kl", "kn", "kr",
    "pf", "ph", "pl", "pn", "pr", "ps", "qu", "sch", "schl", "schm", "schn",
    "schr", "schw", "sk", "sl", "sm", "sn", "sp", "spl", "spr", "st", "str",
    "sw", "tr", "tsch", "zw",
}


def detect_prefix_type(word: str) -> str:
    """Return prefix class for the given lower-cased word."""

    lower = word.lower()
    if any(lower.startswith(prefix) and _prefix_boundary_is_plausible(lower, prefix) for prefix in UNSTRESSED_PREFIXES):
        return "unstressed"
    if any(lower.startswith(prefix) and _prefix_boundary_is_plausible(lower, prefix) for prefix in SEPARABLE_PREFIXES):
        return "separable"
    if any(lower.startswith(prefix) and _prefix_boundary_is_plausible(lower, prefix) for prefix in STRESSED_PREFIXES):
        return "stressed"
    return "none"


def _prefix_boundary_is_plausible(word: str, prefix: str) -> bool:
    if not word.startswith(prefix) or len(word) <= len(prefix):
        return False

    remainder = word[len(prefix):]
    if not remainder:
        return False

    match = _VOWEL_RE.search(remainder)
    if match is None:
        return False

    onset = remainder[:match.start()]
    if not onset:
        return True
    if len(onset) == 1:
        return True
    return onset in _ALLOWED_ONSET_CLUSTERS
