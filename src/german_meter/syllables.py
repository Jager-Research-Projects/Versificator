"""Simple fallback syllabification for German words."""

from __future__ import annotations

import re

# Match a single syllable nucleus: German diphthong (au, ei, ai, eu, äu, ie)
# or a long-vowel digraph (ee, aa, oo, ii) or a single vowel.
# Listed in decreasing length so the alternation engine consumes the longest
# match first, preventing "ee" from being split into two nuclei and
# "aue" (blau-e, treu-e …) from being swallowed as one nucleus.
_VOWEL_GROUP_RE = re.compile(
    r"(?:ei|ai|au|eu|äu|ie|ee|aa|oo|ii|[aeiouyäöü])",
    re.UNICODE | re.IGNORECASE,
)

# Common German prefixes for better syllable boundaries
_PREFIXES = ("vor", "über", "unter", "durch", "nach", "auf", "ab", "an", "aus", "bei", "mit", "von")


def syllabify(word: str) -> list[str]:
    """Return plausible syllable units for German fallback analysis.
    
    Enhanced to recognize common German prefixes and syllabify them separately
    for better stress pattern generation (e.g., vor-über-gehn).
    """

    cleaned = word.strip()
    if not cleaned:
        return []

    syllables: list[str] = []
    remaining = cleaned
    
    # Extract known prefixes first (case-insensitive check)
    lower = cleaned.lower()
    for prefix in _PREFIXES:
        if lower.startswith(prefix) and len(cleaned) > len(prefix):
            # Check if what follows the prefix makes sense
            after = cleaned[len(prefix):]
            if after and after[0].lower() in "aeiouyäöü":  # Vowel after prefix
                syllables.append(cleaned[:len(prefix)])
                remaining = after
                break

    # Syllabify the remaining word
    matches = list(_VOWEL_GROUP_RE.finditer(remaining))
    if len(matches) <= 1:
        syllables.append(remaining)
        return [s for s in syllables if s]

    start = 0
    for idx in range(len(matches) - 1):
        current = matches[idx]
        nxt = matches[idx + 1]
        consonants = remaining[current.end() : nxt.start()]

        if not consonants:
            boundary = nxt.start()
        elif consonants.lower() == "h":
            # Intervocalic h often lengthens the previous vowel in German.
            boundary = nxt.start()
        elif len(consonants) == 1:
            boundary = current.end()
        else:
            # Multiple consonants: split after first (common in German)
            boundary = current.end() + max(1, len(consonants) - 1)

        syllables.append(remaining[start:boundary])
        start = boundary

    syllables.append(remaining[start:])
    return [s for s in syllables if s]
