"""Deterministic numerical regression tests for Issue #5.

All fixtures are synthetic and use float64. No Qt, audio device or vehicle is
required. Golden values below are analytic transfer-function values; the
SciPy comparison independently checks the digital biquad implementation.
"""
import numpy as np
import pytest
from scipy.signal import freqz

from awavesq.autoeq import optimize_peq
from awavesq.calibration import CalibrationCurve, apply_calibration_to_spectrum, load_calibration
from awavesq.curves import interpolate_response, load_frequency_response, normalize_response
from awavesq.filters import acoustic_crossover_target, biquad_response, cascade_response, design_biquad


COMPLEX_RESPONSE_TOL = 1e-10


@pytest.fixture
def log_frequency_grid():
    return np.geomspace(20.0, 20000.0, 1000)


def test_biquad_complex_response_matches_independent_scipy_freqz():
    sample_rate = 48000
    section = design_biquad("peaking", sample_rate, 1375.0, q=1.25, gain_db=4.5)
    frequencies = np.array([80.0, 500.0, 1375.0, 4000.0, 18000.0])
    b, a = section.normalized
    _w, expected = freqz(b, a, worN=2.0 * np.pi * frequencies / sample_rate)
    actual = biquad_response(section, frequencies, sample_rate)
    np.testing.assert_allclose(actual, expected, rtol=COMPLEX_RESPONSE_TOL, atol=COMPLEX_RESPONSE_TOL)


@pytest.mark.parametrize("kind", ["lowpass", "highpass"])
def test_biquad_dc_and_nyquist_endpoints(kind):
    section = design_biquad(kind, 48000, 1000.0)
    response = biquad_response(section, np.array([0.0, 24000.0]), 48000)
    if kind == "lowpass":
        assert abs(response[0]) == pytest.approx(1.0, abs=1e-12)
        assert abs(response[1]) < 1e-12
    else:
        assert abs(response[0]) < 1e-12
        assert abs(response[1]) == pytest.approx(1.0, abs=1e-12)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"frequency_hz": -1.0}, {"frequency_hz": 0.0},
        {"frequency_hz": 24000.0}, {"frequency_hz": float("nan")},
        {"q": 0.0}, {"q": -1.0}, {"q": float("inf")},
        {"gain_db": 24.01}, {"gain_db": -24.01}, {"gain_db": float("nan")},
    ],
)
def test_biquad_design_rejects_invalid_frequency_q_and_gain(kwargs):
    parameters = dict(kind="peaking", sample_rate=48000, frequency_hz=1000.0, q=1.0, gain_db=0.0)
    parameters.update(kwargs)
    with pytest.raises(ValueError):
        design_biquad(**parameters)


def test_cascade_response_is_product_of_individual_complex_responses():
    sample_rate = 48000
    frequencies = np.array([100.0, 700.0, 1000.0, 4000.0, 12000.0])
    sections = (
        design_biquad("peaking", sample_rate, 700.0, 1.1, 3.0),
        design_biquad("peaking", sample_rate, 1100.0, 1.4, -2.0),
        design_biquad("highpass", sample_rate, 70.0, 1 / np.sqrt(2)),
    )
    expected = np.ones(frequencies.shape, dtype=np.complex128)
    for section in sections:
        expected *= biquad_response(section, frequencies, sample_rate)
    np.testing.assert_allclose(cascade_response(sections, frequencies, sample_rate), expected,
                               rtol=COMPLEX_RESPONSE_TOL, atol=COMPLEX_RESPONSE_TOL)


@pytest.mark.parametrize(
    "order,ratio,alignment,expected_db",
    [
        (2, 1.0, "lowpass", -3.0102999566), (2, 1.0, "highpass", -3.0102999566),
        (4, 1.0, "lowpass", -6.0205999133), (4, 0.5, "lowpass", -0.526578),
        (4, 2.0, "lowpass", -24.609), (4, 0.5, "highpass", -24.609),
        (4, 2.0, "highpass", -0.526578), (6, 1.0, "lowpass", -6.0205999133),
        (8, 1.0, "highpass", -6.0205999133),
    ],
)
def test_linkwitz_riley_target_golden_magnitudes(order, ratio, alignment, expected_db):
    magnitude = acoustic_crossover_target(np.array([400.0 * ratio]), 400.0, order, alignment,
                                          "Linkwitz-Riley")[0]
    assert 20.0 * np.log10(magnitude) == pytest.approx(expected_db, abs=0.002)


@pytest.mark.parametrize("alignment", ["lowpass", "highpass"])
def test_butterworth_target_is_minus_three_db_at_cutoff(alignment):
    magnitude = acoustic_crossover_target(np.array([1000.0]), 1000.0, 4, alignment, "Butterworth")[0]
    assert 20.0 * np.log10(magnitude) == pytest.approx(-3.0102999566, abs=1e-9)


def test_calibration_uses_log_frequency_interpolation_and_zero_outside_coverage():
    curve = CalibrationCurve(np.array([20.0, 200.0, 2000.0, 20000.0]),
                             np.array([-2.0, 0.0, 4.0, 8.0]), "synthetic")
    query = np.array([10.0, 20.0, np.sqrt(20.0 * 200.0), 200.0, 20000.0, 24000.0])
    np.testing.assert_allclose(curve.correction_at(query), [0.0, -2.0, -1.0, 0.0, 8.0, 0.0],
                               atol=1e-12)


def test_calibration_loader_keeps_last_duplicate_frequency(tmp_path):
    path = tmp_path / "duplicate_cal.txt"
    path.write_text("20 -1\n100 0\n1000 1\n100 2\n", encoding="utf-8")
    curve = load_calibration(path)
    np.testing.assert_allclose(curve.frequencies_hz, [20.0, 100.0, 1000.0])
    np.testing.assert_allclose(curve.correction_db, [-1.0, 2.0, 1.0])


@pytest.mark.parametrize("contents", [
    "not calibration data", "20 -1\n100 0\n1000 nan\n",
    "20 -1\n100 0\n1000 inf\n", "20 -40\n100 0\n1000 1\n",
])
def test_calibration_loader_rejects_malformed_nonfinite_or_excessive_data(tmp_path, contents):
    path = tmp_path / "bad_cal.txt"
    path.write_text(contents, encoding="utf-8")
    with pytest.raises(ValueError):
        load_calibration(path)


def test_apply_calibration_rejects_mismatched_frequency_and_spectrum_shapes():
    curve = CalibrationCurve(np.array([20.0, 100.0, 1000.0]),
                             np.array([-1.0, 0.0, 1.0]), "synthetic")
    with pytest.raises(ValueError):
        apply_calibration_to_spectrum(np.array([100.0, 200.0]), np.zeros(3), curve)


def test_response_normalization_uses_median_and_rejects_insufficient_reference_points():
    frequencies = np.array([400.0, 500.0, 700.0, 1000.0, 1200.0])
    response = np.array([3.0, 2.0, 4.0, 6.0, 8.0])
    normalized = normalize_response(frequencies, response)
    assert np.median(normalized[1:4]) == pytest.approx(0.0, abs=1e-12)
    with pytest.raises(ValueError):
        normalize_response(frequencies, response, (600.0, 800.0))


def test_log_interpolation_has_exact_midpoint_and_endpoint_hold():
    source_f = np.array([100.0, 1000.0])
    source_db = np.array([-2.0, 8.0])
    target_f = np.array([10.0, 100.0, np.sqrt(100000.0), 1000.0, 10000.0])
    np.testing.assert_allclose(interpolate_response(source_f, source_db, target_f),
                               [-2.0, -2.0, 3.0, 8.0, 8.0], atol=1e-12)


@pytest.mark.parametrize("source_f,source_db", [
    (np.array([100.0]), np.array([0.0])),
    (np.array([100.0, 100.0]), np.array([0.0, 1.0])),
    (np.array([100.0, 50.0]), np.array([0.0, 1.0])),
    (np.array([0.0, 100.0]), np.array([0.0, 1.0])),
])
def test_log_interpolation_rejects_short_or_invalid_source_axis(source_f, source_db):
    with pytest.raises(ValueError):
        interpolate_response(source_f, source_db, np.array([100.0, 200.0]))


def test_response_import_averages_duplicate_frequency_bins(tmp_path):
    path = tmp_path / "duplicates.txt"
    path.write_text("20 -2\n100 0\n100 2\n1000 4\n", encoding="utf-8")
    frequencies, response = load_frequency_response(path)
    np.testing.assert_allclose(frequencies, [20.0, 100.0, 1000.0])
    np.testing.assert_allclose(response, [-2.0, 1.0, 4.0])


def test_autoeq_identity_input_has_no_filters_and_predicts_exact_target():
    frequencies = np.geomspace(20.0, 20000.0, 160)
    measured = np.full(frequencies.shape, -3.0)
    solution = optimize_peq(frequencies, measured, measured.copy(), 48000, max_filters=4,
                            min_frequency_hz=20.0, max_frequency_hz=20000.0,
                            digital_input_peak_dbfs=-12.0, clip_margin_db=1.5)
    assert solution.success
    assert solution.filters == ()
    np.testing.assert_allclose(solution.predicted_db, measured, atol=1e-12)
    assert solution.peak_correction_db == pytest.approx(0.0, abs=1e-12)
    # No attenuation is required: the known input peak already has ample headroom.
    assert solution.recommended_preamp_db == pytest.approx(0.0, abs=1e-12)
    assert solution.estimated_output_peak_dbfs == pytest.approx(-12.0, abs=1e-12)


def test_autoeq_preamp_uses_dense_cascade_peak_and_clip_margin():
    frequencies = np.geomspace(20.0, 20000.0, 200)
    dip = design_biquad("peaking", 48000, 1200.0, q=0.9, gain_db=-6.0)
    measured = -4.0 + 20.0 * np.log10(np.maximum(
        np.abs(biquad_response(dip, frequencies, 48000)), 1e-12))
    solution = optimize_peq(frequencies, measured, np.full(frequencies.shape, -4.0), 48000,
                            max_filters=4, min_frequency_hz=20.0, max_frequency_hz=20000.0,
                            digital_input_peak_dbfs=-3.0, clip_margin_db=1.25)
    assert solution.success
    assert solution.peak_correction_db >= 0.0
    assert solution.recommended_preamp_db == pytest.approx(
        min(0.0, -1.25 - (-3.0 + solution.peak_correction_db)), abs=1e-10)
    assert solution.estimated_output_peak_dbfs <= -1.25 + 1e-9


def test_autoeq_rejects_nonfinite_response_and_frequency_above_nyquist():
    frequencies = np.geomspace(20.0, 20000.0, 100)
    response = np.zeros(frequencies.shape)
    with pytest.raises(ValueError):
        optimize_peq(frequencies, response, response, 48000)
    bad = response.copy()
    bad[10] = np.nan
    with pytest.raises(ValueError):
        optimize_peq(frequencies, bad, response, 48000)
    with pytest.raises(ValueError):
        optimize_peq(np.array([20.0, 100.0, 24001.0]), np.zeros(3), np.zeros(3), 48000)


def test_biquad_regression_is_sensitive_to_q_change_off_center():
    frequencies = np.array([800.0, 1000.0, 1200.0])
    a = design_biquad("peaking", 48000, 1000.0, q=1.0, gain_db=6.0)
    b = design_biquad("peaking", 48000, 1000.0, q=1.005, gain_db=6.0)
    response_a = 20.0 * np.log10(np.abs(biquad_response(a, frequencies, 48000)))
    response_b = 20.0 * np.log10(np.abs(biquad_response(b, frequencies, 48000)))
    assert np.max(np.abs(response_a - response_b)) > 1e-4
