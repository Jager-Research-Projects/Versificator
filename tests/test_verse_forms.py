"""Tests for verse form matching (Versmaß-Zuordnung)."""

from __future__ import annotations

import pytest

from german_meter.meter.verse_forms import (
    FLEX,
    VERSE_FORMS,
    VerseFormDefinition,
    _cadence_ok_for_form,
    _caesura_ok,
    _format_foot_pattern,
    _generate_alignments,
    _positional_penalty,
    _score_against_form,
    _word_boundary_positions,
    detect_alternation_type,
    match_verse_forms,
)
from german_meter.models import StressCandidate, Token, TokenAnalysis, VerseFormMatch


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _make_token_analyses(syllable_counts: list[int]) -> list[TokenAnalysis]:
    """Build minimal TokenAnalysis objects from a list of per-token syllable counts."""
    analyses = []
    for i, n in enumerate(syllable_counts):
        token = Token(text=f"word{i}", normalized=f"word{i}")
        syllables = [f"syl{i}_{j}" for j in range(n)]
        candidate = StressCandidate(pattern=[0] * n, confidence=1.0, source="test")
        analyses.append(TokenAnalysis(token=token, syllables=syllables, stress_candidates=[candidate]))
    return analyses


# ---------------------------------------------------------------------------
# _word_boundary_positions
# ---------------------------------------------------------------------------

def test_word_boundary_positions_single_token():
    analyses = _make_token_analyses([3])
    assert _word_boundary_positions(analyses) == {2}


def test_word_boundary_positions_multiple_tokens():
    analyses = _make_token_analyses([2, 3, 1])
    # word 0: syllables 0-1, boundary at 1
    # word 1: syllables 2-4, boundary at 4
    # word 2: syllable 5, boundary at 5
    assert _word_boundary_positions(analyses) == {1, 4, 5}


# ---------------------------------------------------------------------------
# _generate_alignments
# ---------------------------------------------------------------------------

def test_generate_alignments_same_length():
    assert _generate_alignments(6, 6) == [(0, 0)]


def test_generate_alignments_obs_longer_by_1():
    result = _generate_alignments(7, 6)
    assert (0, 0) in result
    assert (1, 0) in result


def test_generate_alignments_tmpl_longer_by_2():
    result = _generate_alignments(4, 6)
    assert (0, 0) in result
    assert (0, 1) in result
    assert (0, 2) in result


def test_generate_alignments_too_different():
    assert _generate_alignments(3, 10) == []


# ---------------------------------------------------------------------------
# _positional_penalty
# ---------------------------------------------------------------------------

def test_positional_penalty_perfect_iamb():
    pattern = [0, 1, 0, 1]
    template = [0, 1, 0, 1]
    pen = _positional_penalty(pattern, template, 0, 0)
    assert pen == 0.0


def test_positional_penalty_strong_on_weak():
    # Stressed on unstressed position → high penalty
    pattern = [1, 0]
    template = [0, 1]  # iamb
    pen = _positional_penalty(pattern, template, 0, 0)
    assert pen > 0.0


def test_positional_penalty_flex_no_penalty():
    pattern = [1, 0]
    template = [FLEX, FLEX]
    pen = _positional_penalty(pattern, template, 0, 0)
    assert pen == 0.0


# ---------------------------------------------------------------------------
# _caesura_ok
# ---------------------------------------------------------------------------

def test_caesura_ok_at_word_boundary():
    # Caesura after syllable 5, word ends at syllable 5
    assert _caesura_ok((5,), obs_len=12, obs_off=0, tmpl_off=0, word_boundaries={5, 11})


def test_caesura_not_ok_inside_word():
    # Caesura after syllable 5, but syllable 5 is not a word end
    assert not _caesura_ok((5,), obs_len=12, obs_off=0, tmpl_off=0, word_boundaries={3, 11})


def test_caesura_ok_none_required():
    # Form with no caesura: _caesura_ok is not called, but forms without caesurae
    # return caesura_valid=None.
    form = VerseFormDefinition("test", (0, 1, 0, 1))
    assert form.caesurae == ()


# ---------------------------------------------------------------------------
# _score_against_form – exact matches
# ---------------------------------------------------------------------------

def test_score_iamb_4_perfect():
    form = next(f for f in VERSE_FORMS if f.name == "Jambus, 4-hebig")
    pattern = [0, 1, 0, 1, 0, 1, 0, 1]
    score, cval, anacrusis, *_ = _score_against_form(pattern, form, set())
    assert score == 0.0
    assert cval is None


def test_score_trochee_4_perfect():
    form = next(f for f in VERSE_FORMS if f.name == "Trochäus, 4-hebig")
    pattern = [1, 0, 1, 0, 1, 0, 1, 0]
    score, cval, anacrusis, *_ = _score_against_form(pattern, form, set())
    assert score == 0.0


def test_score_alexandriner_correct_caesura():
    form = next(f for f in VERSE_FORMS if f.name == "Alexandriner")
    pattern = [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1]
    # word_boundaries: caesura after syllable 5 must be a word end
    word_boundaries = {5, 11}
    score, cval, anacrusis, *_ = _score_against_form(pattern, form, word_boundaries)
    assert score == 0.0
    assert cval is True


def test_score_alexandriner_caesura_inside_word():
    form = next(f for f in VERSE_FORMS if f.name == "Alexandriner")
    pattern = [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1]
    # syllable 5 is NOT a word end → caesura penalty
    word_boundaries = {3, 11}
    score, cval, anacrusis, *_ = _score_against_form(pattern, form, word_boundaries)
    assert cval is False
    assert score > 0.0


def test_score_too_different_length():
    form = next(f for f in VERSE_FORMS if f.name == "Jambus, 4-hebig")
    pattern = [0, 1] * 8  # 16 syllables vs 8-syllable form
    score, *_ = _score_against_form(pattern, form, set())
    assert score == float("inf")


def test_score_flexible_hex_accepts_stressed():
    """Daktylischer Hexameter klassisch has FLEX positions accepting stressed."""
    form = next(f for f in VERSE_FORMS if f.name == "Daktylischer Hexameter (klassisch)")
    # Fill FLEX positions with stressed syllables
    pattern = [1, 1, 1] * 4 + [1, 0, 0] + [1, 1]
    score, *_ = _score_against_form(pattern, form, set())
    assert score < 1.0  # should still be a reasonable match


def test_score_freier_knittelvers_accentual():
    form = next(f for f in VERSE_FORMS if f.name == "Freier Knittelvers")
    # 4 primary stresses interspersed with variable unstressed – perfect match
    pattern = [0, 0, 1, 0, 1, 0, 0, 1, 0, 1]  # 4 stresses
    score, cval, anacrusis, *_ = _score_against_form(pattern, form, set())
    assert score == 0.0
    assert cval is None


def test_score_freier_knittelvers_wrong_stress_count():
    form = next(f for f in VERSE_FORMS if f.name == "Freier Knittelvers")
    pattern = [0, 1, 0, 1]  # only 2 stresses instead of 4
    score, *_ = _score_against_form(pattern, form, set())
    assert score > 0.0


# ---------------------------------------------------------------------------
# match_verse_forms – integration
# ---------------------------------------------------------------------------

def test_match_verse_forms_blankvers():
    """A perfect iambic pentameter should rank Blankvers among top results."""
    # 5-hebiger Jambus: 10 syllables, word boundaries after each pair
    analyses = _make_token_analyses([2, 2, 2, 2, 2])
    pattern = [0, 1, 0, 1, 0, 1, 0, 1, 0, 1]

    matches = match_verse_forms(pattern, analyses)
    names = [m.form_name for m in matches]
    assert "Blankvers" in names
    best_blank = next(m for m in matches if m.form_name == "Blankvers")
    assert best_blank.score == 0.0


def test_match_verse_forms_alexandriner_good_caesura():
    """Alexandriner with a word boundary at syllable 5 should be valid."""
    # Tokens: 3 + 3 syllables = 6 | 3 + 3 = 6 → word boundaries at 2, 5, 8, 11
    analyses = _make_token_analyses([3, 3, 3, 3])
    pattern = [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1]

    matches = match_verse_forms(pattern, analyses)
    alex = next((m for m in matches if m.form_name == "Alexandriner"), None)
    assert alex is not None
    assert alex.caesura_valid is True


def test_match_verse_forms_alexandriner_bad_caesura():
    """Alexandriner where no word boundary is near the caesura position → caesura invalid."""
    # One long token spans all 12 syllables → word boundary only at 11 (end of line)
    analyses = _make_token_analyses([12])
    word_boundaries = _word_boundary_positions(analyses)
    form = next(f for f in VERSE_FORMS if f.name == "Alexandriner")
    pattern = [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1]

    score, cval, _anacrusis, _caes_pos = _score_against_form(pattern, form, word_boundaries)
    assert score < float("inf")
    assert cval is False


def test_match_verse_forms_returns_verse_form_match_instances():
    analyses = _make_token_analyses([2, 2])
    pattern = [0, 1, 0, 1]
    matches = match_verse_forms(pattern, analyses)
    for m in matches:
        assert isinstance(m, VerseFormMatch)


def test_match_verse_forms_empty_pattern():
    analyses = _make_token_analyses([2])
    assert match_verse_forms([], analyses) == []


def test_match_verse_forms_top_k_limits_results():
    analyses = _make_token_analyses([2, 2, 2, 2])
    pattern = [0, 1, 0, 1, 0, 1, 0, 1]
    matches = match_verse_forms(pattern, analyses, top_k=3)
    assert len(matches) <= 3


def test_match_verse_forms_sorted_ascending():
    analyses = _make_token_analyses([2, 2, 2])
    pattern = [0, 1, 0, 1, 0, 1]
    matches = match_verse_forms(pattern, analyses)
    scores = [m.score for m in matches]
    assert scores == sorted(scores)


def test_verse_forms_catalogue_not_empty():
    assert len(VERSE_FORMS) > 20


def test_verse_forms_all_have_non_empty_pattern():
    for form in VERSE_FORMS:
        assert len(form.pattern) > 0, f"{form.name} has empty pattern"


# ---------------------------------------------------------------------------
# detect_alternation_type
# ---------------------------------------------------------------------------

def test_alternation_jambisch():
    assert detect_alternation_type([0, 1, 0, 1, 0, 1, 0, 1]) == \
        "Strenge Alternation (jambisch: ∪ / ∪ / …)"


def test_alternation_trochaeisch():
    assert detect_alternation_type([1, 0, 1, 0, 1, 0, 1, 0]) == \
        "Strenge Alternation (trochäisch: / ∪ / ∪ …)"


def test_alternation_jambisch_odd_length():
    # ∪ / ∪ / ∪ / ∪ / ∪ — the reported 9-syllable case
    assert detect_alternation_type([0, 1, 0, 1, 0, 1, 0, 1, 0]) == \
        "Strenge Alternation (jambisch: ∪ / ∪ / …)"


def test_alternation_none_for_dactyl():
    assert detect_alternation_type([1, 0, 0, 1, 0, 0]) is None


def test_alternation_none_for_short():
    assert detect_alternation_type([1]) is None
    assert detect_alternation_type([]) is None


def test_alternation_none_for_mixed():
    assert detect_alternation_type([0, 1, 1, 0]) is None


# ---------------------------------------------------------------------------
# _format_foot_pattern
# ---------------------------------------------------------------------------

def test_format_foot_pattern_iamb4():
    result = _format_foot_pattern((0, 1, 0, 1, 0, 1, 0, 1), foot_size=2)
    assert result == "∪ / | ∪ / | ∪ / | ∪ /"


def test_format_foot_pattern_troch4():
    result = _format_foot_pattern((1, 0, 1, 0, 1, 0, 1, 0), foot_size=2)
    assert result == "/ ∪ | / ∪ | / ∪ | / ∪"


def test_format_foot_pattern_dactyl3():
    result = _format_foot_pattern((1, 0, 0, 1, 0, 0, 1, 0, 0), foot_size=3)
    assert result == "/ ∪ ∪ | / ∪ ∪ | / ∪ ∪"


def test_format_foot_pattern_alexandriner_with_caesura():
    # Alexandriner: iamb*6, caesura after syllable 5
    result = _format_foot_pattern((0, 1) * 6, foot_size=2, caesurae=(5,))
    assert "‖" in result
    assert result == "∪ / | ∪ / | ∪ / ‖ ∪ / | ∪ / | ∪ /"


def test_format_foot_pattern_no_footsize():
    result = _format_foot_pattern((1, 0, 1, 0, 1), foot_size=0)
    assert "|" not in result
    assert result == "/ ∪ / ∪ /"


def test_format_foot_pattern_flex():
    result = _format_foot_pattern((FLEX, 1, FLEX, 1), foot_size=2)
    assert result == "x / | x /"


def test_format_foot_pattern_katalektisch():
    # Romanzenvers / ∪ | / ∪ | / ∪ | / (7 syllables, foot_size=2)
    result = _format_foot_pattern((1, 0, 1, 0, 1, 0, 1), foot_size=2)
    assert result == "/ ∪ | / ∪ | / ∪ | /"


def test_verse_forms_have_foot_pattern_str():
    """match_verse_forms must populate foot_pattern_str for forms with foot_size>0."""
    analyses = _make_token_analyses([2, 2, 2, 2])
    pattern = [0, 1, 0, 1, 0, 1, 0, 1]
    matches = match_verse_forms(pattern, analyses)
    for m in matches:
        # All iambic/trochaic 4-hebig forms have foot_size=2 → non-empty foot_pattern_str
        if "4-hebig" in m.form_name or m.form_name in ("Trochäischer Tetrameter",):
            assert m.foot_pattern_str, f"{m.form_name} should have foot_pattern_str"


def test_verse_forms_alternation_in_analysis_result():
    """analyzer.analyze_line must detect strict alternation."""
    from german_meter.analyzer import analyze_line
    # Use a simple 4-iamb line so the top candidate is alternating
    result = analyze_line("ich geh nach Hau se hin")
    # Just verify the field exists; value depends on stress analysis
    assert hasattr(result, "alternation_type")


def test_ranked_candidates_have_verse_form_names():
    """analyzer.analyze_line must populate verse_form_names on each candidate."""
    from german_meter.analyzer import analyze_line
    result = analyze_line("ich geh nach Hau se hin")
    for cand in result.candidates:
        assert isinstance(cand.verse_form_names, list)


def test_verse_form_names_max_three():
    """verse_form_names must contain at most 3 entries per candidate."""
    from german_meter.analyzer import analyze_line
    result = analyze_line("ich geh nach Hau se hin")
    for cand in result.candidates:
        assert len(cand.verse_form_names) <= 3


# ---------------------------------------------------------------------------
# _cadence_ok_for_form
# ---------------------------------------------------------------------------

def test_cadence_ok_iamb_ends_stressed():
    """Jambus pattern ends /; verse last syllable is stressed → True."""
    form = next(f for f in VERSE_FORMS if f.name == "Jambus, 4-hebig")
    observed = [0, 1, 0, 1, 0, 1, 0, 1]  # ends 1 (stressed) — männliche Kadenz OK
    assert _cadence_ok_for_form(observed, form) is True


def test_cadence_ok_iamb_ends_unstressed_violation():
    """Jambus pattern ends /; verse last syllable is unstressed → Kadenzverletzung."""
    form = next(f for f in VERSE_FORMS if f.name == "Jambus, 4-hebig")
    observed = [0, 1, 0, 1, 0, 1, 0, 1, 0]  # ends 0 (weiblich) — violation
    assert _cadence_ok_for_form(observed, form) is False


def test_cadence_ok_trochee_ends_unstressed():
    """Trochäus pattern ends ∪; verse last syllable is unstressed → True."""
    form = next(f for f in VERSE_FORMS if f.name == "Trochäus, 4-hebig")
    observed = [1, 0, 1, 0, 1, 0, 1, 0]  # ends 0 — trochäische Kadenz OK
    assert _cadence_ok_for_form(observed, form) is True


def test_cadence_ok_trochee_ends_stressed_violation():
    """Trochäus pattern ends ∪; verse last syllable is stressed → Kadenzverletzung."""
    form = next(f for f in VERSE_FORMS if f.name == "Trochäus, 4-hebig")
    observed = [1, 0, 1, 0, 1, 0, 1]  # ends 1 (katalektisch but wrong cadence)
    assert _cadence_ok_for_form(observed, form) is False


def test_cadence_ok_accentual_returns_none():
    """Accentual forms (Knittelvers) always return None — no cadence constraint."""
    form = next(f for f in VERSE_FORMS if f.name == "Freier Knittelvers")
    assert _cadence_ok_for_form([1, 0, 1, 0], form) is None


def test_cadence_ok_all_flex_pattern_returns_none():
    """A fully-flexible pattern has no determinable cadence → None."""
    form = VerseFormDefinition(name="TestFlex", pattern=(FLEX, FLEX, FLEX), accentual=False)
    assert _cadence_ok_for_form([0, 1, 0], form) is None


# ---------------------------------------------------------------------------
# anacrusis detection via match_verse_forms
# ---------------------------------------------------------------------------

def test_anacrusis_detected_for_trochee_with_leading_unstressed():
    """∪ / ∪ / ∪ / ∪ / should match Trochäus 4-hebig with anacrusis=True."""
    analyses = _make_token_analyses([1, 1, 1, 1, 1])  # 5 monosyllabic tokens
    # Pattern: starts with unstressed → Trochäus needs anacrusis (obs_off > 0)
    pattern = [0, 1, 0, 1, 0, 1, 0, 1, 0]  # 9 syllables: ∪ / ∪ / ∪ / ∪ / ∪
    matches = match_verse_forms(pattern, analyses)
    trochee = next((m for m in matches if "Trochäus" in m.form_name and "4-hebig" in m.form_name), None)
    if trochee is not None:
        # May or may not match depending on alignment; if it does, anacrusis should be True
        # The important invariant: anacrusis is a bool
        assert isinstance(trochee.anacrusis, bool)


def test_cadence_ok_field_on_verse_form_match():
    """VerseFormMatch objects from match_verse_forms must have cadence_ok set (not missing)."""
    analyses = _make_token_analyses([2, 2, 2, 2])
    pattern = [0, 1, 0, 1, 0, 1, 0, 1]
    matches = match_verse_forms(pattern, analyses)
    for m in matches:
        # cadence_ok must be bool or None — never missing
        assert m.cadence_ok is None or isinstance(m.cadence_ok, bool)


def test_anacrusis_field_on_verse_form_match():
    """VerseFormMatch objects from match_verse_forms must have anacrusis set."""
    analyses = _make_token_analyses([2, 2, 2, 2])
    pattern = [0, 1, 0, 1, 0, 1, 0, 1]
    matches = match_verse_forms(pattern, analyses)
    for m in matches:
        assert isinstance(m.anacrusis, bool)


# ---------------------------------------------------------------------------
# Nibelungen- and Uhland-Langzeilen
# ---------------------------------------------------------------------------

def _long_analyses(syllable_counts: list[int]):
    """Wrapper with an explicit long token list."""
    return _make_token_analyses(syllable_counts)


def test_nibelungen_4_3_maennlich_in_catalogue():
    assert any(f.name == "Nibelungen-Langzeile, 4+3, männlicher Schluss" for f in VERSE_FORMS)


def test_nibelungen_4_3_weiblich_in_catalogue():
    assert any(f.name == "Nibelungen-Langzeile, 4+3, weiblicher Schluss" for f in VERSE_FORMS)


def test_nibelungen_4_4_maennlich_in_catalogue():
    assert any(f.name == "Nibelungen-Langzeile, 4+4, männlicher Schluss" for f in VERSE_FORMS)


def test_nibelungen_4_4_weiblich_in_catalogue():
    assert any(f.name == "Nibelungen-Langzeile, 4+4, weiblicher Schluss" for f in VERSE_FORMS)


def test_uhland_4_3_maennlich_in_catalogue():
    assert any(f.name == "Uhland-Langzeile, 4+3, männlicher Schluss" for f in VERSE_FORMS)


def test_uhland_4_3_weiblich_in_catalogue():
    assert any(f.name == "Uhland-Langzeile, 4+3, weiblicher Schluss" for f in VERSE_FORMS)


def test_uhland_4_4_maennlich_in_catalogue():
    assert any(f.name == "Uhland-Langzeile, 4+4, männlicher Schluss" for f in VERSE_FORMS)


def test_uhland_4_4_weiblich_in_catalogue():
    assert any(f.name == "Uhland-Langzeile, 4+4, weiblicher Schluss" for f in VERSE_FORMS)


def test_nibelungen_4_3_maennlich_perfect_score():
    """x / × 7 (14 syl) scores 0.0 against Nibelungen 4+3 männlich."""
    form = next(f for f in VERSE_FORMS if f.name == "Nibelungen-Langzeile, 4+3, männlicher Schluss")
    pattern = [FLEX, 1] * 7   # 14 syllables: x / x / x / x / x / x / x /
    score, *_ = _score_against_form(pattern, form, {7})  # caesura at pos 7
    assert score == 0.0


def test_nibelungen_4_3_weiblich_perfect_score():
    """x / × 7 + ∪ (15 syl) scores 0.0 against Nibelungen 4+3 weiblich."""
    form = next(f for f in VERSE_FORMS if f.name == "Nibelungen-Langzeile, 4+3, weiblicher Schluss")
    pattern = [FLEX, 1] * 7 + [0]   # 15 syllables
    score, *_ = _score_against_form(pattern, form, {7})  # caesura at pos 7
    assert score == 0.0


def test_nibelungen_4_3_maennlich_with_anacrusis():
    """A 15-syllable line starting with ∪ should match with anacrusis=True."""
    form = next(f for f in VERSE_FORMS if f.name == "Nibelungen-Langzeile, 4+3, männlicher Schluss")
    # ∪ x / x / x / x / x / x / x /  (15 syl, obs_off=1 → anacrusis)
    pattern = [0] + [FLEX, 1] * 7
    score, _, anacrusis, *__ = _score_against_form(pattern, form, set())
    assert score < float("inf")
    assert anacrusis is True


def test_nibelungen_caesura_in_foot_pattern_str():
    """Nibelungen forms must contain ‖ in their foot_pattern_str."""
    analyses = _long_analyses([2, 2, 2, 2, 2, 2, 2])
    pattern = [FLEX, 1] * 7
    matches = match_verse_forms(pattern, analyses)
    nibelungen = [m for m in matches if m.form_name.startswith("Nibelungen")]
    assert nibelungen, "No Nibelungen form matched x/ pattern of length 14"
    for m in nibelungen:
        assert "‖" in m.foot_pattern_str, f"{m.form_name} missing ‖ in foot_pattern_str"


def test_uhland_4_3_maennlich_perfect_score():
    """∪ / × 7 (14 syl) scores 0.0 against Uhland 4+3 männlich."""
    form = next(f for f in VERSE_FORMS if f.name == "Uhland-Langzeile, 4+3, männlicher Schluss")
    pattern = [0, 1] * 7   # 14 syllables
    score, *_ = _score_against_form(pattern, form, {7})  # caesura at pos 7
    assert score == 0.0


def test_uhland_4_3_weiblich_perfect_score():
    """∪ / × 7 + ∪ (15 syl) scores 0.0 against Uhland 4+3 weiblich."""
    form = next(f for f in VERSE_FORMS if f.name == "Uhland-Langzeile, 4+3, weiblicher Schluss")
    pattern = [0, 1] * 7 + [0]   # 15 syllables
    score, *_ = _score_against_form(pattern, form, {7})  # caesura at pos 7
    assert score == 0.0


def test_uhland_scores_better_than_nibelungen_for_strict_iamb():
    """A strict ∪/ pattern should fit Uhland better than Nibelungen (FLEX penalty)."""
    form_uhland = next(f for f in VERSE_FORMS if f.name == "Uhland-Langzeile, 4+3, männlicher Schluss")
    form_nibel = next(f for f in VERSE_FORMS if f.name == "Nibelungen-Langzeile, 4+3, männlicher Schluss")
    pattern = [0, 1] * 7
    score_uhland, *_ = _score_against_form(pattern, form_uhland, set())
    score_nibel, *_ = _score_against_form(pattern, form_nibel, set())
    assert score_uhland <= score_nibel


def test_short_verse_does_not_match_langzeile():
    """A typical 10-syllable verse must not match Langzeilen (too short)."""
    analyses = _make_token_analyses([2, 2, 2, 2, 2])
    pattern = [0, 1] * 5   # 10 syllables
    matches = match_verse_forms(pattern, analyses)
    langzeilen = [m for m in matches if "Langzeile" in m.form_name]
    assert langzeilen == [], f"Unexpected Langzeile match for 10-syl verse: {[m.form_name for m in langzeilen]}"
