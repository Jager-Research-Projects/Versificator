"""SMOR-based morphological stress rules using detailed compound analysis."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from german_meter.nlp.smor_analyzer import SmorAnalyzer


def generate_smor_based_candidates(
    word: str, syllable_count: int, analyzer: SmorAnalyzer
) -> list[tuple[list[int], float, list[str]]]:
    """Generate stress candidates using SMOR compound analysis.

    SMOR provides rich morphological tagging and accurate compound splitting.
    Strategy: Root/head of compound gets stress, affixes are weak.
    """

    analysis = analyzer.analyze(word)
    candidates: list[tuple[list[int], float, list[str]]] = []

    # Use SMOR compound segmentations
    for compound in analysis.compounds:
        if len(compound) > 1:
            # Multi-part analysis: first part (root) receives primary stress
            syllable_estimate: list[int] = []
            for part_idx, part in enumerate(compound):
                # Rough syllable count estimate per part
                part_syl = max(1, len(part) // 2)
                if part_idx == 0:
                    # Root: primary stress on first syllable
                    syllable_estimate.append(2)
                    syllable_estimate.extend([0] * (part_syl - 1))
                else:
                    # Affixes/suffixes: weak
                    syllable_estimate.extend([0] * part_syl)

            if len(syllable_estimate) == syllable_count:
                candidates.append((syllable_estimate, 0.9, [f"smor_compound: {len(compound)}_parts"]))
            elif len(syllable_estimate) < syllable_count:
                # Pad with unstressed syllables if estimate is short
                padded = syllable_estimate + [0] * (syllable_count - len(syllable_estimate))
                candidates.append((padded, 0.85, [f"smor_compound_padded: {len(compound)}_parts"]))

    # Fallback: if SMOR found unsegmented form, use initial stress
    if [[word]] in analysis.compounds or not analysis.compounds:
        pattern = [0] * syllable_count
        pattern[0] = 2
        candidates.append((pattern, 0.6, ["smor_unsegmented"]))

    return _deduplicate(candidates)


def _deduplicate(candidates: list[tuple[list[int], float, list[str]]]) -> list[tuple[list[int], float, list[str]]]:
    seen: set[tuple[int, ...]] = set()
    unique: list[tuple[list[int], float, list[str]]] = []
    for pattern, confidence, notes in candidates:
        key = tuple(pattern)
        if key not in seen:
            seen.add(key)
            unique.append((pattern, confidence, notes))
    return unique
