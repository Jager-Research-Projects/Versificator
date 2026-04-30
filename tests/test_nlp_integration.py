"""Tests for spaCy and DEMorphy NLP integrations."""

import pytest


def test_spacy_analyzer_is_function_word_by_pos():
    """Test POS-based function word detection."""

    pytest.importorskip("spacy")
    from german_meter.nlp.spacy_analyzer import SpacyAnalyzer

    analyzer = SpacyAnalyzer()

    assert analyzer.is_function_word_by_pos("DET")  # Determiners
    assert analyzer.is_function_word_by_pos("ADP")  # Adpositions
    assert not analyzer.is_function_word_by_pos("NOUN")  # Nouns
    assert not analyzer.is_function_word_by_pos("ADJ")  # Adjectives


def test_spacy_analyzer_tokenization():
    """Test spaCy tokenization and POS tagging."""

    pytest.importorskip("spacy")
    from german_meter.nlp.spacy_analyzer import SpacyAnalyzer

    analyzer = SpacyAnalyzer()
    tokens = analyzer.analyze("Der Vogel singt")

    assert len(tokens) == 3
    assert tokens[0].text == "Der"
    assert tokens[0].pos == "DET"
    assert tokens[2].text == "singt"
    assert tokens[2].pos == "VERB"


def test_demorphy_analyzer_initialization():
    """Test DEMorphy analyzer can be instantiated (optional dependency)."""

    pytest.importorskip("demorphy")
    from german_meter.nlp.demorphy_analyzer import DemorpyAnalyzer

    analyzer = DemorpyAnalyzer()
    analysis = analyzer.analyze("Hausfrau")

    assert analysis.word == "Hausfrau"
    assert analysis.decompositions


def test_enrich_tokens_with_spacy():
    """Test token enrichment with spaCy data."""

    pytest.importorskip("spacy")
    from german_meter.models import Token
    from german_meter.nlp.spacy_analyzer import SpacyAnalyzer
    from german_meter.tokenizer import enrich_tokens_with_spacy

    analyzer = SpacyAnalyzer()
    tokens = [
        Token(text="Der", normalized="der"),
        Token(text="Vogel", normalized="vogel"),
    ]

    enriched = enrich_tokens_with_spacy(tokens, analyzer)

    assert enriched[0].lemma is not None
    assert enriched[0].pos is not None
    assert enriched[0].is_function_word  # DET tag
    assert not enriched[1].is_function_word  # NOUN tag


def test_enrich_tokens_keinen_stays_function_word_with_non_function_pos():
    """Pronoun-like inflected forms should stay function words even with noisy POS tags."""

    from german_meter.models import Token
    from german_meter.nlp.spacy_analyzer import SpacyToken
    from german_meter.tokenizer import enrich_tokens_with_spacy

    class MockAnalyzer:
        def analyze(self, text: str):
            return [
                SpacyToken(
                    text="deinen",
                    lemma="dein",
                    pos="ADJ",
                    tag="ADJA",
                    is_stop=True,
                ),
                SpacyToken(
                    text="keinen",
                    lemma="kein",
                    pos="ADJ",
                    tag="ADJA",
                    is_stop=True,
                ),
            ]

        def is_function_word_by_pos(self, pos: str) -> bool:
            return False

    tokens = [
        Token(text="deinen", normalized="deinen", is_function_word=False),
        Token(text="keinen", normalized="keinen", is_function_word=False),
    ]

    enriched = enrich_tokens_with_spacy(tokens, MockAnalyzer())

    assert enriched[0].is_function_word
    assert enriched[1].is_function_word


def test_demorphy_rules_infinitive_stem_stressed_and_ending_weak():
    from german_meter.nlp.demorphy_analyzer import MorphologicalAnalysis
    from german_meter.stress.nlp_rules import generate_demorphy_based_candidates

    class MockDemorphy:
        def analyze(self, word: str):
            return MorphologicalAnalysis(
                word=word,
                decompositions=[["lieb", "en"]],
                stems=["lieb"],
                prefixes=[],
                suffixes=["en"],
            )

    candidates = generate_demorphy_based_candidates("lieben", 2, MockDemorphy())
    patterns = [pattern for pattern, _, _ in candidates]
    assert [2, 0] in patterns


def test_demorphy_rules_compound_assigns_stress_to_lexical_parts():
    from german_meter.nlp.demorphy_analyzer import MorphologicalAnalysis
    from german_meter.stress.nlp_rules import generate_demorphy_based_candidates

    class MockDemorphy:
        def analyze(self, word: str):
            return MorphologicalAnalysis(
                word=word,
                decompositions=[["Leben", "s", "Versicherung"]],
                stems=["leben", "versicherung"],
                prefixes=[],
                suffixes=[],
            )

    candidates = generate_demorphy_based_candidates("Lebensversicherung", 6, MockDemorphy())
    assert candidates
    assert any(pattern[0] == 2 and pattern.count(2) >= 2 for pattern, _, _ in candidates)
