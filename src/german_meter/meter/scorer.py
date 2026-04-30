"""Line-level schema matching and weighted candidate ranking."""

from __future__ import annotations

from itertools import product

from german_meter.meter.constraints import ConstraintWeights, alignment_penalty, detect_cadence
from german_meter.morphology.inflection import has_likely_unstressed_word_ending
from german_meter.morphology.prefixes import detect_prefix_type
from german_meter.meter.schemas import generate_schema_patterns
from german_meter.models import RankedCandidate, TokenAnalysis


def score_line(token_analyses: list[TokenAnalysis], top_k: int = 10) -> list[RankedCandidate]:
    """Score all stress combinations against metrical schemas."""

    ranked_debug = explain_score_line(token_analyses, top_k=top_k)
    return [item["candidate"] for item in ranked_debug]


def explain_score_line(token_analyses: list[TokenAnalysis], top_k: int = 10) -> list[dict]:
    """Score line candidates and return detailed debug metadata."""

    line_candidates = _build_line_patterns(token_analyses)
    ranked: list[dict] = []

    for pattern, confidence, source_notes, token_choices in line_candidates:
        for schema_variant in generate_schema_patterns(len(pattern), allow_anacrusis=True):
            weights = ConstraintWeights()
            alignment = alignment_penalty(pattern, schema_variant.pattern, weights)
            token_penalty = _token_position_penalties(
                token_analyses,
                schema_variant.pattern,
                weights,
                token_choices,
            )
            confidence_penalty = 1.0 - confidence
            score = alignment + token_penalty + confidence_penalty
            candidate = RankedCandidate(
                schema=schema_variant.schema,
                pattern=pattern,
                score=round(score, 4),
                cadence=detect_cadence(pattern),
                source_notes=sorted(source_notes),
            )
            ranked.append(
                {
                    "candidate": candidate,
                    "schema_pattern": schema_variant.pattern,
                    "alignment_penalty": round(alignment, 4),
                    "token_penalty": round(token_penalty, 4),
                    "confidence_penalty": round(confidence_penalty, 4),
                    "confidence_product": round(confidence, 4),
                    "token_choices": [
                        {
                            "token": normalized,
                            "pattern": list(chosen_pattern),
                            "notes": list(notes),
                        }
                        for normalized, chosen_pattern, notes in token_choices
                    ],
                    "exclusion_reasons": _collect_exclusion_reasons(
                        source_notes=source_notes,
                        schema_pattern=schema_variant.pattern,
                        token_choices=token_choices,
                        token_analyses=token_analyses,
                        alignment=alignment,
                        token_penalty=token_penalty,
                        confidence_penalty=confidence_penalty,
                    ),
                }
            )

    ranked.sort(key=lambda item: item["candidate"].score)
    return ranked[:top_k]


def _build_line_patterns(
    token_analyses: list[TokenAnalysis],
) -> list[tuple[list[int], float, set[str], list[tuple[str, tuple[int, ...], tuple[str, ...]]]]]:
    candidate_lists = [analysis.stress_candidates for analysis in token_analyses if analysis.stress_candidates]
    if not candidate_lists:
        return []

    combined: list[tuple[list[int], float, set[str], list[tuple[str, tuple[int, ...], tuple[str, ...]]]]] = []
    for combo in product(*candidate_lists):
        pattern: list[int] = []
        confidence = 1.0
        notes: set[str] = set()
        token_choices: list[tuple[str, tuple[int, ...], tuple[str, ...]]] = []
        for analysis, candidate in zip(token_analyses, combo):
            pattern.extend(candidate.pattern)
            confidence *= candidate.confidence
            notes.add(candidate.source)
            notes.update(candidate.notes)
            token_choices.append(
                (
                    analysis.token.normalized,
                    tuple(candidate.pattern),
                    tuple(candidate.notes),
                )
            )
        combined.append((pattern, confidence, notes, token_choices))

    # Keep runtime bounded by selecting highest confidence candidates.
    combined.sort(key=lambda item: item[1], reverse=True)
    return combined[:64]


def _token_position_penalties(
    token_analyses: list[TokenAnalysis],
    schema_pattern: list[int],
    weights: ConstraintWeights,
    token_choices: list[tuple[str, tuple[int, ...], tuple[str, ...]]],
) -> float:
    penalty = 0.0
    offset = 0
    # Hebungsprall-Kontextstrafe: / / / ∪ für Funktionswort + Funktionswort + Inhaltswort
    for idx in range(len(token_analyses) - 2):
        t1, t2, t3 = token_analyses[idx:idx+3]
        # Zwei einsilbige Funktionswörter gefolgt von Inhaltswort mit mindestens einer Silbe
        if (
            t1.token.is_function_word and len(t1.syllables) == 1
            and t2.token.is_function_word and len(t2.syllables) == 1
            and not t3.token.is_function_word and len(t3.syllables) >= 1
        ):
            # Positionen im Gesamtschema
            pos1 = sum(len(t.syllables) for t in token_analyses[:idx])
            pos2 = pos1 + 1
            pos3 = pos2 + 1
            # Prüfe auf / / / ∪-Muster
            if (
                pos3 + 1 < len(schema_pattern)
                and schema_pattern[pos1] == 1
                and schema_pattern[pos2] == 1
                and schema_pattern[pos3] == 1
                and schema_pattern[pos3+1] == 0
            ):
                penalty += 1.2  # Hebungsprall ist sehr unwahrscheinlich
            # Optional: Bonus für ∪ / ∪ /
            if (
                pos3 + 1 < len(schema_pattern)
                and schema_pattern[pos1] == 0
                and schema_pattern[pos2] == 1
                and schema_pattern[pos3] == 0
                and schema_pattern[pos3+1] == 1
            ):
                penalty -= 0.5  # Iambus in diesem Kontext bevorzugen

    # Standard-Penalties
    offset = 0
    for idx, analysis in enumerate(token_analyses):
        syllable_len = len(analysis.syllables)
        token_positions = schema_pattern[offset : offset + syllable_len]
        chosen_pattern = list(token_choices[idx][1]) if idx < len(token_choices) else []

        penalty += _lexical_contradiction_penalty(analysis, chosen_pattern)

        if analysis.token.is_function_word:
            penalty += sum(weights.function_word_on_strong for position in token_positions if position == 1)

        if (
            syllable_len == 1
            and not analysis.token.is_function_word
            and chosen_pattern == [2]
        ):
            if token_positions[0] == 0:
                penalty += 0.9
            else:
                penalty -= 0.15

        if (
            syllable_len >= 2
            and any("compound_monosyllabic_head" in note for note in token_choices[idx][2])
        ):
            if token_positions[-1] == 0:
                penalty += 1.1
            else:
                penalty -= 0.15

        if syllable_len == 2:
            initial_cue_weight = _disyllabic_initial_stress_cue_weight(analysis)
            if initial_cue_weight > 0:
                if token_positions == [0, 1]:
                    penalty += 4.5 * initial_cue_weight
                elif token_positions == [1, 0]:
                    penalty -= 0.35 * initial_cue_weight

        # Negation determiner/pronoun forms (kein*) are frequently metrically salient.
        if analysis.token.normalized.startswith("kein") and syllable_len >= 2:
            if token_positions[0] == 0:
                penalty += 0.8
            else:
                penalty -= 0.25

        # Abstract nouns in -heit/-keit strongly prefer a stressed final syllable in verse.
        if analysis.token.normalized.endswith(("heit", "keit")) and syllable_len >= 2:
            if token_positions[-1] == 0:
                penalty += 1.2
            else:
                penalty -= 0.35

        # Derivations ending in -lang are typically stressed on the final syllable.
        if analysis.token.normalized.endswith("lang") and syllable_len >= 2:
            if token_positions[-1] == 0:
                penalty += 2.2
            else:
                penalty -= 0.25

        for rel_idx in analysis.inflectional_ending_syllables:
            if (
                any("compound_monosyllabic_head" in note for note in token_choices[idx][2])
                and rel_idx == syllable_len - 1
            ):
                continue
            abs_idx = offset + rel_idx
            if 0 <= abs_idx < len(schema_pattern) and schema_pattern[abs_idx] == 1:
                penalty += weights.inflection_on_strong

        # Einsilbiges Wort am Versende: Bonus für betont, starke Strafe für unbetont
        if idx == len(token_analyses) - 1 and syllable_len == 1:
            if token_positions[0] == 0:
                penalty += 1.5  # Unbetontes einsilbiges Versende ist sehr unwahrscheinlich
            elif token_positions[0] == 1 or token_positions[0] == 2:
                penalty -= 0.7  # Betontes einsilbiges Versende bevorzugen

        offset += syllable_len

    penalty += _repeated_word_consistency_penalty(token_choices)
    return penalty


def _lexical_contradiction_penalty(analysis: TokenAnalysis, chosen_pattern: list[int]) -> float:
    if analysis.token.is_function_word or not chosen_pattern:
        return 0.0

    lexical_candidates = [
        candidate
        for candidate in analysis.stress_candidates
        if candidate.source in {"wiktionary", "json", "dad"} or "lexicon" in candidate.notes
    ]
    if not lexical_candidates:
        return 0.0

    normalized_choice = tuple(1 if value > 0 else 0 for value in chosen_pattern)
    for candidate in lexical_candidates:
        normalized_lexical = tuple(1 if value > 0 else 0 for value in candidate.pattern)
        if tuple(candidate.pattern) == tuple(chosen_pattern) or normalized_lexical == normalized_choice:
            return 0.0

    strongest_confidence = max(candidate.confidence for candidate in lexical_candidates)
    return 2.2 * strongest_confidence


def _repeated_word_consistency_penalty(
    token_choices: list[tuple[str, tuple[int, ...], tuple[str, ...]]],
) -> float:
    by_word: dict[str, list[tuple[tuple[int, ...], tuple[str, ...]]]] = {}
    for normalized, pattern, notes in token_choices:
        by_word.setdefault(normalized, []).append((pattern, notes))

    penalty = 0.0
    for occurrences in by_word.values():
        if len(occurrences) < 2:
            continue
        unique_patterns = {pattern for pattern, _ in occurrences}
        if len(unique_patterns) > 1:
            penalty += 0.9
            if any(
                any("less_likely" in note for note in notes)
                for _, notes in occurrences
            ):
                penalty += 0.6
        elif any(
            any("less_likely" in note for note in notes)
            for _, notes in occurrences
        ):
            # Repeating the same explicitly dispreferred word stress should still be penalized.
            penalty += 0.7
    return penalty


def _collect_exclusion_reasons(
    source_notes: set[str],
    schema_pattern: list[int],
    token_choices: list[tuple[str, tuple[int, ...], tuple[str, ...]]],
    token_analyses: list[TokenAnalysis],
    alignment: float,
    token_penalty: float,
    confidence_penalty: float,
) -> list[str]:
    reasons: list[str] = []

    if alignment > 0.0:
        reasons.append(f"Schema alignment penalty: {alignment:.4f}")
    if token_penalty > 0.0:
        reasons.append(f"Token-position penalty: {token_penalty:.4f}")
    if confidence_penalty > 0.0:
        reasons.append(f"Candidate confidence loss: {confidence_penalty:.4f}")

    for normalized, chosen_pattern, notes in token_choices:
        dispreferred = [note for note in notes if "less_likely" in note or "penalty" in note]
        if dispreferred:
            reasons.append(
                f"{normalized} with pattern {list(chosen_pattern)} is dispreferred: {', '.join(dispreferred)}"
            )

    for note in sorted(source_notes):
        if "less_likely" in note:
            reasons.append(f"Global cue marked as less likely: {note}")

    if _repeated_word_consistency_penalty(token_choices) > 0.0:
        reasons.append("Repeated-word consistency penalty applied")

    if any(
        analysis.token.is_function_word and any(value == 1 for value in schema_pattern[offset : offset + len(analysis.syllables)])
        for offset, analysis in _iter_token_offsets(token_analyses)
    ):
        reasons.append("Function-word stress on strong positions contributed to rejection")

    return reasons


def _iter_token_offsets(token_analyses: list[TokenAnalysis]) -> list[tuple[int, TokenAnalysis]]:
    offsets: list[tuple[int, TokenAnalysis]] = []
    offset = 0
    for analysis in token_analyses:
        offsets.append((offset, analysis))
        offset += len(analysis.syllables)
    return offsets


def _disyllabic_initial_stress_cue_weight(analysis: TokenAnalysis) -> float:
    weight = 0.0
    normalized = analysis.token.normalized
    first_syllable = analysis.syllables[0] if analysis.syllables else ""
    has_prefix = detect_prefix_type(normalized) != "none"

    if analysis.token.pos == "ADP" or (analysis.token.pos is None and analysis.token.is_function_word):
        weight += 1.0
    if has_likely_unstressed_word_ending(normalized):
        weight += 0.5
    if _has_vowel_nucleus(first_syllable) and not has_prefix:
        weight += 0.5
    if _is_open_syllable(first_syllable) and not has_prefix:
        weight += 0.5

    return weight


def _is_open_syllable(syllable: str) -> bool:
    if not syllable:
        return False
    return syllable[-1].lower() in "aeiouyäöü"


def _has_vowel_nucleus(syllable: str) -> bool:
    if not syllable:
        return False
    return any(char in "aeiouyäöü" for char in syllable.lower())
