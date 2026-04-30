"""Inflectional ending detection for weak-position preferences."""

from __future__ import annotations

INFLECTIONAL_ENDINGS = ("e", "en", "er", "es", "st", "t", "te", "ten")
LIKELY_UNSTRESSED_WORD_ENDINGS = ("e", "en", "er", "es", "em")
_PRONOMINAL_BASES = ("mein", "dein", "sein", "ihr", "unser", "kein", "eur", "euer")
_PRONOMINAL_SUFFIXES = ("e", "en", "er", "es", "em")


def has_unstressed_inflectional_ending(word: str) -> bool:
    """Return True if a known inflectional ending is present."""

    lower = word.lower()
    return any(lower.endswith(ending) for ending in INFLECTIONAL_ENDINGS)


def has_likely_unstressed_word_ending(word: str) -> bool:
    """Return True for frequent weak endings like -e/-en/-er/-es/-em."""

    lower = word.lower()
    return any(lower.endswith(ending) for ending in LIKELY_UNSTRESSED_WORD_ENDINGS)


def is_inflected_pronominal_form(word: str) -> bool:
    """Return True for productive pronominal forms like deinen, keinem, ihres."""

    lower = word.lower()
    if lower in _PRONOMINAL_BASES:
        return True

    for base in _PRONOMINAL_BASES:
        if lower.startswith(base) and lower != base:
            rest = lower[len(base):]
            if rest in _PRONOMINAL_SUFFIXES:
                return True
    return False
