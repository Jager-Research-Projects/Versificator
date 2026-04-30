"""Enhanced morphological stress rules using DEMorphy decomposition."""

from __future__ import annotations

from typing import TYPE_CHECKING

from german_meter.syllables import syllabify

if TYPE_CHECKING:
    from german_meter.nlp.demorphy_analyzer import DemorpyAnalyzer


def generate_demorphy_based_candidates(
    word: str, syllable_count: int, analyzer: DemorpyAnalyzer
) -> list[tuple[list[int], float, list[str]]]:
    """Generate stress candidates using DEMorphy morphological decomposition."""

    analysis = analyzer.analyze(word)
    candidates: list[tuple[list[int], float, list[str]]] = []

    # Strategy 1: segment-aware decomposition with syllable-based mapping.
    for decomposition in analysis.decompositions:
        if len(decomposition) > 1:
            pattern = _build_pattern_from_parts(decomposition)
            if len(pattern) == syllable_count:
                candidates.append((pattern, 0.88, [f"demorphy_compound: {len(decomposition)}_parts"]))

            # Explicit infinitive profile: stem + -en/-n -> final syllable weak.
            if _looks_like_infinitive_split(decomposition) and syllable_count >= 2:
                inf_pattern = [0] * syllable_count
                inf_pattern[0] = 2
                candidates.append((inf_pattern, 0.93, ["demorphy_infinitive_ending_weak"]))

    # Strategy 2: Use stem information
    for stem in analysis.stems:
        if len(stem) > 2 and len(analysis.decompositions) > 0:
            # If stem is identified, put stress on stem syllables
            pattern = [0] * syllable_count
            pattern[0] = 2
            candidates.append((pattern, 0.65, ["demorphy_stem"]))

    return _deduplicate(candidates)


def _build_pattern_from_parts(parts: list[str]) -> list[int]:
    pattern: list[int] = []
    for idx, part in enumerate(parts):
        if _is_linker_or_flexion(part) and not _has_vowel(part):
            # Fugenmorpheme like "s" are often non-syllabic and should not shift positions.
            continue

        syl_count = max(1, len(syllabify(part)))
        part_pattern = [0] * syl_count

        if _is_linker_or_flexion(part):
            pattern.extend(part_pattern)
            continue

        # Lexical parts get initial stress on the part head.
        if idx == 0 or _is_lexical_part(part):
            part_pattern[0] = 2

        pattern.extend(part_pattern)
    return pattern


def _is_linker_or_flexion(part: str) -> bool:
    lower = part.lower()
    return lower in {"s", "es", "n", "en", "e", "er", "em", "es", "te", "t"}


def _is_lexical_part(part: str) -> bool:
    lower = part.lower()
    return any(ch in "aeiouyäöü" for ch in lower) and len(lower) >= 3


def _has_vowel(part: str) -> bool:
    return any(ch in "aeiouyäöüAEIOUYÄÖÜ" for ch in part)


def _looks_like_infinitive_split(parts: list[str]) -> bool:
    if len(parts) < 2:
        return False
    tail = parts[-1].lower()
    return tail in {"en", "n"}


def _deduplicate(candidates: list[tuple[list[int], float, list[str]]]) -> list[tuple[list[int], float, list[str]]]:
    seen: set[tuple[int, ...]] = set()
    unique: list[tuple[list[int], float, list[str]]] = []
    for pattern, confidence, notes in candidates:
        key = tuple(pattern)
        if key not in seen:
            seen.add(key)
            unique.append((pattern, confidence, notes))
    return unique
