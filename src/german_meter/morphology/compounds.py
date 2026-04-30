"""Basic dictionary-based compound splitter abstraction."""

from __future__ import annotations

LINKING_ELEMENTS = ("s", "es", "n", "en", "er")


def split_compound(word: str, lexicon_words: set[str] | None = None) -> list[list[str]]:
    """Return multiple possible analyses including unsplit fallback."""

    analyses: list[list[str]] = [[word]]
    if not lexicon_words or len(word) < 6:
        return analyses

    lexicon_lower = {entry.lower() for entry in lexicon_words}
    lowered = word.lower()

    for link in LINKING_ELEMENTS:
        for idx in range(2, len(word) - 2):
            left = lowered[:idx]
            right = lowered[idx + len(link) :]
            if not right:
                continue
            if lowered[idx : idx + len(link)] != link:
                continue
            if left in lexicon_lower and right in lexicon_lower:
                analyses.append([word[:idx], word[idx : idx + len(link)], word[idx + len(link) :]])

    for idx in range(2, len(word) - 2):
        left = lowered[:idx]
        right = lowered[idx:]
        if left in lexicon_lower and right in lexicon_lower:
            analyses.append([word[:idx], word[idx:]])

    return _deduplicate(analyses)


def _deduplicate(analyses: list[list[str]]) -> list[list[str]]:
    seen: set[tuple[str, ...]] = set()
    unique: list[list[str]] = []
    for analysis in analyses:
        key = tuple(analysis)
        if key not in seen:
            seen.add(key)
            unique.append(analysis)
    return unique
