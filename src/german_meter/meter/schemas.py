"""Schema definitions and expansion helpers."""

from __future__ import annotations

from dataclasses import dataclass

# FLEX (-1): anceps position — any stress value is acceptable.
FLEX: int = -1

SCHEMAS: dict[str, list[int]] = {
    "iamb": [0, 1],
    "trochee": [1, 0],
    "dactyl": [1, 0, 0],
    "anapest": [0, 0, 1],
    "amphibrach": [0, 1, 0],
}

# Accentual (Hebungsvers) schema: stress on every even position (1-based),
# Senkungen are FLEX.  Used for Nibelungen-Langzeile and similar forms.
# Repeating unit: (FLEX, 1) = one anceps Senkung + one Hebung.
_HEBUNGSVERS_UNIT: list[int] = [FLEX, 1]

# Pre-built FLEX schemas for 3, 4, 5, and 6 stresses (Dreiheber … Sechsheber)
_FLEX_SCHEMAS: dict[str, list[int]] = {
    name: _HEBUNGSVERS_UNIT * n
    for n, name in [
        (3, "dreiheber_flex"),
        (4, "vierheber_flex"),
        (5, "fuenfheber_flex"),
        (6, "sechsheber_flex"),
    ]
}


@dataclass(slots=True)
class SchemaPattern:
    schema: str
    pattern: list[int]
    anacrusis: bool = False


def generate_schema_patterns(length: int, allow_anacrusis: bool = True) -> list[SchemaPattern]:
    """Generate repeated schema candidates up to a target syllable length."""

    variants: list[SchemaPattern] = []

    # ── Regular alternating schemas ───────────────────────────────────────
    for name, base in SCHEMAS.items():
        repeated = _repeat_to_length(base, length)
        variants.append(SchemaPattern(schema=name, pattern=repeated, anacrusis=False))
        if allow_anacrusis and length > 1:
            shifted = [0] + _repeat_to_length(base, length - 1)
            variants.append(SchemaPattern(schema=name, pattern=shifted[:length], anacrusis=True))

    # ── Accentual / Hebungsvers schemas (FLEX Senkungen) ─────────────────
    # Only include a FLEX schema when its stress count is plausible for the
    # given line length (at least one Senkung per Fuß on average).
    for name, base in _FLEX_SCHEMAS.items():
        n_stresses = base.count(1)
        min_len = n_stresses + 1       # at minimum one Senkung total
        max_len = n_stresses * 3 + 2   # at most three Senkungen per Fuß + small buffer
        if not (min_len <= length <= max_len):
            continue
        # Exact-match: truncate or pad with FLEX on the left (Auftakt)
        if length <= len(base):
            pattern = base[:length]
        else:
            # More syllables than template: extend by prepending FLEX (Auftakt)
            extra = length - len(base)
            pattern = [FLEX] * extra + list(base)
        variants.append(SchemaPattern(schema=name, pattern=pattern, anacrusis=False))
        # Auftakt variant: prepend one extra FLEX
        if allow_anacrusis and length > 1:
            auftakt = [FLEX] + list(base)[:length - 1]
            variants.append(SchemaPattern(schema=name, pattern=auftakt, anacrusis=True))

    return variants


def _repeat_to_length(base: list[int], length: int) -> list[int]:
    if length <= 0:
        return []
    result: list[int] = []
    while len(result) < length:
        result.extend(base)
    return result[:length]
