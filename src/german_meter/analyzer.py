"""Main orchestration pipeline for German meter analysis."""

from __future__ import annotations

from typing import TYPE_CHECKING

from german_meter.meter.scorer import score_line
from german_meter.meter.verse_forms import detect_alternation_type, match_verse_forms
from german_meter.models import AnalysisResult, StressCandidate, Token, TokenAnalysis
from german_meter.morphology.compounds import split_compound
from german_meter.morphology.inflection import (
    has_unstressed_inflectional_ending,
    has_likely_unstressed_word_ending,
    is_inflected_pronominal_form,
)
from german_meter.morphology.prefixes import detect_prefix_type
from german_meter.stress.candidates import generate_stress_candidates
from german_meter.stress.lexicon import CompositeLexicon, build_default_lexicon
from german_meter.syllables import syllabify
from german_meter.tokenizer import tokenize, enrich_tokens_with_spacy

if TYPE_CHECKING:
    from german_meter.nlp.demorphy_analyzer import DemorpyAnalyzer
    from german_meter.nlp.smor_analyzer import SmorAnalyzer
    from german_meter.nlp.spacy_analyzer import SpacyAnalyzer


def analyze_line(
    line: str,
    lexicon: CompositeLexicon | None = None,
    top_k: int = 10,
    dad_path: str | None = None,
    use_wiktionary: bool = False,
    spacy_analyzer: SpacyAnalyzer | None = None,
    demorphy_analyzer: DemorpyAnalyzer | None = None,
    smor_analyzer: SmorAnalyzer | None = None,
) -> AnalysisResult:
    """Run the full ambiguous analysis pipeline on one verse line."""

    tokens, token_analyses = build_token_analyses(
        line=line,
        lexicon=lexicon,
        dad_path=dad_path,
        use_wiktionary=use_wiktionary,
        spacy_analyzer=spacy_analyzer,
        demorphy_analyzer=demorphy_analyzer,
        smor_analyzer=smor_analyzer,
    )

    ranked = score_line(token_analyses, top_k=top_k)
    best_pattern = ranked[0].pattern if ranked else []

    # Enrich each candidate with the top 3 matching verse form names
    for candidate in ranked:
        candidate_forms = match_verse_forms(candidate.pattern, token_analyses, top_k=3)
        candidate.verse_form_names = [m.form_name for m in candidate_forms]

    verse_forms = match_verse_forms(best_pattern, token_analyses)
    alternation = detect_alternation_type(best_pattern)
    return AnalysisResult(
        line=line,
        tokens=tokens,
        candidates=ranked,
        verse_form_matches=verse_forms,
        alternation_type=alternation,
    )


def build_token_analyses(
    line: str,
    lexicon: CompositeLexicon | None = None,
    dad_path: str | None = None,
    use_wiktionary: bool = False,
    spacy_analyzer: SpacyAnalyzer | None = None,
    demorphy_analyzer: DemorpyAnalyzer | None = None,
    smor_analyzer: SmorAnalyzer | None = None,
) -> tuple[list[Token], list[TokenAnalysis]]:
    """Build token-level analyses used by the meter scorer.

    Returns a pair of token list and token analyses so callers can inspect
    intermediate candidate generation without reimplementing the pipeline.
    """

    active_lexicon = lexicon or build_default_lexicon(
        dad_path=dad_path,
        use_wiktionary=use_wiktionary,
    )
    tokens = tokenize(line)

    # Optional: enrich tokens with spaCy linguistic features
    if spacy_analyzer is not None:
        tokens = enrich_tokens_with_spacy(tokens, spacy_analyzer)

    token_analyses = build_token_analyses_for_tokens(
        tokens=tokens,
        lexicon=active_lexicon,
        demorphy_analyzer=demorphy_analyzer,
        smor_analyzer=smor_analyzer,
    )

    return [analysis.token for analysis in token_analyses], token_analyses


def build_token_analyses_for_tokens(
    tokens: list[Token],
    lexicon: CompositeLexicon,
    demorphy_analyzer: DemorpyAnalyzer | None = None,
    smor_analyzer: SmorAnalyzer | None = None,
) -> list[TokenAnalysis]:
    """Build token analyses for a pre-tokenized and optionally enriched token list."""

    token_analyses: list[TokenAnalysis] = []

    for token in tokens:
        syllables = syllabify(token.text)
        stress_candidates = generate_stress_candidates(
            token.text,
            syllables,
            lexicon,
            lemma=token.lemma,
        )

        if token.is_function_word and syllables:
            n = len(syllables)
            weak_pattern = [0] * n
            initial_stress = [2] + [0] * (n - 1) if n > 1 else [2]
            final_stress = [0] * (n - 1) + [2] if n > 1 else [2]
            is_kein_form = token.normalized.startswith("kein")
            is_disyllabic_pronoun = n == 2 and is_inflected_pronominal_form(token.normalized)
            # Always add weak (all 0)
            if n != 2 and all(candidate.pattern != weak_pattern for candidate in stress_candidates):
                stress_candidates.append(
                    StressCandidate(
                        pattern=weak_pattern,
                        confidence=0.92 if n == 1 else (0.45 if is_kein_form else 0.8),
                        source="function_word",
                        notes=["function_word_weak"],
                    )
                )
            # For multi-syllabic function words, also allow initial and final stress
            if n > 1:
                if all(candidate.pattern != initial_stress for candidate in stress_candidates):
                    stress_candidates.append(
                        StressCandidate(
                            pattern=initial_stress,
                            confidence=0.98 if is_disyllabic_pronoun else (0.95 if is_kein_form else 0.7),
                            source="function_word",
                            notes=["function_word_initial_stress", "function_word_kein_emphasis"] if is_kein_form else ["function_word_initial_stress"],
                        )
                    )
                if not is_disyllabic_pronoun and all(candidate.pattern != final_stress for candidate in stress_candidates):
                    stress_candidates.append(
                        StressCandidate(
                            pattern=final_stress,
                            confidence=0.7,
                            source="function_word",
                            notes=["function_word_final_stress"],
                        )
                    )

        # Optional: add DEMorphy-based stress candidates
        if demorphy_analyzer is not None:
            from german_meter.stress.nlp_rules import generate_demorphy_based_candidates

            demorphy_candidates = generate_demorphy_based_candidates(token.text, len(syllables), demorphy_analyzer)
            for pattern, confidence, notes in demorphy_candidates:
                stress_candidates.append(
                    StressCandidate(
                        pattern=pattern,
                        confidence=confidence,
                        source="demorphy",
                        notes=notes,
                    )
                )

        stress_candidates = _apply_disyllabic_preferences(
            token_normalized=token.normalized,
            token_is_function_word=token.is_function_word,
            token_pos=token.pos,
            syllable_count=len(syllables),
            syllables=syllables,
            stress_candidates=stress_candidates,
        )

        # Optional: add SMOR-based stress candidates
        if smor_analyzer is not None:
            from german_meter.stress.smor_rules import generate_smor_based_candidates

            smor_candidates = generate_smor_based_candidates(token.text, len(syllables), smor_analyzer)
            for pattern, confidence, notes in smor_candidates:
                stress_candidates.append(
                    StressCandidate(
                        pattern=pattern,
                        confidence=confidence,
                        source="smor",
                        notes=notes,
                    )
                )

        compounds = split_compound(token.text, lexicon.known_words())

        inflectional_ending_syllables: list[int] = []
        if syllables and has_unstressed_inflectional_ending(token.text):
            inflectional_ending_syllables.append(len(syllables) - 1)

        token_analyses.append(
            TokenAnalysis(
                token=token,
                syllables=syllables,
                stress_candidates=stress_candidates,
                compound_splits=compounds,
                inflectional_ending_syllables=inflectional_ending_syllables,
            )
        )

    return token_analyses


def _apply_disyllabic_preferences(
    token_normalized: str,
    token_is_function_word: bool,
    token_pos: str | None,
    syllable_count: int,
    syllables: list[str],
    stress_candidates: list[StressCandidate],
) -> list[StressCandidate]:
    if syllable_count != 2:
        return stress_candidates

    is_disyllabic_pronoun = is_inflected_pronominal_form(token_normalized)
    is_ge_prefixed_content_word = token_normalized.startswith("ge") and not token_is_function_word
    has_prefix = detect_prefix_type(token_normalized) != "none"
    is_disyllabic_adp = token_pos == "ADP" or (token_pos is None and token_is_function_word)
    first_syllable = syllables[0] if syllables else ""
    first_nucleus_vowel = _has_vowel_nucleus(first_syllable)
    likely_unstressed_ending = has_likely_unstressed_word_ending(token_normalized)
    starts_with_open_syllable = _is_open_syllable(first_syllable)
    filtered = [candidate for candidate in stress_candidates if candidate.pattern != [0, 0]]

    if not filtered:
        filtered.append(
            StressCandidate(
                pattern=[2, 0],
                confidence=0.6,
                source="prosody_preference",
                notes=["disyllable_requires_stress"],
            )
        )

    adjusted: list[StressCandidate] = []
    for candidate in filtered:
        pattern = candidate.pattern
        confidence = candidate.confidence
        notes = list(candidate.notes)

        if pattern == [2, 0]:
            if is_ge_prefixed_content_word:
                confidence *= 0.85
                notes.append("ge_disyllable_final_preferred")
                notes.append("ge_disyllable_initial_less_likely")
            else:
                confidence = min(0.995, confidence * 1.15)
                notes.append("disyllable_initial_preferred")

            if is_disyllabic_adp:
                confidence = min(0.995, confidence * 1.35)
                notes.append("adp_disyllable_initial_preferred")
            if likely_unstressed_ending:
                confidence = min(0.995, confidence * 1.2)
                notes.append("likely_unstressed_ending_initial_preferred")
            if first_nucleus_vowel and not has_prefix:
                confidence = min(0.995, confidence * 1.2)
                notes.append("vowel_nucleus_initial_preferred")
            if starts_with_open_syllable and not has_prefix:
                confidence = min(0.995, confidence * 1.2)
                notes.append("open_initial_syllable_initial_preferred")
        elif pattern == [0, 2]:
            if is_ge_prefixed_content_word:
                confidence = min(0.995, confidence * 1.2)
                notes.append("ge_disyllable_final_preferred")
            else:
                confidence *= 0.8
                notes.append("disyllable_final_less_likely")

            if is_disyllabic_adp:
                confidence *= 0.4
                notes.append("adp_disyllable_final_less_likely")
            if likely_unstressed_ending:
                confidence *= 0.7
                notes.append("likely_unstressed_ending_final_less_likely")
            if first_nucleus_vowel and not has_prefix:
                confidence *= 0.7
                notes.append("vowel_nucleus_final_less_likely")
            if starts_with_open_syllable and not has_prefix:
                confidence *= 0.7
                notes.append("open_initial_syllable_final_less_likely")

        if token_normalized.endswith("e") and pattern[-1] > 0:
            confidence *= 0.75
            notes.append("open_e_tends_unstressed")

        if token_is_function_word and is_disyllabic_pronoun and pattern == [0, 2]:
            confidence *= 0.2
            notes.append("disyllabic_pronoun_initial_required")

        adjusted.append(
            StressCandidate(
                pattern=pattern,
                confidence=max(0.05, min(0.995, confidence)),
                source=candidate.source,
                notes=notes,
            )
        )

    best_by_pattern: dict[tuple[int, ...], StressCandidate] = {}
    for candidate in adjusted:
        key = tuple(candidate.pattern)
        previous = best_by_pattern.get(key)
        if previous is None or candidate.confidence > previous.confidence:
            best_by_pattern[key] = candidate
    return list(best_by_pattern.values())


def _is_open_syllable(syllable: str) -> bool:
    if not syllable:
        return False
    return syllable[-1].lower() in "aeiouyäöü"


def _has_vowel_nucleus(syllable: str) -> bool:
    if not syllable:
        return False
    return any(char in "aeiouyäöü" for char in syllable.lower())
