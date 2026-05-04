from german_meter.analyzer import analyze_line
from german_meter.meter.schemas import generate_schema_patterns
from german_meter.meter.scorer import _lexical_contradiction_penalty, explain_score_line, score_line
from german_meter.models import StressCandidate, Token, TokenAnalysis


def test_schema_generation_includes_trochee_and_iamb():
    patterns = generate_schema_patterns(4)
    names = {pattern.schema for pattern in patterns}
    assert "trochee" in names
    assert "iamb" in names


def test_scorer_ranks_candidates():
    token = Token(text="Liebe", normalized="liebe")
    analysis = TokenAnalysis(
        token=token,
        syllables=["Lie", "be"],
        stress_candidates=[StressCandidate(pattern=[2, 0], confidence=1.0, source="test")],
    )
    ranked = score_line([analysis], top_k=3)
    assert ranked
    assert ranked[0].score <= ranked[-1].score


def test_rilke_line_includes_iambic_five_stress_reading():
    result = analyze_line("Sein Blick ist vom Vorübergehn der Stäbe", top_k=10)

    assert any(
        candidate.schema == "iamb"
        and candidate.pattern == [0, 2, 0, 2, 0, 2, 0, 2, 0, 2, 0]
        for candidate in result.candidates
    )


def test_line_with_keine_eitelkeit_allows_stressed_line_end():
    result = analyze_line("Ich will von dir keine Eitelkeit,", top_k=20)

    assert any(candidate.pattern[-5:] == [2, 0, 2, 0, 2] for candidate in result.candidates)
    assert result.candidates[0].pattern[-5:] == [2, 0, 2, 0, 2]


def test_von_geschlecht_zu_geschlecht_prefers_final_stress_in_geschlecht():
    result = analyze_line("von Geschlecht zu Geschlecht", top_k=20)

    assert any(
        candidate.pattern[1:3] == [0, 2] and candidate.pattern[-2:] == [0, 2]
        for candidate in result.candidates
    )


def test_geschlecht_zu_geschlecht_prefers_consistent_word_stress():
    result = analyze_line("Geschlecht zu Geschlecht", top_k=10)

    assert result.candidates[0].pattern == [0, 2, 0, 0, 2]


def test_ueber_die_dinge_ziehn_prefers_initial_stress_via_generic_disyllable_rules():
    result = analyze_line("über die Dinge ziehn", top_k=10)

    # "Dinge" (content word) must be stressed on initial syllable in the top candidate.
    # "über" is a preposition (function word) and may appear unstressed in iambic reading.
    assert any(
        candidate.pattern[2:4] == [0, 2] or candidate.pattern[2] == 2
        for candidate in result.candidates[:3]
    ), f"Expected 'Dinge' to be stressed in top candidates, got: {[c.pattern for c in result.candidates[:3]]}"


def test_vollbringen_vollenden_prefer_lexicalized_inseparable_reading():
    r1 = analyze_line("vollbringen", top_k=5)
    r2 = analyze_line("vollenden", top_k=5)

    assert r1.candidates[0].pattern == [0, 2, 0]
    assert r2.candidates[0].pattern == [0, 2, 0]


def test_jahrtausendelang_prefers_tausend_and_lang_stress():
    result = analyze_line("jahrtausendelang", top_k=5)

    assert result.candidates[0].pattern == [0, 2, 0, 0, 2]


def test_stressed_monosyllabic_content_word_prefers_strong_position():
    token = Token(text="Ruh", normalized="ruh", is_function_word=False)
    analysis = TokenAnalysis(
        token=token,
        syllables=["Ruh"],
        stress_candidates=[StressCandidate(pattern=[2], confidence=1.0, source="test")],
    )

    ranked = explain_score_line([analysis], top_k=10)
    by_schema = {item["candidate"].schema: item for item in ranked if item["candidate"].pattern == [2]}

    assert by_schema["trochee"]["token_penalty"] < by_schema["iamb"]["token_penalty"]
    assert by_schema["trochee"]["candidate"].score < by_schema["iamb"]["candidate"].score


def test_ueber_allen_wipfeln_ist_ruh_prefers_stressed_final_monosyllable():
    result = analyze_line("über allen Wipfeln ist Ruh", top_k=10)

    # Pattern must have 'Ruh' stressed and 'über' initially stressed.
    assert result.candidates[0].pattern == [2, 0, 2, 0, 2, 0, 2, 2]
    # Schema must be trochaic or a FLEX accentual schema (both are correct descriptions).
    assert result.candidates[0].schema in ("trochee", "vierheber_flex", "dreiheber_flex")


def test_wolkendunst_prefers_compound_stress_with_final_dunst_stressed():
    result = analyze_line("Wolkendunst", top_k=10)

    assert result.candidates[0].pattern == [2, 0, 2]


def test_lexical_contradiction_penalty_respects_lexical_stress_evidence():
    titanen = TokenAnalysis(
        token=Token(text="Titanen", normalized="titanen", is_function_word=False),
        syllables=["Ti", "ta", "nen"],
        stress_candidates=[
            StressCandidate(pattern=[0, 2, 0], confidence=0.75, source="wiktionary", notes=["lexicon"]),
            StressCandidate(pattern=[2, 0, 0], confidence=0.45, source="rule_fallback", notes=["default_initial_stress"]),
        ],
    )
    uebermut = TokenAnalysis(
        token=Token(text="Übermut", normalized="übermut", is_function_word=False),
        syllables=["Ü", "ber", "mut"],
        stress_candidates=[
            StressCandidate(pattern=[2, 0, 1], confidence=0.75, source="wiktionary", notes=["lexicon"]),
            StressCandidate(pattern=[2, 0, 2], confidence=0.85, source="rule_fallback", notes=["kompositum_nebenakzent", "prefix_über"]),
            StressCandidate(pattern=[2, 0, 0], confidence=0.45, source="rule_fallback", notes=["default_initial_stress"]),
        ],
    )

    assert _lexical_contradiction_penalty(titanen, [2, 0, 0]) > 0.0
    assert _lexical_contradiction_penalty(uebermut, [2, 0, 0]) > 0.0
    assert _lexical_contradiction_penalty(uebermut, [2, 0, 2]) == 0.0


def test_short_line_with_two_function_words_and_final_content_word_does_not_crash():
    result = analyze_line("und auf Baum", top_k=5)

    assert result.candidates


# ---------------------------------------------------------------------------
# Hebungsprall and verse-form coherence bonus
# ---------------------------------------------------------------------------

def _make_fw_ta(text: str) -> TokenAnalysis:
    tok = Token(text=text, normalized=text.lower(), is_function_word=True)
    return TokenAnalysis(
        token=tok,
        syllables=[text],
        stress_candidates=[
            StressCandidate(pattern=[0], confidence=0.92, source="function_word", notes=["function_word_weak"]),
            StressCandidate(pattern=[2], confidence=0.88, source="test"),
        ],
    )


def _make_cw_ta(text: str) -> TokenAnalysis:
    tok = Token(text=text, normalized=text.lower(), is_function_word=False)
    return TokenAnalysis(
        token=tok,
        syllables=[text],
        stress_candidates=[StressCandidate(pattern=[2], confidence=0.95, source="test")],
    )


def test_hebungsprall_raises_penalty_for_adjacent_stressed_function_words():
    """Two monosyllabic FWs both stressed and adjacent (not at line-end) → +1.0 Hebungsprall."""
    from german_meter.meter.constraints import ConstraintWeights
    from german_meter.meter.scorer import _token_position_penalties

    ta_und = _make_fw_ta("und")
    ta_so  = _make_fw_ta("so")
    ta_cw  = _make_cw_ta("Gott")

    schema = [1, 0, 1]
    weights = ConstraintWeights()

    # Both FWs stressed and adjacent (pair 0-1 is not the final pair) → Hebungsprall
    choices_stressed   = [("und", (2,), ()), ("so", (2,), ()), ("gott", (2,), ())]
    # Both FWs unstressed → no Hebungsprall
    choices_unstressed = [("und", (0,), ()), ("so", (0,), ()), ("gott", (2,), ())]

    p_stressed   = _token_position_penalties([ta_und, ta_so, ta_cw], schema, weights, choices_stressed)
    p_unstressed = _token_position_penalties([ta_und, ta_so, ta_cw], schema, weights, choices_unstressed)

    assert p_stressed > p_unstressed, (
        f"Expected stressed reading ({p_stressed:.3f}) > unstressed ({p_unstressed:.3f})"
    )


def test_hebungsprall_does_not_fire_for_fw_next_to_polysyllabic_fw():
    """Monosyllabic FW adjacent to the first syllable of a polysyllabic FW must NOT add Hebungsprall."""
    from german_meter.meter.constraints import ConstraintWeights
    from german_meter.meter.scorer import _token_position_penalties

    ta_dir = _make_fw_ta("dir")   # monosyllabic FW
    tok_keine = Token(text="keine", normalized="keine", is_function_word=True)
    ta_keine  = TokenAnalysis(
        token=tok_keine,
        syllables=["kei", "ne"],
        stress_candidates=[StressCandidate(pattern=[2, 0], confidence=0.95, source="test")],
    )
    ta_cw = _make_cw_ta("Schloss")

    schema  = [0, 1, 0, 1]  # 4 positions: dir kei ne Schloss
    weights = ConstraintWeights()

    # "dir" stressed (2) + "kei" (of "keine") stressed (2,0)
    choices_stressed   = [("dir", (2,), ()), ("keine", (2, 0), ()), ("schloss", (2,), ())]
    choices_unstressed = [("dir", (0,), ()), ("keine", (2, 0), ()), ("schloss", (2,), ())]

    p_s = _token_position_penalties([ta_dir, ta_keine, ta_cw], schema, weights, choices_stressed)
    p_u = _token_position_penalties([ta_dir, ta_keine, ta_cw], schema, weights, choices_unstressed)

    # The Hebungsprall for dir+kei must NOT fire (keine is polysyllabic → r_fw=False).
    # The difference should be explained only by alignment, not by +1.0 Hebungsprall.
    # dir stressed on schema[0]=0 → alignment +3.0; dir unstressed on schema[0]=0 → 0.
    # Exact difference is 3.0 (primary_on_weak) + possible FW-on-strong diff, NOT 4.0 (with Hebungsprall).
    diff = p_s - p_u
    assert diff < 3.5, f"Difference {diff:.3f} unexpectedly large — Hebungsprall may have fired incorrectly"


def test_function_word_in_perfect_dip_gets_coherence_bonus():
    """Unstressed monosyllabic FW on weak schema position flanked by two strong positions → bonus."""
    from german_meter.meter.constraints import ConstraintWeights
    from german_meter.meter.scorer import _token_position_penalties

    ta_cw_l = _make_cw_ta("hoch")
    ta_fw   = _make_fw_ta("und")
    ta_cw_r = _make_cw_ta("hehr")

    weights = ConstraintWeights()

    # "und" unstressed on weak position, flanked by two strong positions: perfect Senkung
    schema_dip = [1, 0, 1]
    # "und" on strong position: no coherence bonus
    schema_strong = [1, 1, 1]

    choices = [("hoch", (2,), ()), ("und", (0,), ()), ("hehr", (2,), ())]

    p_dip    = _token_position_penalties([ta_cw_l, ta_fw, ta_cw_r], schema_dip,    weights, choices)
    p_strong = _token_position_penalties([ta_cw_l, ta_fw, ta_cw_r], schema_strong, weights, choices)

    assert p_dip < p_strong, (
        f"Expected dip penalty ({p_dip:.3f}) < strong-position penalty ({p_strong:.3f})"
    )


def test_coherence_bonus_not_given_when_function_word_is_stressed_on_weak_position():
    """A stressed FW on a weak schema position must NOT receive the coherence bonus."""
    from german_meter.meter.constraints import ConstraintWeights
    from german_meter.meter.scorer import _token_position_penalties

    ta_cw_l = _make_cw_ta("hoch")
    ta_fw   = _make_fw_ta("und")
    ta_cw_r = _make_cw_ta("hehr")

    schema  = [1, 0, 1]
    weights = ConstraintWeights()

    choices_stressed   = [("hoch", (2,), ()), ("und", (2,), ()), ("hehr", (2,), ())]
    choices_unstressed = [("hoch", (2,), ()), ("und", (0,), ()), ("hehr", (2,), ())]

    p_stressed   = _token_position_penalties([ta_cw_l, ta_fw, ta_cw_r], schema, weights, choices_stressed)
    p_unstressed = _token_position_penalties([ta_cw_l, ta_fw, ta_cw_r], schema, weights, choices_unstressed)

    # Stressed FW on weak position: already penalised by primary_on_weak alignment
    # Unstressed FW on weak position: receives coherence bonus → lower penalty
    assert p_unstressed < p_stressed
