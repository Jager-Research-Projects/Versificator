"""Typed data models used across the meter analysis pipeline."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass(slots=True)
class Token:
    """Token representation with metadata needed for later scoring."""

    text: str
    normalized: str
    is_function_word: bool = False
    punctuation_before: list[str] = field(default_factory=list)
    punctuation_after: list[str] = field(default_factory=list)
    # Optional linguistic enrichment from spaCy or DEMorphy
    lemma: str | None = None
    pos: str | None = None
    morphological_components: list[str] | None = None


@dataclass(slots=True)
class LexiconEntry:
    """Pronunciation entry from a lexical source."""

    ipa: str
    source: str
    confidence: float = 1.0


@dataclass(slots=True)
class StressCandidate:
    """Stress pattern candidate for one token or a full line."""

    pattern: list[int]
    confidence: float
    source: str
    notes: list[str] = field(default_factory=list)


@dataclass(slots=True)
class TokenAnalysis:
    """Result of per-token linguistic analysis."""

    token: Token
    syllables: list[str]
    stress_candidates: list[StressCandidate]
    compound_splits: list[list[str]] = field(default_factory=list)
    inflectional_ending_syllables: list[int] = field(default_factory=list)


@dataclass(slots=True)
class VerseFormMatch:
    """Match of a verse line against a named verse form (Versmaß)."""

    form_name: str
    score: float
    caesura_valid: bool | None  # None if form has no required caesura
    notes: str = ""
    foot_pattern_str: str = ""   # formatted template, e.g. '∪ / | ∪ / | ∪ /'
    anacrusis: bool = False      # True if best alignment required an initial anacrusis
    cadence_ok: bool | None = None  # None = accentual/unconstrained; False = Kadenzverletzung
    caesura_position: int | None = None  # 0-based syllable index of last syllable before caesura


@dataclass(slots=True)
class RankedCandidate:
    """Ranked metrical interpretation for the complete line."""

    schema: str
    pattern: list[int]
    score: float
    cadence: str
    source_notes: list[str]
    verse_form_names: list[str] = field(default_factory=list)


@dataclass(slots=True)
class AnalysisResult:
    """Public output model returned by the analyzer."""

    line: str
    tokens: list[Token]
    candidates: list[RankedCandidate]
    verse_form_matches: list[VerseFormMatch] = field(default_factory=list)
    alternation_type: str | None = None  # e.g. 'Strenge Alternation (jambisch: ∪ / ∪ / …)'

    def to_dict(self) -> dict:
        return asdict(self)
