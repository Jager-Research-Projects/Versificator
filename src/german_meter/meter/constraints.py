"""Constraint-based penalties for meter scoring."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class ConstraintWeights:
    primary_on_weak: float = 3.0
    unstressed_on_strong: float = 1.5
    secondary_flexible: float = 0.3
    function_word_on_strong: float = 0.65
    inflection_on_strong: float = 0.6


def detect_cadence(pattern: list[int]) -> str:
    """Classify cadence from final stress profile."""

    if not pattern:
        return "unknown"
    return "masculine" if pattern[-1] > 0 else "feminine"


def alignment_penalty(stress_pattern: list[int], schema_pattern: list[int], weights: ConstraintWeights) -> float:
    """Penalty for stress-to-schema mismatch.

    Schema positions with value -1 (FLEX / anceps) are unconstrained and
    contribute no penalty regardless of the observed stress value.
    """

    total = 0.0
    for stress, position in zip(stress_pattern, schema_pattern):
        if position == -1:
            continue  # FLEX / anceps: any stress value is acceptable
        if stress == 2 and position == 0:
            total += weights.primary_on_weak
        elif stress == 0 and position == 1:
            total += weights.unstressed_on_strong
        elif stress == 1:
            total += weights.secondary_flexible
    return total
