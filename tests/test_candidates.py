from german_meter.models import LexiconEntry
from german_meter.stress.candidates import generate_stress_candidates


class MockLexicon:
    def lookup(self, word: str):
        if word == "Katze":
            return [LexiconEntry(ipa="ˈkat͡sə", source="wiktionary", confidence=0.75)]
        return []

    def known_words(self):
        return set()


def test_generate_stress_candidates_inherits_lemma_lexicon_pattern():
    candidates = generate_stress_candidates(
        word="Katzen",
        syllables=["Kat", "zen"],
        lexicon=MockLexicon(),
        lemma="Katze",
    )

    inherited = next(candidate for candidate in candidates if candidate.pattern == [2, 0])
    assert inherited.source == "wiktionary"
    assert "lemma_inherited" in inherited.notes


class MockMonosyllabicLexicon:
    def lookup(self, word: str):
        if word == "Ruh":
            return [LexiconEntry(ipa="ʁuː", source="wiktionary", confidence=0.75)]
        return []

    def known_words(self):
        return set()


def test_generate_stress_candidates_uses_stressed_monosyllabic_ipa():
    candidates = generate_stress_candidates(
        word="Ruh",
        syllables=["Ruh"],
        lexicon=MockMonosyllabicLexicon(),
    )

    lexicon_candidate = next(candidate for candidate in candidates if candidate.source == "wiktionary")
    assert lexicon_candidate.pattern == [2]


class MockCompoundLexicon:
    def lookup(self, word: str):
        return []

    def known_words(self):
        return {"Berge", "Berges", "Höhn", "Höhen", "Bergeshöhen"}


def test_generate_stress_candidates_adds_compound_candidate_for_monosyllabic_head():
    candidates = generate_stress_candidates(
        word="Bergeshöhn",
        syllables=["Ber", "ges", "höhn"],
        lexicon=MockCompoundLexicon(),
    )

    compound_candidate = next(candidate for candidate in candidates if candidate.pattern == [2, 0, 2])
    assert compound_candidate.source == "compound_fallback"
    assert "compound_monosyllabic_head" in compound_candidate.notes


class MockContractedLexicon:
    def lookup(self, word: str):
        if word == "Bergeshöhen":
            return [LexiconEntry(ipa="ˈbɛʁɡəsˌhøːən", source="wiktionary", confidence=0.75)]
        return []

    def known_words(self):
        return set()


def test_generate_stress_candidates_uses_expanded_form_for_contracted_word():
    candidates = generate_stress_candidates(
        word="Bergeshöhn",
        syllables=["Ber", "ges", "höhn"],
        lexicon=MockContractedLexicon(),
    )

    contracted_candidate = next(candidate for candidate in candidates if candidate.source == "wiktionary")
    assert contracted_candidate.pattern == [2, 0, 2]
    assert "contracted_variant" in contracted_candidate.notes
    assert "expanded_form:Bergeshöhen" in contracted_candidate.notes


class MockLookupCompoundLexicon:
    def lookup(self, word: str):
        entries = {
            "Wolke": LexiconEntry(ipa="ˈvɔlkə", source="wiktionary", confidence=0.75),
            "Wolken": LexiconEntry(ipa="ˈvɔlkn̩", source="wiktionary", confidence=0.75),
            "Dunst": LexiconEntry(ipa="dʊnst", source="wiktionary", confidence=0.75),
        }
        entry = entries.get(word)
        return [entry] if entry is not None else []

    def known_words(self):
        return set()


def test_generate_stress_candidates_can_infer_compound_from_lookup_backed_parts():
    candidates = generate_stress_candidates(
        word="Wolkendunst",
        syllables=["Wol", "ken", "dunst"],
        lexicon=MockLookupCompoundLexicon(),
    )

    compound_candidate = next(candidate for candidate in candidates if candidate.pattern == [2, 0, 2])
    assert compound_candidate.source == "compound_fallback"
    assert any(note.startswith("compound_parts:") for note in compound_candidate.notes)