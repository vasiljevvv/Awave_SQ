import numpy as np
import pytest

from awavesq.validation import (
    compare_post_eq_response,
    reoptimize_from_validation,
    smooth_fractional_octave,
)


def test_fractional_octave_smoothing_reduces_narrow_spike():
    f = np.geomspace(20, 20000, 3000)
    y = np.zeros_like(f)
    y[np.argmin(abs(f - 1000))] = 8.0
    smoothed = smooth_fractional_octave(f, y, 12)
    assert np.max(smoothed) < 8.0
    assert np.max(smoothed) > 0.0


def test_validation_passes_when_measurement_matches_target():
    f = np.geomspace(20, 20000, 1500)
    target = 3.0 * np.sin(np.log(f) * 1.7)
    report = compare_post_eq_response(f, target, f, target)
    assert report.passed
    assert max(abs(report.residual_db)) < 1e-8


def test_validation_detects_broadband_error():
    f = np.geomspace(20, 20000, 1500)
    target = np.zeros_like(f)
    measured = np.where(f < 5000, -2.5, 0.0)
    report = compare_post_eq_response(f, measured, f, target)
    assert not report.passed
    assert any(not band["passed"] for band in report.bands)


def test_validation_requires_full_active_band_coverage():
    f = np.geomspace(30, 18000, 800)
    with pytest.raises(ValueError, match="не покрывает"):
        compare_post_eq_response(f, np.zeros_like(f), f, np.zeros_like(f),
                                 active_band_hz=(20, 20000))


def test_reoptimization_uses_validation_measurement_and_returns_full_solution():
    f = np.geomspace(20, 20000, 1000)
    crossover = -12.0 * np.log10(1.0 + (400.0 / f) ** 4)
    target = crossover.copy()
    current_peq = 2.0 * np.exp(-0.5 * (np.log(f / 1200.0) / 0.25) ** 2)
    current = crossover + current_peq
    validated_raw = crossover + current_peq + 1.0 * np.exp(
        -0.5 * (np.log(f / 2500.0) / 0.35) ** 2
    )
    ref = (f >= 500) & (f <= 1000)
    validated = validated_raw - np.median(validated_raw[ref])
    solution = reoptimize_from_validation(
        f, validated, target, current, crossover, 48000,
        max_filters=8, min_frequency_hz=30, max_frequency_hz=18000,
        reference_band_hz=(500, 1000),
    )
    assert solution.success
    assert len(solution.filters) <= 8
    assert np.all(np.isfinite(solution.predicted_db))


def test_validation_ignores_constant_offset_removed_by_mmm_reference_normalization():
    f = np.geomspace(20, 20000, 1500)
    target = 2.0 + 2.0 * np.sin(np.log(f) * 1.3)
    measured = target + 7.5
    report = compare_post_eq_response(f, measured, f, target, reference_band_hz=(500, 1000))
    assert report.passed
