"""Regression tests for independent MMM repeatability analysis."""
import numpy as np
import pytest

from awavesq.core.validation import compare_repeatability


def test_identical_repeatability_is_stable_and_averages_raw_curves():
    frequencies = np.geomspace(20.0, 20000.0, 512)
    current_raw = np.linspace(-2.0, 3.0, frequencies.size)
    previous_raw = current_raw + 0.2
    smooth = np.sin(np.log(frequencies))
    result = compare_repeatability(
        frequencies, smooth, current_raw,
        frequencies, smooth, previous_raw,
        (100.0, 10000.0),
    )
    assert result.stable
    assert result.p95_difference_db == pytest.approx(0.0)
    np.testing.assert_allclose(result.averaged_raw_response_db, current_raw + 0.1)


def test_repeatability_outside_tolerance_does_not_average():
    frequencies = np.geomspace(20.0, 20000.0, 512)
    raw = np.zeros_like(frequencies)
    result = compare_repeatability(
        frequencies, raw, raw,
        frequencies, raw + 1.5, raw,
        (100.0, 10000.0),
    )
    assert not result.stable
    assert result.p95_difference_db == pytest.approx(1.5)
    assert result.averaged_raw_response_db is None


def test_repeatability_rejects_missing_active_band_coverage():
    current_f = np.geomspace(100.0, 10000.0, 256)
    previous_f = np.geomspace(200.0, 10000.0, 256)
    zeros_current = np.zeros_like(current_f)
    zeros_previous = np.zeros_like(previous_f)
    with pytest.raises(ValueError, match="покрывать"):
        compare_repeatability(
            current_f, zeros_current, zeros_current,
            previous_f, zeros_previous, zeros_previous,
            (100.0, 10000.0),
        )



def test_repeatability_requires_full_previous_grid_for_safe_averaging():
    current_f = np.geomspace(20.0, 20000.0, 512)
    previous_f = np.geomspace(100.0, 20000.0, 256)
    current = np.zeros_like(current_f)
    previous = np.zeros_like(previous_f)
    with pytest.raises(ValueError, match="всю частотную сетку"):
        compare_repeatability(
            current_f, current, current,
            previous_f, previous, previous,
            (100.0, 10000.0),
        )
