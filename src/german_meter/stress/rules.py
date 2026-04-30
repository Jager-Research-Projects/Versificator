"""Rule-based stress candidate generation for unknown words."""

from __future__ import annotations

import json
import re
from pathlib import Path

from german_meter.morphology.inflection import has_unstressed_inflectional_ending
from german_meter.morphology.prefixes import detect_prefix_type
from german_meter.morphology.suffixes import detect_suffix_type

_UEBER_ADVERB_PREFIXES = ("vor", "dar", "hin", "her")
_LEMMA_STRESS_PROFILE_PATH = Path(__file__).with_name("lemma_stress_profiles.json")
_VOLL_INFLECTION_SUFFIXES = ("en", "n", "te", "tet", "t", "st", "est", "et", "e")


def _load_lemma_stress_profiles() -> dict:
    try:
        with _LEMMA_STRESS_PROFILE_PATH.open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
    except OSError:
        return {}
    except json.JSONDecodeError:
        return {}

    if not isinstance(loaded, dict):
        return {}
    return loaded


def _load_voll_inseparable_stems() -> set[str]:
    profiles = _load_lemma_stress_profiles()
    stems = profiles.get("voll_inseparable_stems", [])
    if not isinstance(stems, list):
        return set()
    return {str(stem).strip().lower() for stem in stems if str(stem).strip()}


def _load_jahr_second_stress_stems() -> set[str]:
    profiles = _load_lemma_stress_profiles()
    stems = profiles.get("jahr_compound_second_stress_stems", [])
    if not isinstance(stems, list):
        return set()
    return {str(stem).strip().lower() for stem in stems if str(stem).strip()}


_VOLL_INSEPARABLE_STEMS = _load_voll_inseparable_stems()
_JAHR_SECOND_STRESS_STEMS = _load_jahr_second_stress_stems()


def generate_rule_based_candidates(word: str, syllable_count: int) -> list[tuple[list[int], float, list[str]]]:
    """Generate weighted stress candidates from German morphology rules."""

    if syllable_count <= 0:
        return []

    candidates: list[tuple[list[int], float, list[str]]] = []
    word_lower = word.lower()


    ueber = _generate_ueber_compound_candidates(word_lower, syllable_count)
    if ueber:
        candidates.extend(ueber)

    voll = _generate_voll_verb_candidates(word_lower, syllable_count)
    if voll:
        candidates.extend(voll)

    lang_derivation = _generate_lang_derivation_candidates(word_lower, syllable_count)
    if lang_derivation:
        candidates.extend(lang_derivation)

    jahr_compound = _generate_jahr_compound_candidates(word_lower, syllable_count)
    if jahr_compound:
        candidates.extend(jahr_compound)

    ge_final = _generate_ge_disyllabic_final_stress(word_lower, syllable_count)
    if ge_final:
        candidates.extend(ge_final)

    # Produktive Nebenakzent-Regel fuer Komposita (z.B. wundersame, Auferstehn)
    neben = _generate_nebenakzent_kompositum(word_lower, syllable_count)
    if neben:
        candidates.extend(neben)

    default = [0] * syllable_count
    default[0] = 2
    candidates.append((default, 0.45, ["default_initial_stress"]))

    # Special handling for infinitives ending in -gehn or -gehen (verb forms with final stress)
    if word_lower.endswith("gehn"):
        pattern = [0] * syllable_count
        pattern[-1] = 2
        candidates.append((pattern, 0.8, ["infinitive_final_stress_gehn"]))
    elif word_lower.endswith("gehen"):
        pattern = [0] * syllable_count
        pattern[-1] = 2
        candidates.append((pattern, 0.85, ["infinitive_final_stress_gehen"]))

    prefix_type = detect_prefix_type(word)
    if prefix_type == "unstressed" and syllable_count > 1:
        pattern = [0] * syllable_count
        pattern[1] = 2
        candidates.append((pattern, 0.75, ["unstressed_prefix"]))
    elif prefix_type == "separable" and syllable_count > 1:
        initial = [0] * syllable_count
        initial[0] = 2
        shifted = [0] * syllable_count
        shifted[1] = 2
        candidates.append((initial, 0.55, ["separable_prefix"]))
        candidates.append((shifted, 0.5, ["separable_prefix_alt"]))
    elif prefix_type == "stressed" and syllable_count > 1:
        pattern = [0] * syllable_count
        pattern[1] = 2
        candidates.append((pattern, 0.8, ["stressed_prefix"]))
        initial = [0] * syllable_count
        initial[0] = 2
        candidates.append((initial, 0.5, ["stressed_prefix_alt"]))

    suffix_type = detect_suffix_type(word)
    if suffix_type == "stress_attracting":
        pattern = [0] * syllable_count
        pattern[-1] = 2
        candidates.append((pattern, 0.8, ["stress_attracting_suffix"]))

    # Productive pattern for -heit/-keit abstracts: lexical stem stress plus stressed suffix.
    if syllable_count >= 2 and word_lower.endswith(("heit", "keit")):
        pattern = [0] * syllable_count
        pattern[0] = 2
        pattern[-1] = 2
        candidates.append((pattern, 0.9, ["heit_keit_suffix_stress"]))

    if suffix_type == "unstressed" or has_unstressed_inflectional_ending(word):
        weakened = [0] * syllable_count
        weakened[0] = 2
        candidates.append((weakened, 0.65, ["weak_final_suffix_or_inflection"]))

    return _deduplicate(candidates)


def _generate_nebenakzent_kompositum(word_lower: str, syllable_count: int) -> list[tuple[list[int], float, list[str]]]:
    """Erzeuge Nebenakzent-Kandidaten fuer typische Komposita."""

    kompositum_prefixes = (
        "wunder",
        "aufer",
        "auf",
        "ab",
        "aus",
        "ein",
        "ueber",
        "uber",
        "über",
        "unter",
        "vor",
        "nach",
        "mit",
        "zusammen",
        "wieder",
        "weiter",
        "fort",
        "zurueck",
        "zurück",
        "her",
        "hin",
        "dar",
        "da",
        "um",
        "durch",
        "zwischen",
        "gegen",
        "ent",
        "emp",
        "ver",
        "zer",
    )
    if syllable_count < 3:
        return []

    for prefix in kompositum_prefixes:
        if word_lower.startswith(prefix) and len(word_lower) > len(prefix) + 1:
            prefix_sylls = len(re.findall(r"[aeiouyäöü]", prefix))
            if prefix_sylls <= 0 or prefix_sylls >= syllable_count:
                continue
            pattern = [0] * syllable_count
            pattern[0] = 2
            pattern[prefix_sylls] = 2
            return [(pattern, 0.85, ["kompositum_nebenakzent", f"prefix_{prefix}"])]
    return []


def _generate_ueber_compound_candidates(
    word_lower: str,
    syllable_count: int,
) -> list[tuple[list[int], float, list[str]]]:
    """Handle productive compounds with adverbial components like vorüber, darüber, hinüber."""

    matched_prefix = next(
        (prefix for prefix in _UEBER_ADVERB_PREFIXES if word_lower.startswith(f"{prefix}über")),
        None,
    )
    if matched_prefix is None or syllable_count < 4:
        return []

    pattern = [0] * syllable_count
    pattern[1] = 2

    # Duden-like guidance for forms such as vo|rü|ber|ge|hen, da|rü|ber|ge|hen,
    # hin|ü|ber|flie|gen: stress on the over-component and on the following verb stem.
    if word_lower.endswith("gehen") and syllable_count >= 5:
        pattern[3] = 2
        return [(pattern, 0.98, ["ueber_component", f"{matched_prefix}_ueber", "verb_stem_stress"]) ]

    # Contracted infinitives like Vorübergehn collapse the final verb to one syllable.
    if word_lower.endswith("gehn"):
        pattern[-1] = 2
        return [(pattern, 0.98, ["ueber_component", f"{matched_prefix}_ueber", "verb_stem_stress"]) ]

    # Productive fallback for forms like vorüberbrausen, hinüberfliegen, herüberretten.
    pattern[3] = 2
    return [(pattern, 0.9, ["ueber_component", f"{matched_prefix}_ueber", "verb_stem_stress"]) ]


def _generate_ge_disyllabic_final_stress(
    word_lower: str,
    syllable_count: int,
) -> list[tuple[list[int], float, list[str]]]:
    """Handle frequent ge- prefixed disyllabic nouns with final stress."""

    if syllable_count != 2:
        return []
    if not word_lower.startswith("ge") or len(word_lower) <= 4:
        return []

    pattern = [0, 2]
    return [(pattern, 0.86, ["ge_prefix_disyllable_final_stress"]) ]


def _generate_voll_verb_candidates(
    word_lower: str,
    syllable_count: int,
) -> list[tuple[list[int], float, list[str]]]:
    """Handle voll- verbs: usually separable, with lexicalized inseparable exceptions."""

    if not word_lower.startswith("voll") or syllable_count < 2:
        return []

    is_verb_like_form = word_lower.endswith(("en", "n", "t", "te", "st", "et", "e"))
    if not is_verb_like_form:
        return []

    candidates: list[tuple[list[int], float, list[str]]] = []

    # Productive default for separable voll- (e.g., volldröhnen): stress on voll-.
    separable = [0] * syllable_count
    separable[0] = 2
    candidates.append((separable, 0.88, ["voll_prefix_separable_default"]))

    # Lexicalized inseparable verbs (e.g., vollbringen, vollenden): stem stress.
    stem_after_voll = _extract_voll_stem(word_lower)
    if stem_after_voll in _VOLL_INSEPARABLE_STEMS:
        inseparable = [0] * syllable_count
        inseparable[1] = 2
        candidates.append((inseparable, 0.96, ["voll_prefix_lexicalized_inseparable", f"voll_stem_{stem_after_voll}"]))
    else:
        # Keep a weak alternative for ambiguous poetic readings.
        alt = [0] * syllable_count
        alt[1] = 2
        candidates.append((alt, 0.45, ["voll_prefix_inseparable_alt_less_likely"]))

    return candidates


def _generate_lang_derivation_candidates(
    word_lower: str,
    syllable_count: int,
) -> list[tuple[list[int], float, list[str]]]:
    """Derive stress for ...lang forms from the base word and stress final lang."""

    if not word_lower.endswith("lang") or syllable_count < 3:
        return []

    base_word = word_lower[:-4]
    base_syllable_count = syllable_count - 1
    if not base_word or base_syllable_count <= 0:
        return []

    base_candidates = generate_rule_based_candidates(base_word, base_syllable_count)
    if not base_candidates:
        return []

    derived: list[tuple[list[int], float, list[str]]] = []
    for base_pattern, base_confidence, base_notes in base_candidates:
        pattern = list(base_pattern) + [2]
        notes = list(base_notes) + ["derivational_lang_final_stress"]
        derived.append((pattern, min(0.98, base_confidence * 0.97), notes))

    return _deduplicate(derived)


def _generate_jahr_compound_candidates(
    word_lower: str,
    syllable_count: int,
) -> list[tuple[list[int], float, list[str]]]:
    """Handle year+quantity compounds via profile stems (e.g., jahrtausende, jahrmillionen)."""

    if not word_lower.startswith("jahr") or syllable_count < 3:
        return []
    if not _JAHR_SECOND_STRESS_STEMS:
        return []
    if not any(stem in word_lower for stem in _JAHR_SECOND_STRESS_STEMS):
        return []

    pattern = [0] * syllable_count
    pattern[1] = 2
    return [(pattern, 0.87, ["jahr_compound_second_stress_profile"])]


def _extract_voll_stem(word_lower: str) -> str:
    base = word_lower[4:]
    if not base:
        return ""
    for suffix in _VOLL_INFLECTION_SUFFIXES:
        if base.endswith(suffix) and len(base) - len(suffix) >= 3:
            return base[: -len(suffix)]
    return base


def _deduplicate(candidates: list[tuple[list[int], float, list[str]]]) -> list[tuple[list[int], float, list[str]]]:
    if not candidates:
        return []
    seen: set[tuple[int, ...]] = set()
    unique: list[tuple[list[int], float, list[str]]] = []
    for pattern, confidence, notes in candidates:
        key = tuple(pattern)
        if key not in seen:
            seen.add(key)
            unique.append((pattern, confidence, notes))
    return unique
