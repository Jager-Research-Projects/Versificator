"""Named verse form definitions and matching for German meter.

Encoding:
  FLEX = -1  ... anceps / free position (x): accepts any stress value
  0          ... unstressed (Senkung, ∪)
  1          ... stressed (Hebung, /)

Caesura positions are given as 0-based syllable indices after which the
caesura (‖) must fall.  A caesura is considered valid if that syllable
index is the last syllable of some word (i.e. the break does not fall
*inside* a word).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from german_meter.models import TokenAnalysis, VerseFormMatch

FLEX: int = -1

# ------------------------------------------------------------------
# Penalty constants for positional mismatch
# ------------------------------------------------------------------
_STRONG_ON_WEAK: float = 3.0   # stressed observed on unstressed template slot
_WEAK_ON_STRONG: float = 1.5   # unstressed observed on stressed template slot
_UNMATCHED_POS: float = 1.0    # syllable with no corresponding template position
_CAESURA_PENALTY: float = 0.25  # added to score when required caesura falls inside a word
_AUFTAKT_PENALTY: float = 0.5   # reduced cost for an unstressed anacrusis (Auftakt)
_CADENCE_WEIGHT: float = 0.5    # linear end-weighting factor; last position gets (1+_CADENCE_WEIGHT)× weight


# ------------------------------------------------------------------
# Data model
# ------------------------------------------------------------------

@dataclass(slots=True, frozen=True)
class VerseFormDefinition:
    """Template for a named verse form."""

    name: str
    pattern: tuple[int, ...]        # -1 = free, 0 = unstressed, 1 = stressed
    caesurae: tuple[int, ...] = ()  # syllable indices after which caesura is required
    notes: str = ""
    accentual: bool = False         # True → only stress *count* matters (Knittelvers)
    foot_size: int = 0              # foot length in syllables; 0 = no foot bars


# ------------------------------------------------------------------
# Verse form catalogue
# ------------------------------------------------------------------

def _build_forms() -> list[VerseFormDefinition]:
    F = FLEX
    iamb = (0, 1)
    troch = (1, 0)
    dact  = (1, 0, 0)
    ana   = (0, 0, 1)
    amphi = (0, 1, 0)

    forms: list[VerseFormDefinition] = []

    # ── regular iambic ────────────────────────────────────────────
    for n in range(1, 7):
        forms.append(VerseFormDefinition(f"Jambus, {n}-hebig", iamb * n))

    # ── regular trochaic ──────────────────────────────────────────
    for n in range(1, 7):
        forms.append(VerseFormDefinition(f"Trochäus, {n}-hebig", troch * n))

    # ── regular dactylic ──────────────────────────────────────────
    for n in range(1, 7):
        forms.append(VerseFormDefinition(f"Daktylus, {n}-hebig", dact * n))

    # ── regular anapestic ─────────────────────────────────────────
    for n in range(1, 5):
        forms.append(VerseFormDefinition(f"Anapäst, {n}-hebig", ana * n))

    # ── amphibrachic ──────────────────────────────────────────────
    forms.append(VerseFormDefinition("Amphibrachischer Trimeter",  amphi * 3))
    forms.append(VerseFormDefinition("Amphibrachischer Tetrameter", amphi * 4))
    forms.append(VerseFormDefinition(
        "Amphibrachischer Tetrameter (katalektisch)",
        amphi * 3 + (0, 1),
    ))

    # ── cretic ────────────────────────────────────────────────────
    cretic = (1, 0, 1)
    forms.append(VerseFormDefinition("Kretischer Dimeter",  cretic * 2))
    forms.append(VerseFormDefinition("Kretischer Trimeter", cretic * 3))

    # ── choriambic ────────────────────────────────────────────────
    chori = (1, 0, 0, 1)
    forms.append(VerseFormDefinition("Choriambischer Dimeter",  chori * 2))
    forms.append(VerseFormDefinition("Choriambischer Trimeter", chori * 3))
    forms.append(VerseFormDefinition(
        "Choriambischer Trimeter mit Auftakt",
        (F, F) + chori * 2,
        notes="Zwei Auftaktsilben (anceps), dann zwei Choriamben",
    ))

    # ── molossus ──────────────────────────────────────────────────
    forms.append(VerseFormDefinition("Molossischer Vers", (1, 1, 1) * 2))

    # ── named classical-German forms ──────────────────────────────
    forms.append(VerseFormDefinition(
        "Blankvers",
        iamb * 5,
        notes="Ungereimter fünfhebiger Jambus",
    ))
    # Alexandriner: 6-hebiger Jambus, Zäsur nach Silbe 5 (nach der 3. Hebung)
    forms.append(VerseFormDefinition(
        "Alexandriner",
        iamb * 6,
        caesurae=(5,),
        notes="Sechshebiger Jambus mit Mittelzäsur nach der 3. Hebung",
    ))
    forms.append(VerseFormDefinition(
        "Heroischer Vers",
        iamb * 6,
        notes="Sechshebiger Jambus, keine zwingend gesetzte Zäsur",
    ))

    # Knittelvers – streng
    forms.append(VerseFormDefinition(
        "Knittelvers (streng, jambisch)",
        iamb * 4,
        notes="Vierhebiger Jambus; regelmäßige Füllung",
    ))
    forms.append(VerseFormDefinition(
        "Knittelvers (streng, trochäisch)",
        troch * 4,
        notes="Vierhebiger Trochäus; regelmäßige Füllung",
    ))
    # Knittelvers – frei: vier Hebungen, Senkungszahl variabel
    forms.append(VerseFormDefinition(
        "Freier Knittelvers",
        (F, 1, F, 1, F, 1, F, 1),
        accentual=True,
        notes="Vier Hebungen, Senkungszahl variabel",
    ))

    # Volkslied / Ballade
    forms.append(VerseFormDefinition(
        "Volksliedvers, 4-hebig jambisch",
        iamb * 4,
        notes="Entspricht dem strengen vierhebigen Jambus",
    ))
    forms.append(VerseFormDefinition(
        "Volksliedvers, 3-hebig jambisch",
        iamb * 3,
        notes="Entspricht dem dreihebigen Jambus",
    ))
    forms.append(VerseFormDefinition(
        "Balladenvers (4-hebige Zeile)",
        iamb * 4,
        notes="1./3. Zeile der Balladenstrophe: vierhebiger Jambus",
    ))
    forms.append(VerseFormDefinition(
        "Balladenvers (3-hebige Zeile)",
        iamb * 3,
        notes="2./4. Zeile der Balladenstrophe: dreihebiger Jambus",
    ))

    # Romanzenvers = katalektischer vierhebiger Trochäus: / ∪ | / ∪ | / ∪ | /
    forms.append(VerseFormDefinition(
        "Romanzenvers",
        troch * 3 + (1,),
        notes="Katalektischer vierhebiger Trochäus",
    ))

    # Trochaic tetrameter
    forms.append(VerseFormDefinition("Trochäischer Tetrameter",                troch * 4))
    forms.append(VerseFormDefinition(
        "Trochäischer Tetrameter (katalektisch)",
        troch * 3 + (1,),
        notes="Letzte Senkung fehlt",
    ))

    # Anapestic tetrameter
    forms.append(VerseFormDefinition("Anapästischer Tetrameter", ana * 4))

    # Dactylic hexameter (simplified): / ∪ ∪ × 5 + / x  = 17 syllables
    forms.append(VerseFormDefinition(
        "Daktylischer Hexameter (vereinfacht)",
        dact * 5 + (1, F),
        notes="Akzentmetrisch vereinfacht; fünf Daktylen + Schlussfuß",
    ))
    # Dactylic hexameter (classical): / x x × 4 + / ∪ ∪ + / x  = 17 syllables
    forms.append(VerseFormDefinition(
        "Daktylischer Hexameter (klassisch)",
        (1, F, F) * 4 + dact + (1, F),
        notes="Mit freien Positionen für akzentmetrische Spondeen",
    ))

    # Pentameter: / ∪ ∪ | / ∪ ∪ | / ‖ / ∪ ∪ | / ∪ ∪ | /  = 14 syllables
    # caesura after position 6
    forms.append(VerseFormDefinition(
        "Pentameter",
        (1, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 0, 1),
        caesurae=(6,),
        notes="Zweiteiliger Vers mit fester Mittelzäsur; im elegischen Distichon",
    ))

    # Sapphic hendecasyllable: / ∪ | / x | / ∪ ∪ | / ∪ | / x  = 11 syllables
    forms.append(VerseFormDefinition(
        "Sapphischer Elfsilbler",
        (1, 0, 1, F, 1, 0, 0, 1, 0, 1, F),
        notes="11 Silben; klassische Hauptzeile der Sapphischen Ode",
    ))

    # Adonic: / ∪ ∪ | / x  = 5 syllables
    forms.append(VerseFormDefinition(
        "Adoneus",
        (1, 0, 0, 1, F),
        notes="Abschlusszeile der Sapphischen Strophe",
    ))

    # Alcaic hendecasyllable: x / | ∪ / | x ‖ / ∪ ∪ | / ∪  = 10 syllables, caesura after 4
    forms.append(VerseFormDefinition(
        "Alkäischer Elfsilbler",
        (F, 1, 0, 1, F, 1, 0, 0, 1, 0),
        caesurae=(4,),
        notes="10 Silben; Hauptstrophenzeile der Alkäischen Ode",
    ))

    # Glyconeus: x x | / ∪ ∪ | / ∪ | / x  = 9 syllables
    forms.append(VerseFormDefinition(
        "Glykoneus",
        (F, F, 1, 0, 0, 1, 0, 1, F),
        notes="9 Silben; akzentmetrische Annäherung",
    ))

    # Pherecratean: x x | / ∪ ∪ | / x  = 7 syllables
    forms.append(VerseFormDefinition(
        "Pherekrateus",
        (F, F, 1, 0, 0, 1, F),
        notes="7 Silben; akzentmetrische Annäherung",
    ))

    # Mixed forms
    # ∪ / | ∪ / ∪ | ∪ /  = 7 syllables
    forms.append(VerseFormDefinition(
        "Jambus mit Amphibrachys-Ersatz",
        (0, 1, 0, 1, 0, 0, 1),
        notes="Mittlerer Fuß als Amphibrachys statt Jambus",
    ))
    # / ∪ | / ∪ ∪ | / ∪  = 7 syllables
    forms.append(VerseFormDefinition(
        "Trochäus mit Bacchius-Einschub",
        (1, 0, 1, 0, 0, 1, 0),
        notes="Mittlerer Fuß als Bacchius/Daktylus statt Trochäus",
    ))
    # / ∪ ∪ | / ∪ / | / ∪ ∪  = 9 syllables
    forms.append(VerseFormDefinition(
        "Daktylus mit Kretikus",
        (1, 0, 0, 1, 0, 1, 1, 0, 0),
        notes="Mittlerer Fuß als Kretikus statt Daktylus",
    ))

    # ── Nibelungen-Langzeilen ──────────────────────────────────────────────
    # Pattern without optional anacrusis: the matching engine detects anacrusis
    # via obs_off > 0.  Caesura after position 7 (end of 4th foot = Mittelzäsur).

    # x / x / x / x / ‖ x / x / x / ∪  (15 positions)
    forms.append(VerseFormDefinition(
        "Nibelungen-Langzeile, 4+3, weiblicher Schluss",
        (FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1, 0),
        caesurae=(7,),
        foot_size=2,
        notes="Nibelungenstrophe; 4+3 Hebungen; Senkung flexibel; weibliche Kadenz",
    ))
    # x / x / x / x / ‖ x / x / x /  (14 positions)
    forms.append(VerseFormDefinition(
        "Nibelungen-Langzeile, 4+3, männlicher Schluss",
        (FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1),
        caesurae=(7,),
        foot_size=2,
        notes="Nibelungenstrophe; 4+3 Hebungen; Senkung flexibel; männliche Kadenz",
    ))
    # x / x / x / x / ‖ x / x / x / x / ∪  (17 positions)
    forms.append(VerseFormDefinition(
        "Nibelungen-Langzeile, 4+4, weiblicher Schluss",
        (FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1, 0),
        caesurae=(7,),
        foot_size=2,
        notes="Nibelungenstrophe; 4+4 Hebungen; Senkung flexibel; weibliche Kadenz",
    ))
    # x / x / x / x / ‖ x / x / x / x /  (16 positions)
    forms.append(VerseFormDefinition(
        "Nibelungen-Langzeile, 4+4, männlicher Schluss",
        (FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1, FLEX, 1),
        caesurae=(7,),
        foot_size=2,
        notes="Nibelungenstrophe; 4+4 Hebungen; Senkung flexibel; männliche Kadenz",
    ))

    # ── Uhland-Langzeilen ──────────────────────────────────────────────────
    # Stricter than Nibelungen: purely iambic (∪ /), no FLEX in Senkung.
    # Still allows optional anacrusis at the start (handled by alignment).

    # ∪ / ∪ / ∪ / ∪ / ‖ ∪ / ∪ / ∪ / ∪  (15 positions)
    forms.append(VerseFormDefinition(
        "Uhland-Langzeile, 4+3, weiblicher Schluss",
        (0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0),
        caesurae=(7,),
        foot_size=2,
        notes="Uhland-Typ; strenge jambische Alternation; 4+3 Hebungen; weibliche Kadenz",
    ))
    # ∪ / ∪ / ∪ / ∪ / ‖ ∪ / ∪ / ∪ /  (14 positions)
    forms.append(VerseFormDefinition(
        "Uhland-Langzeile, 4+3, männlicher Schluss",
        (0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1),
        caesurae=(7,),
        foot_size=2,
        notes="Uhland-Typ; strenge jambische Alternation; 4+3 Hebungen; männliche Kadenz",
    ))
    # ∪ / ∪ / ∪ / ∪ / ‖ ∪ / ∪ / ∪ / ∪ / ∪  (17 positions)
    forms.append(VerseFormDefinition(
        "Uhland-Langzeile, 4+4, weiblicher Schluss",
        (0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0),
        caesurae=(7,),
        foot_size=2,
        notes="Uhland-Typ; strenge jambische Alternation; 4+4 Hebungen; weibliche Kadenz",
    ))
    # ∪ / ∪ / ∪ / ∪ / ‖ ∪ / ∪ / ∪ / ∪ /  (16 positions)
    forms.append(VerseFormDefinition(
        "Uhland-Langzeile, 4+4, männlicher Schluss",
        (0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1),
        caesurae=(7,),
        foot_size=2,
        notes="Uhland-Typ; strenge jambische Alternation; 4+4 Hebungen; männliche Kadenz",
    ))

    return forms


VERSE_FORMS: list[VerseFormDefinition] = _build_forms()


# ------------------------------------------------------------------
# Symbol mapping and pattern formatting
# ------------------------------------------------------------------

_SYM: dict[int, str] = {FLEX: "x", 0: "∪", 1: "/"}


def _format_foot_pattern(
    pattern: tuple[int, ...],
    foot_size: int,
    caesurae: tuple[int, ...] = (),
) -> str:
    """Format a pattern tuple into a human-readable string with foot bars.

    Uses ``|`` for foot boundaries, ``‖`` for required caesurae,
    ``/`` for stressed, ``∪`` for unstressed, ``x`` for free (FLEX) positions.
    When *foot_size* < 2 only caesura markers are inserted.
    """
    syms = [_SYM.get(p, "?") for p in pattern]
    parts: list[str] = []
    for i, s in enumerate(syms):
        if i > 0:
            is_caesura = (i - 1) in caesurae
            is_foot_bar = foot_size >= 2 and i % foot_size == 0
            if is_caesura:
                parts.append("‖")
            elif is_foot_bar:
                parts.append("|")
        parts.append(s)
    return " ".join(parts)


def detect_alternation_type(pattern: list[int]) -> str | None:
    """Return a description string if *pattern* is strictly alternating.

    Strict alternation means every stressed syllable is surrounded by
    unstressed ones (or vice versa) with no exceptions.

    Returns:
        ``'Strenge Alternation (jambisch: ∪ / ∪ / …)'`` if the pattern starts
        with an unstressed syllable and strictly alternates;
        ``'Strenge Alternation (trochäisch: / ∪ / ∪ …)'`` if it starts stressed;
        ``None`` otherwise.
    """
    if len(pattern) < 2:
        return None
    norm = [min(v, 1) for v in pattern]
    # Jambisch: even positions unstressed (0), odd positions stressed (1)
    if all(norm[i] == i % 2 for i in range(len(norm))):
        return "Strenge Alternation (jambisch: ∪ / ∪ / …)"
    # Trochäisch: even positions stressed (1), odd positions unstressed (0)
    if all(norm[i] == (i + 1) % 2 for i in range(len(norm))):
        return "Strenge Alternation (trochäisch: / ∪ / ∪ …)"
    return None

def _word_boundary_positions(token_analyses: list[TokenAnalysis]) -> set[int]:
    """Return the 0-based syllable indices that are the *last* syllable of a word.

    A caesura at position ``i`` is word-boundary-valid iff ``i`` is in this set,
    meaning the break does not fall inside a word.
    """
    positions: set[int] = set()
    pos = 0
    for analysis in token_analyses:
        n = len(analysis.syllables)
        if n > 0:
            pos += n
            positions.add(pos - 1)
    return positions


# ------------------------------------------------------------------
# Matching core
# ------------------------------------------------------------------

def _generate_alignments(obs_len: int, tmpl_len: int) -> list[tuple[int, int]]:
    """Return (obs_offset, tmpl_offset) pairs to try.

    Each pair means: compare ``observed[obs_offset:]`` against
    ``template[tmpl_offset:]`` up to the shorter remaining length.
    Positions beyond the shorter sequence are penalised as unmatched.
    """
    diff = obs_len - tmpl_len
    if abs(diff) > 2:
        return []

    alignments = [(0, 0)]
    if diff > 0:
        # observed longer: extra syllables could be anacrusis (at start) or
        # feminine ending (at end) – model by skipping from obs start
        for k in range(1, diff + 1):
            alignments.append((k, 0))
    elif diff < 0:
        # template longer: extra template positions at start or end
        for k in range(1, -diff + 1):
            alignments.append((0, k))
    return alignments


def _positional_penalty(observed: list[int], template: list[int],
                        obs_off: int, tmpl_off: int) -> float:
    """Compute the raw (un-normalised) penalty for one alignment.

    Head penalties:
    - Skipped initial template positions (tmpl_off > 0): a dropped *stressed*
      template slot costs _WEAK_ON_STRONG; an unstressed slot costs _UNMATCHED_POS.
      This prevents a shorter observed sequence from silently absorbing an entire
      stressed template position at no cost (e.g. matching a 9-syllable verse
      against a 10-syllable form by dropping the first / position).
    - Skipped initial observed syllables (obs_off > 0): an unstressed initial
      syllable is a legitimate Auftakt (anacrusis) and costs only _AUFTAKT_PENALTY;
      a stressed initial syllable costs the full _UNMATCHED_POS.

    Cadence weighting: overlap positions are weighted linearly, so the final
    position has weight (1 + _CADENCE_WEIGHT) and the first position weight 1.
    This reflects the metrical principle that the verse ending (Kadenz) is more
    diagnostic than the beginning.
    """
    penalty = 0.0

    # ── Head penalty: skipped initial template positions ──────────
    for i in range(tmpl_off):
        t = template[i]
        if t == FLEX:
            pass
        elif t == 1:
            penalty += _WEAK_ON_STRONG   # missing stressed position from template head
        else:
            penalty += _UNMATCHED_POS

    # ── Head penalty: skipped initial observed syllables (Auftakt) ─
    for i in range(obs_off):
        o = observed[i]
        if o == 0:
            penalty += _AUFTAKT_PENALTY  # clean unstressed anacrusis → low cost
        else:
            penalty += _UNMATCHED_POS    # stressed anacrusis → full cost

    # ── Overlap scoring with cadence weighting ────────────────────
    obs_rem = observed[obs_off:]
    tmpl_rem = template[tmpl_off:]
    n = min(len(obs_rem), len(tmpl_rem))
    for i in range(n):
        o = obs_rem[i]
        t = tmpl_rem[i]
        if t == FLEX:
            continue
        # Linear weight: first position = 1.0, last position = 1 + _CADENCE_WEIGHT
        w = 1.0 + _CADENCE_WEIGHT * i / max(n - 1, 1)
        if t == 1 and o == 0:
            penalty += _WEAK_ON_STRONG * w
        elif t == 0 and o >= 1:
            penalty += _STRONG_ON_WEAK * w

    # ── Unmatched tail positions ──────────────────────────────────
    unmatched = abs(len(obs_rem) - len(tmpl_rem))
    penalty += unmatched * _UNMATCHED_POS

    return penalty


def _caesura_ok(caesurae: tuple[int, ...], obs_len: int,
                obs_off: int, tmpl_off: int,
                word_boundaries: set[int]) -> bool:
    """Check whether all required caesurae fall at word boundaries."""
    for c in caesurae:
        # template position c → observed position = c - tmpl_off + obs_off
        obs_c = c - tmpl_off + obs_off
        if obs_c < 0 or obs_c >= obs_len:
            return False
        if obs_c not in word_boundaries:
            return False
    return True


def _accentual_score(observed: list[int], form: VerseFormDefinition) -> float:
    """Score for accentual-only forms (Knittelvers): compare stress count."""
    expected = sum(1 for p in form.pattern if p == 1)
    observed_stresses = sum(1 for p in observed if p >= 1)
    diff = abs(observed_stresses - expected)
    return diff / max(expected, 1)


def _cadence_ok_for_form(observed: list[int], form: VerseFormDefinition) -> bool | None:
    """Check whether the last syllable of *observed* matches the form's expected cadence.

    Returns ``True`` if the verse's final syllable stress matches the template's
    last non-FLEX position, ``False`` for a Kadenzverletzung, and ``None`` for
    accentual forms or fully-free endings.
    """
    if form.accentual or not observed:
        return None
    # Find the last non-FLEX template position (= expected cadence type)
    last_tmpl: int | None = None
    for p in reversed(form.pattern):
        if p != FLEX:
            last_tmpl = p
            break
    if last_tmpl is None:
        return None
    last_obs = 1 if observed[-1] > 0 else 0
    return last_obs == last_tmpl


def _score_against_form(
    observed: list[int],
    form: VerseFormDefinition,
    word_boundaries: set[int],
) -> tuple[float, bool | None, bool, int | None]:
    """Return (score, caesura_valid, anacrusis, caesura_position) for matching *observed* against *form*.

    Lower score = better match.  Returns (inf, None, False, None) if the match is
    hopeless (e.g. length difference too large).
    *anacrusis* is True when the best alignment required obs_off > 0 for the first
    (or only) half, meaning the verse has an initial unstressed syllable (Auftakt).
    *caesura_position* is the 0-based syllable index of the last syllable of the
    first half (i.e. the caesura falls between positions caesura_position and
    caesura_position+1).  None for forms without a defined caesura.
    """
    if form.accentual:
        return _accentual_score(observed, form), None, False, None

    template = list(form.pattern)
    obs_len = len(observed)
    tmpl_len = len(template)

    # ── Forms without caesurae: linear alignment (original behaviour) ─────
    if not form.caesurae:
        alignments = _generate_alignments(obs_len, tmpl_len)
        if not alignments:
            return float("inf"), None, False, None

        effective_len = max(obs_len, tmpl_len)
        best_score = float("inf")
        best_anacrusis = False

        for obs_off, tmpl_off in alignments:
            penalty = _positional_penalty(observed, template, obs_off, tmpl_off)
            score = penalty / effective_len
            if score < best_score:
                best_score = score
                best_anacrusis = obs_off > 0

        return best_score, None, best_anacrusis, None

    # ── Forms with caesurae: independent split alignment ──────────────────
    # Each half (before/after caesura) is aligned independently against its
    # template sub-sequence.  This means the second half may have its own
    # Auftakt, correctly modelling forms like Nibelungen/Uhland.
    # Only the first caesura is used; forms with multiple caesurae are rare
    # and not yet split recursively.
    caesura_c = form.caesurae[0]  # template index after which caesura falls
    left_tmpl = template[: caesura_c + 1]
    right_tmpl = template[caesura_c + 1 :]
    effective_len = max(obs_len, tmpl_len)

    best_score = float("inf")
    best_cval: bool | None = None
    best_anacrusis = False
    best_caes_pos: int | None = None

    # Candidate split positions: all word boundaries + a window around the
    # expected caesura index (for cases where no exact word boundary lands there).
    candidates: set[int] = set(word_boundaries)
    for delta in range(-2, 3):
        p = caesura_c + delta
        if 0 <= p < obs_len - 1:
            candidates.add(p)

    for split_pos in sorted(candidates):
        if split_pos < 0 or split_pos >= obs_len - 1:
            continue  # need at least one syllable on each side

        left_obs = observed[: split_pos + 1]
        right_obs = observed[split_pos + 1 :]

        left_aligns = _generate_alignments(len(left_obs), len(left_tmpl))
        right_aligns = _generate_alignments(len(right_obs), len(right_tmpl))
        if not left_aligns or not right_aligns:
            continue

        # Score left half (also captures global Auftakt)
        best_left = float("inf")
        left_anacrusis = False
        for oo, to in left_aligns:
            p1 = _positional_penalty(left_obs, left_tmpl, oo, to)
            if p1 < best_left:
                best_left = p1
                left_anacrusis = oo > 0

        # Score right half (may independently have Auftakt — not surfaced in output)
        best_right = min(
            _positional_penalty(right_obs, right_tmpl, oo, to)
            for oo, to in right_aligns
        )

        cval = split_pos in word_boundaries
        penalty = (best_left + best_right) / effective_len
        if not cval:
            penalty += _CAESURA_PENALTY

        if penalty < best_score:
            best_score = penalty
            best_cval = cval
            best_anacrusis = left_anacrusis
            best_caes_pos = split_pos

    return best_score, best_cval, best_anacrusis, best_caes_pos


# ------------------------------------------------------------------
# Public API
# ------------------------------------------------------------------

def match_verse_forms(
    pattern: list[int],
    token_analyses: list[TokenAnalysis],
    top_k: int = 8,
    max_score: float = 0.7,
) -> list[VerseFormMatch]:
    """Match a syllable stress pattern against all known verse form templates.

    Args:
        pattern: Syllable-level stress pattern (0 = unstressed, 1 = secondary,
                 2 = primary) as produced by the scorer.
        token_analyses: Token analyses used to determine word boundaries for
                        caesura validation.
        top_k: Maximum number of results to return.
        max_score: Upper bound for inclusion (0 = perfect, higher = worse).

    Returns:
        Ranked list of :class:`VerseFormMatch` objects (best first).
    """
    if not pattern:
        return []

    word_boundaries = _word_boundary_positions(token_analyses)
    # Normalise pattern: treat secondary stress (1) and primary (2) uniformly as 1
    # for template comparison – the template uses only 0 and 1.
    normalised = [min(v, 1) for v in pattern]

    results: list[VerseFormMatch] = []
    for form in VERSE_FORMS:
        score, caesura_valid, anacrusis, caes_pos = _score_against_form(normalised, form, word_boundaries)
        if score <= max_score:
            cadence_ok = _cadence_ok_for_form(normalised, form)
            results.append(VerseFormMatch(
                form_name=form.name,
                score=round(score, 4),
                caesura_valid=caesura_valid,
                notes=form.notes,
                foot_pattern_str=_format_foot_pattern(form.pattern, form.foot_size, form.caesurae),
                anacrusis=anacrusis,
                cadence_ok=cadence_ok,
                caesura_position=caes_pos,
            ))

    results.sort(key=lambda m: m.score)
    return results[:top_k]
