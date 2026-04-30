from german_meter.morphology.compounds import split_compound


def test_compound_splitting_with_linking_element():
    lexicon = {"Leben", "Versicherung", "Lebensversicherung"}
    analyses = split_compound("Lebensversicherung", lexicon)
    assert ["Leben", "s", "versicherung"] in analyses
    assert ["Lebensversicherung"] in analyses
