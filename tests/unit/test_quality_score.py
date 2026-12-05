import pytest

from src.quality.quality_score import score_quality


def test_partial_quality_score_discloses_missing_weight():
    result = score_quality({"validity": (9, 10), "freshness": (1, 2)})
    assert result.score == pytest.approx(100 * (0.20 * 0.9 + 0.15 * 0.5) / 0.35)
    assert result.measured_weight == pytest.approx(0.35)
    assert len(result.missing_dimensions) == 5


def test_critical_violation_overrides_score():
    assert score_quality({"validity": (10, 10)}, critical_failure=True).score == 0
    assert score_quality({}).score is None
    with pytest.raises(ValueError):
        score_quality({"validity": (11, 10)})
