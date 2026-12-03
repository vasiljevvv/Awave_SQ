"""Numerical regression tests using the public AwaveSQ calculation API."""
import numpy as np
import pytest

from awavesq.filters import design_biquad, biquad_response, cascade_response
from awavesq.calibration import CalibrationCurve
from awavesq.curves import interpolate_response, normalize_response

MAG_TOL_DB = 0.01


@pytest.fixture
def freq_grid():
    return np.logspace(np.log10(20), np.log10(20000), 1000)


def test_biquad_peaking_gain(freq_grid):
    section = design_biquad("peaking", 48000, 1000, q=1.0, gain_db=6.0)
    response = biquad_response(section, freq_grid, 48000)
    idx = np.argmin(np.abs(freq_grid - 1000))
    assert np.isclose(20 * np.log10(abs(response[idx])), 6.0, atol=MAG_TOL_DB)


def test_biquad_invalid_input():
    with pytest.raises(ValueError):
        design_biquad("peaking", 48000, -100, q=1.0)
    with pytest.raises(ValueError):
        design_biquad("peaking", 48000, 1000, q=0.0)


def test_calibration_boundaries():
    freq = np.logspace(np.log10(20), np.log10(20000), 1000)
    correction = 2.0 * np.exp(-((np.log10(freq) - 3.0) ** 2) / 0.5)
    cal = CalibrationCurve(frequencies_hz=freq, correction_db=correction, source="synthetic")
    values = cal.correction_at(np.array([20.0, 1000.0, 20000.0, 24000.0, 0.0]))
    assert np.all(np.isfinite(values))
    assert values[0] == pytest.approx(correction[0])
    assert values[1] == pytest.approx(2.0, abs=1e-4)
    assert values[2] == pytest.approx(correction[-1])
    assert values[3] == 0.0
    assert values[4] == 0.0


def test_autoeq_cascade_response(freq_grid):
    sections = [
        design_biquad("peaking", 48000, 100, q=1.0, gain_db=3.0),
        design_biquad("peaking", 48000, 1000, q=1.0, gain_db=-3.0),
    ]
    response = cascade_response(sections, freq_grid, 48000)
    idx_100 = np.argmin(np.abs(freq_grid - 100))
    idx_1000 = np.argmin(np.abs(freq_grid - 1000))
    assert 20 * np.log10(abs(response[idx_100])) == pytest.approx(3.0, abs=0.5)
    assert 20 * np.log10(abs(response[idx_1000])) == pytest.approx(-3.0, abs=0.5)


def test_empty_response_is_rejected_by_interpolator():
    with pytest.raises(ValueError):
        interpolate_response(np.array([]), np.array([]), np.array([100.0]))


def test_non_finite_response_is_rejected_by_normalizer():
    frequencies = np.array([500.0, 700.0, 850.0, 1000.0])
    response = np.array([0.0, np.nan, 1.0, 0.0])
    # Normalization ignores non-finite samples but still requires three valid points.
    with pytest.raises(ValueError):
        normalize_response(frequencies, response)


def test_biquad_response_is_sensitive_to_q():
    first = design_biquad("peaking", 48000, 1000, q=1.0, gain_db=6.0)
    second = design_biquad("peaking", 48000, 1000, q=1.005, gain_db=6.0)
    frequencies = np.array([700.0, 850.0, 1000.0, 1200.0, 1500.0])
    h1 = biquad_response(first, frequencies, 48000)
    h2 = biquad_response(second, frequencies, 48000)
    assert not np.allclose(np.abs(h1), np.abs(h2), atol=1e-6)
