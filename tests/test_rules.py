def test_wundersame_nebenakzent():
    patterns = [entry[0] for entry in generate_rule_based_candidates("wundersame", 4)]
    assert [2,0,2,0] in patterns

def test_auferstehn_nebenakzent():
    patterns = [entry[0] for entry in generate_rule_based_candidates("Auferstehn", 3)]
    assert [2,0,2] in patterns
from german_meter.stress.rules import generate_rule_based_candidates


def test_unstressed_prefix_shifts_stress():
    patterns = [entry[0] for entry in generate_rule_based_candidates("verstehen", 3)]
    assert [0, 2, 0] in patterns


def test_nonprefixed_be_word_does_not_get_unstressed_prefix_candidate():
    patterns = [entry[0] for entry in generate_rule_based_candidates("Bergeshöhn", 3)]
    assert [0, 2, 0] not in patterns


def test_stress_attracting_suffix_targets_final_syllable():
    patterns = [entry[0] for entry in generate_rule_based_candidates("Nation", 2)]
    assert [0, 2] in patterns


def test_heit_keit_suffix_keeps_stem_and_suffix_stress():
    patterns = [entry[0] for entry in generate_rule_based_candidates("Eitelkeit", 3)]
    assert [2, 0, 2] in patterns


def test_ge_disyllabic_words_allow_final_stress():
    for word in ("Geschlecht", "Gericht", "Gesicht", "Gewalt"):
        patterns = [entry[0] for entry in generate_rule_based_candidates(word, 2)]
        assert [0, 2] in patterns


def test_voll_lexicalized_inseparable_verbs_prefer_stem_stress():
    for word in ("vollbringen", "vollenden"):
        patterns = [entry[0] for entry in generate_rule_based_candidates(word, 3)]
        assert [0, 2, 0] in patterns


def test_voll_separable_default_keeps_prefix_stress():
    patterns = [entry[0] for entry in generate_rule_based_candidates("volldroehnen", 3)]
    assert [2, 0, 0] in patterns


def test_lang_derivation_inherits_base_stress_and_stresses_final_lang():
    patterns_tausend = [entry[0] for entry in generate_rule_based_candidates("jahrtausendelang", 5)]
    patterns_hundert = [entry[0] for entry in generate_rule_based_candidates("jahrhundertelang", 5)]
    patterns_million = [entry[0] for entry in generate_rule_based_candidates("jahrmillionenlang", 5)]

    assert [0, 2, 0, 0, 2] in patterns_tausend
    assert [2, 0, 0, 0, 2] in patterns_hundert
    assert [2, 0, 0, 0, 2] in patterns_million


def test_voruebergehn_gets_ueber_component_pattern():
    patterns = [entry[0] for entry in generate_rule_based_candidates("Vorübergehn", 4)]
    assert [0, 2, 0, 2] in patterns


def test_vorueberfliegen_gets_vorueber_component_pattern():
    patterns = [entry[0] for entry in generate_rule_based_candidates("Vorüberfliegen", 5)]
    assert [0, 2, 0, 2, 0] in patterns


def test_hinueberfliegen_gets_ueber_component_pattern():
    patterns = [entry[0] for entry in generate_rule_based_candidates("Hinüberfliegen", 5)]
    assert [0, 2, 0, 2, 0] in patterns


def test_daruebergehen_gets_ueber_component_pattern():
    patterns = [entry[0] for entry in generate_rule_based_candidates("Darübergehen", 5)]
    assert [0, 2, 0, 2, 0] in patterns
