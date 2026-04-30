from german_meter.stress.ipa import analyze_ipa, ipa_to_stress


def test_ipa_primary_stress():
    assert ipa_to_stress("ˈliːbə") == [2, 0]


def test_ipa_secondary_and_primary():
    assert ipa_to_stress("ˌanaˈpeːst") == [1, 0, 2]


def test_ipa_syllabic_consonant_counts_as_syllable():
    analysis = analyze_ipa("ˈkat͡sn̩")

    assert analysis.pattern == [2, 0]
    assert analysis.syllables == ["ˈkat͡s", "n̩"]


def test_ipa_monosyllable_without_explicit_stress_defaults_to_primary_stress():
    analysis = analyze_ipa("ʁuː")

    assert analysis.pattern == [2]
    assert analysis.syllables == ["ʁuː"]
