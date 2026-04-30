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

    assert result.candidates[0].pattern == [2, 0, 0, 2, 0, 2]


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

    assert result.candidates[0].pattern == [2, 0, 2, 0, 2, 0, 2, 2]
    assert result.candidates[0].schema == "trochee"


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
