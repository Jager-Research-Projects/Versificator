"""Schema definitions and expansion helpers."""

from __future__ import annotations

from dataclasses import dataclass

SCHEMAS: dict[str, list[int]] = {
    "iamb": [0, 1],
    "trochee": [1, 0],
    "dactyl": [1, 0, 0],
    "anapest": [0, 0, 1],
}


@dataclass(slots=True)
class SchemaPattern:
    schema: str
    pattern: list[int]
    anacrusis: bool = False


def generate_schema_patterns(length: int, allow_anacrusis: bool = True) -> list[SchemaPattern]:
    """Generate repeated schema candidates up to a target syllable length."""

    variants: list[SchemaPattern] = []
    for name, base in SCHEMAS.items():
        repeated = _repeat_to_length(base, length)
        variants.append(SchemaPattern(schema=name, pattern=repeated, anacrusis=False))
        if allow_anacrusis and length > 1:
            shifted = [0] + _repeat_to_length(base, length - 1)
            variants.append(SchemaPattern(schema=name, pattern=shifted[:length], anacrusis=True))
    return variants


def _repeat_to_length(base: list[int], length: int) -> list[int]:
    if length <= 0:
        return []
    result: list[int] = []
    while len(result) < length:
        result.extend(base)
    return result[:length]
