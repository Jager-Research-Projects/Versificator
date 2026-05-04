"""Utilities for deriving syllable stress from IPA strings."""

from __future__ import annotations

from dataclasses import dataclass

_IPA_STRESS_PRIMARY = "ˈ"
_IPA_STRESS_SECONDARY = "ˌ"
_IPA_VOWELS = set("aeiouyAEIOUYɐɑɒæɔəɛɜɞɪʊøœʏɯɨʉɶɒɤʌoäöü")
_IPA_SYLLABIC_MARKS = {"̩", "̍"}
_IPA_SYLLABIC_CONSONANTS = set("mnlrɹʁŋ")
# U+032F COMBINING INVERTED BREVE BELOW: marks a sound as non-syllabic (e.g. ɐ̯ = vocalized R glide)
_IPA_NON_SYLLABIC = "\u032f"


@dataclass(frozen=True, slots=True)
class IpaAnalysis:
    """Prosodic structure recovered from one IPA string."""

    syllables: list[str]
    pattern: list[int]


def analyze_ipa(ipa: str) -> IpaAnalysis:
    """Return rough syllabic units and stress labels recovered from an IPA token."""

    chars = list(ipa)
    syllables: list[str] = []
    pattern: list[int] = []
    current: list[str] = []
    pending_marks = ""
    pending_stress = 0
    saw_explicit_stress = False
    previous_is_nucleus = False
    current_has_nucleus = False

    for index, char in enumerate(chars):
        if char == _IPA_STRESS_PRIMARY:
            pending_stress = 2
            saw_explicit_stress = True
            pending_marks += char
            previous_is_nucleus = False
            continue
        if char == _IPA_STRESS_SECONDARY:
            pending_stress = 1
            saw_explicit_stress = True
            pending_marks += char
            previous_is_nucleus = False
            continue

        starts_new_nucleus = _is_nucleus_start(chars, index, previous_is_nucleus)
        if starts_new_nucleus and current_has_nucleus:
            syllables.append("".join(current))
            current = []
            current_has_nucleus = False

        if not current and pending_marks:
            current.append(pending_marks)
            pending_marks = ""

        current.append(char)

        if starts_new_nucleus:
            pattern.append(pending_stress)
            pending_stress = 0
            current_has_nucleus = True

        previous_is_nucleus = _is_nucleus_char(chars, index)

    if current and _contains_nucleus("".join(current)):
        syllables.append("".join(current))

    if len(pattern) == 1 and pattern[0] == 0 and not saw_explicit_stress:
        pattern[0] = 2

    return IpaAnalysis(syllables=syllables, pattern=pattern)


def ipa_to_stress(ipa: str) -> list[int]:
    """Convert an IPA token into stress labels: 0, 1, 2."""

    return analyze_ipa(ipa).pattern


def _is_nucleus_start(chars: list[str], index: int, previous_is_nucleus: bool) -> bool:
    char = chars[index]
    # A vowel followed immediately by the non-syllabic diacritic ̯ (U+032F) is
    # a glide / vocalized-R onset, not a syllable nucleus (e.g. ɐ̯ in "Meer").
    if _is_vowel(char) and index + 1 < len(chars) and chars[index + 1] == _IPA_NON_SYLLABIC:
        return False
    return (_is_vowel(char) or _is_syllabic_consonant_start(chars, index)) and not previous_is_nucleus


def _is_nucleus_char(chars: list[str], index: int) -> bool:
    char = chars[index]
    if _is_vowel(char) and index + 1 < len(chars) and chars[index + 1] == _IPA_NON_SYLLABIC:
        return False
    return _is_vowel(char) or _is_syllabic_consonant_start(chars, index) or char in _IPA_SYLLABIC_MARKS


def _is_vowel(char: str) -> bool:
    return char in _IPA_VOWELS


def _is_syllabic_consonant_start(chars: list[str], index: int) -> bool:
    char = chars[index].lower()
    if char not in _IPA_SYLLABIC_CONSONANTS or index + 1 >= len(chars):
        return False
    return chars[index + 1] in _IPA_SYLLABIC_MARKS


def _contains_nucleus(text: str) -> bool:
    chars = list(text)
    return any(_is_nucleus_char(chars, index) for index in range(len(chars)))
