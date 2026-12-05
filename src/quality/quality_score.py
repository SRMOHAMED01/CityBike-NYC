"""Compute quality scores with explicit measured denominators."""

from collections.abc import Mapping
from dataclasses import dataclass


WEIGHTS = {
    "completeness": 0.20,
    "validity": 0.20,
    "uniqueness": 0.15,
    "consistency": 0.15,
    "freshness": 0.15,
    "referential_integrity": 0.10,
    "plausibility": 0.05,
}


@dataclass(frozen=True)
class QualityResult:
    score: float | None
    measured_weight: float
    missing_dimensions: tuple[str, ...]
    critical_failure: bool


def score_quality(
    counts: Mapping[str, tuple[int, int]],
    *,
    critical_failure: bool = False,
) -> QualityResult:
    """Score measured success ratios and disclose omitted weight."""
    if unknown := counts.keys() - WEIGHTS.keys():
        raise ValueError(f"Unknown quality dimensions: {sorted(unknown)}")

    weighted_success = measured_weight = 0.0
    missing = []
    for name, weight in WEIGHTS.items():
        passed, total = counts.get(name, (0, 0))
        if not 0 <= passed <= total:
            raise ValueError(f"Invalid numerator or denominator for {name}")
        if total:
            weighted_success += weight * passed / total
            measured_weight += weight
        else:
            missing.append(name)

    score = 100 * weighted_success / measured_weight if measured_weight else None
    if critical_failure:
        score = 0.0
    return QualityResult(score, measured_weight, tuple(missing), critical_failure)
