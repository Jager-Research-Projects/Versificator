"""Tokenization utilities for German verse lines."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from .morphology.inflection import is_inflected_pronominal_form
from .models import Token

if TYPE_CHECKING:
    from .nlp.spacy_analyzer import SpacyAnalyzer

_WORD_RE = re.compile(r"[A-Za-zÄÖÜäöüß]+", re.UNICODE)
_FUNCTION_WORDS = {
    "der",
    "die",
    "das",
    "dem",
    "den",
    "des",
    "ein",
    "eine",
    "einer",
    "eines",
    "einem",
    "kein",
    "keine",
    "keiner",
    "keinem",
    "keinen",
    "und",
    "oder",
    "ist",
    "im",
    "in",
    "am",
    "an",
    "zu",
    "auf",
    "über",
    "ueber",
    "von",
    "vom",
    "mit",
    "ich",
    "du",
    "er",
    "sie",
    "es",
    "wir",
    "ihr",
    "mein",
    "meine",
    "meiner",
    "meinem",
    "meinen",
    "dein",
    "deine",
    "deiner",
    "deinem",
    "deinen",
    "sein",
    "seine",
    "seiner",
    "seinem",
    "seinen",
    "ihr",
    "ihre",
    "ihrer",
    "ihrem",
    "ihren",
    "unser",
    "unsere",
    "unserer",
    "unserem",
    "unseren",
    "euer",
    "eure",
    "eurer",
    "eurem",
    "euren",
    "nicht",
}


def tokenize(line: str) -> list[Token]:
    """Tokenize a line while preserving punctuation metadata per token."""

    matches = list(_WORD_RE.finditer(line))
    tokens: list[Token] = []
    for index, match in enumerate(matches):
        before_start = matches[index - 1].end() if index > 0 else 0
        after_end = matches[index + 1].start() if index < len(matches) - 1 else len(line)

        punctuation_before = _extract_punctuation(line[before_start : match.start()])
        punctuation_after = _extract_punctuation(line[match.end() : after_end])

        text = match.group(0)
        normalized = text.lower()
        tokens.append(
            Token(
                text=text,
                normalized=normalized,
                is_function_word=normalized in _FUNCTION_WORDS or is_inflected_pronominal_form(normalized),
                punctuation_before=punctuation_before,
                punctuation_after=punctuation_after,
            )
        )
    return tokens


def _extract_punctuation(fragment: str) -> list[str]:
    return [ch for ch in fragment if not ch.isspace()]


# Degree adverbs that are prosodically weak (clitic-like) when immediately
# followed by an adjective or adverb.  In that position they behave like
# pre-adjectival particles ("so hoch", "sehr schön") and should be treated
# as function words regardless of POS assignment.
_DEGREE_ADVERBS_BEFORE_ADJ = {
    "so",
    "sehr",
    "recht",
    "ganz",
    "viel",
    "wohl",
    "fast",
    "kaum",
    "noch",
    "doch",
    "nun",
}


def enrich_tokens_with_spacy(tokens: list[Token], analyzer: SpacyAnalyzer) -> list[Token]:
    """Enrich tokens with spaCy linguistic features (lemma, POS, is_function_word override)."""

    text = " ".join(token.text for token in tokens)
    spacy_tokens = analyzer.analyze(text)

    # Map spaCy tokens back to our tokens by text match
    spacy_by_text: dict[str, list] = {}
    for st in spacy_tokens:
        spacy_by_text.setdefault(st.text, []).append(st)

    enriched: list[Token] = []
    for token in tokens:
        spacy_matches = spacy_by_text.get(token.text, [])
        if spacy_matches:
            spacy_token = spacy_matches.pop(0)
            token.lemma = spacy_token.lemma
            token.pos = spacy_token.pos
            # Keep lexical/function-word heuristics and add POS signal.
            token.is_function_word = (
                token.is_function_word
                or analyzer.is_function_word_by_pos(spacy_token.pos)
                or is_inflected_pronominal_form(token.normalized)
                or is_inflected_pronominal_form(spacy_token.lemma)
            )
        enriched.append(token)

    # ── Context-sensitive post-pass ───────────────────────────────────────
    # Degree adverbs ("so", "sehr", …) immediately before an ADJ/ADV are
    # prosodically weak pre-adjectival particles and should be treated as
    # function words even when spaCy labels them ADV.
    for i, token in enumerate(enriched):
        if (
            token.normalized in _DEGREE_ADVERBS_BEFORE_ADJ
            and not token.is_function_word
            and i + 1 < len(enriched)
            and enriched[i + 1].pos in ("ADJ", "ADV")
        ):
            token.is_function_word = True

    return enriched
