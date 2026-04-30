"""spaCy-backed linguistic analysis for German text."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class SpacyToken:
    """Enhanced token with spaCy linguistic features."""

    text: str
    lemma: str
    pos: str  # Part-of-speech tag (NOUN, VERB, DET, ADP, etc.)
    tag: str  # Fine-grained tag (e.g., NN, VV, ART)
    is_stop: bool


class SpacyAnalyzer:
    """Wrapper for spaCy German NLP pipeline."""

    def __init__(self):
        try:
            import spacy

            self._nlp = spacy.load("de_core_news_sm")
        except ImportError:
            raise ImportError(
                "spacy is required. Install with: pip install spacy "
                "and download the model with: python -m spacy download de_core_news_sm"
            )
        except OSError:
            raise OSError(
                "German spaCy model not found. Download it with: "
                "python -m spacy download de_core_news_sm"
            )

    def analyze(self, text: str) -> list[SpacyToken]:
        """Tokenize and analyze German text with spaCy."""

        doc = self._nlp(text)
        tokens: list[SpacyToken] = []
        for token in doc:
            if token.is_punct or token.is_space:
                continue
            tokens.append(
                SpacyToken(
                    text=token.text,
                    lemma=token.lemma_,
                    pos=token.pos_,
                    tag=token.tag_,
                    is_stop=token.is_stop,
                )
            )
        return tokens

    def is_function_word_by_pos(self, pos: str) -> bool:
        """Determine if a POS tag represents a function word."""

        # German POS categories for function words: DET, ADP, CCONJ, SCONJ, PRON, AUX
        return pos in ("DET", "ADP", "CCONJ", "SCONJ", "PRON", "AUX", "PART")
