"""Stress candidate generation for tokens."""

from __future__ import annotations

from typing import Protocol

from german_meter.morphology.compounds import LINKING_ELEMENTS, split_compound
from german_meter.morphology.inflection import has_unstressed_inflectional_ending
from german_meter.models import LexiconEntry, StressCandidate
from german_meter.stress.ipa import analyze_ipa
from german_meter.stress.rules import generate_rule_based_candidates
from german_meter.syllables import syllabify


class SupportsLookup(Protocol):
    def lookup(self, word: str):
        """Return lexical entries for a token."""

    def known_words(self) -> set[str]:
        """Return words known to the lexicon for compound lookup."""


def generate_stress_candidates(
    word: str,
    syllables: list[str],
    lexicon: SupportsLookup,
    lemma: str | None = None,
) -> list[StressCandidate]:
    """Build multiple weighted stress candidates from lexicon and rules."""

    candidates: list[StressCandidate] = []
    lexical_candidates_found = False

    for entry in lexicon.lookup(word):
        pattern = analyze_ipa(entry.ipa).pattern
        if len(pattern) == len(syllables):
            lexical_candidates_found = True
            candidates.append(
                StressCandidate(
                    pattern=pattern,
                    confidence=entry.confidence,
                    source=entry.source,
                    notes=["lexicon"],
                )
            )

    normalized_lemma = (lemma or "").strip()
    if normalized_lemma and normalized_lemma.casefold() != word.casefold():
        for entry in lexicon.lookup(normalized_lemma):
            pattern = analyze_ipa(entry.ipa).pattern
            if len(pattern) != len(syllables):
                continue

            lexical_candidates_found = True
            confidence = min(0.995, entry.confidence * 0.9)
            notes = ["lexicon", "lemma_inherited"]
            if has_unstressed_inflectional_ending(word):
                confidence = min(0.995, confidence * 1.05)
                notes.append("lemma_inherited_inflection")

            candidates.append(
                StressCandidate(
                    pattern=pattern,
                    confidence=confidence,
                    source=entry.source,
                    notes=notes,
                )
            )

    if not lexical_candidates_found:
        for entry, pattern, notes in _generate_contracted_lexicon_candidates(word, syllables, lexicon):
            lexical_candidates_found = True
            candidates.append(
                StressCandidate(
                    pattern=pattern,
                    confidence=entry.confidence,
                    source=entry.source,
                    notes=notes,
                )
            )

    for pattern, confidence, notes in _generate_compound_candidates(word, syllables, lexicon):
        candidates.append(
            StressCandidate(
                pattern=pattern,
                confidence=confidence,
                source="compound_fallback",
                notes=notes,
            )
        )

    for pattern, confidence, notes in generate_rule_based_candidates(word, len(syllables)):
        candidates.append(
            StressCandidate(
                pattern=pattern,
                confidence=confidence,
                source="rule_fallback",
                notes=notes,
            )
        )

    if not candidates and syllables:
        fallback = [0] * len(syllables)
        fallback[0] = 2
        candidates.append(
            StressCandidate(
                pattern=fallback,
                confidence=0.2,
                source="fallback_minimal",
                notes=["default_initial_stress"],
            )
        )

    return _deduplicate(candidates)


def _deduplicate(candidates: list[StressCandidate]) -> list[StressCandidate]:
    best_by_pattern: dict[tuple[int, ...], StressCandidate] = {}
    for candidate in candidates:
        key = tuple(candidate.pattern)
        previous = best_by_pattern.get(key)
        if previous is None or candidate.confidence > previous.confidence:
            best_by_pattern[key] = candidate
    return list(best_by_pattern.values())


def _generate_compound_candidates(
    word: str,
    syllables: list[str],
    lexicon: SupportsLookup,
) -> list[tuple[list[int], float, list[str]]]:
    known_words = lexicon.known_words() if hasattr(lexicon, "known_words") else set()
    if len(syllables) < 2:
        return []

    candidates: list[tuple[list[int], float, list[str]]] = []
    analyses = split_compound(word, known_words) if known_words else [[word]]
    analyses.extend(_infer_lookup_backed_compound_splits(word, lexicon))

    for compound in _deduplicate_compound_analyses(analyses):
        lexical_parts = [part for part in compound if part.lower() not in LINKING_ELEMENTS]
        if len(lexical_parts) < 2:
            continue

        first_part_syllables = len(syllabify(lexical_parts[0]))
        last_part_syllables = len(syllabify(lexical_parts[-1]))
        if first_part_syllables <= 0 or last_part_syllables != 1:
            continue

        pattern = [0] * len(syllables)
        pattern[0] = 2
        pattern[-1] = 2
        candidates.append(
            (
                pattern,
                0.82,
                ["compound_monosyllabic_head", f"compound_parts:{'+'.join(compound)}"],
            )
        )

    return _deduplicate_compound_candidates(candidates)


def _infer_lookup_backed_compound_splits(word: str, lexicon: SupportsLookup) -> list[list[str]]:
    analyses: list[list[str]] = []
    lowered = word.lower()

    for link in LINKING_ELEMENTS:
        for idx in range(2, len(word) - 2):
            if lowered[idx : idx + len(link)] != link:
                continue
            left = word[:idx]
            right = word[idx + len(link) :]
            if _has_lexical_support(left, lexicon) and _has_lexical_support(right, lexicon):
                analyses.append([left, word[idx : idx + len(link)], right])

    for idx in range(2, len(word) - 2):
        left = word[:idx]
        right = word[idx:]
        if _has_lexical_support(left, lexicon) and _has_lexical_support(right, lexicon):
            analyses.append([left, right])

    return analyses


def _has_lexical_support(part: str, lexicon: SupportsLookup) -> bool:
    return any(lexicon.lookup(candidate) for candidate in _candidate_lookup_forms(part))


def _candidate_lookup_forms(part: str) -> list[str]:
    variants = [part, part.lower(), part.capitalize()]
    lower = part.lower()

    if lower.endswith("en") and len(part) > 3:
        variants.append(part[:-1])
    if lower.endswith("es") and len(part) > 3:
        variants.append(part[:-1])
        variants.append(part[:-2])
    if lower.endswith("s") and len(part) > 3:
        variants.append(part[:-1])

    seen: set[str] = set()
    unique: list[str] = []
    for variant in variants:
        if variant and variant not in seen:
            seen.add(variant)
            unique.append(variant)
    return unique


def _deduplicate_compound_analyses(analyses: list[list[str]]) -> list[list[str]]:
    seen: set[tuple[str, ...]] = set()
    unique: list[list[str]] = []
    for analysis in analyses:
        key = tuple(analysis)
        if key not in seen:
            seen.add(key)
            unique.append(analysis)
    return unique


def _deduplicate_compound_candidates(
    candidates: list[tuple[list[int], float, list[str]]],
) -> list[tuple[list[int], float, list[str]]]:
    best_by_pattern: dict[tuple[int, ...], tuple[list[int], float, list[str]]] = {}
    for pattern, confidence, notes in candidates:
        key = tuple(pattern)
        previous = best_by_pattern.get(key)
        if previous is None or confidence > previous[1]:
            best_by_pattern[key] = (pattern, confidence, notes)
    return list(best_by_pattern.values())


def _generate_contracted_lexicon_candidates(
    word: str,
    syllables: list[str],
    lexicon: SupportsLookup,
) -> list[tuple[LexiconEntry, list[int], list[str]]]:
    candidates: list[tuple[LexiconEntry, list[int], list[str]]] = []
    for expanded in _expand_contracted_variants(word):
        expanded_syllables = syllabify(expanded)
        if len(expanded_syllables) != len(syllables) + 1:
            continue

        for entry in lexicon.lookup(expanded):
            expanded_pattern = analyze_ipa(entry.ipa).pattern
            if len(expanded_pattern) != len(expanded_syllables):
                continue

            contracted_pattern = _contract_expanded_pattern(expanded_pattern, len(syllables))
            if contracted_pattern is None:
                continue

            contracted_entry = LexiconEntry(
                ipa=entry.ipa,
                source=entry.source,
                confidence=min(0.995, entry.confidence * 1.15),
            )
            candidates.append(
                (
                    contracted_entry,
                    contracted_pattern,
                    ["lexicon", "contracted_variant", f"expanded_form:{expanded}"],
                )
            )

    return _deduplicate_contracted_lexicon_candidates(candidates)


def _expand_contracted_variants(word: str) -> list[str]:
    lowered = word.lower()
    if lowered.endswith("hn") and len(word) >= 3:
        return [word[:-1] + "en"]
    return []


def _contract_expanded_pattern(expanded_pattern: list[int], target_len: int) -> list[int] | None:
    if len(expanded_pattern) != target_len + 1 or target_len <= 0:
        return None

    merged_tail = 2 if any(value > 0 for value in expanded_pattern[-2:]) else 0
    return expanded_pattern[:-2] + [merged_tail]


def _deduplicate_contracted_lexicon_candidates(
    candidates: list[tuple[LexiconEntry, list[int], list[str]]],
) -> list[tuple[LexiconEntry, list[int], list[str]]]:
    best_by_pattern: dict[tuple[int, ...], tuple[LexiconEntry, list[int], list[str]]] = {}
    for entry, pattern, notes in candidates:
        key = tuple(pattern)
        previous = best_by_pattern.get(key)
        if previous is None or entry.confidence > previous[0].confidence:
            best_by_pattern[key] = (entry, pattern, notes)
    return list(best_by_pattern.values())
