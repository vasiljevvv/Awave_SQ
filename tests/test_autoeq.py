import numpy as np
import pytest

from awavesq.autoeq import effective_eq_band, optimize_peq, _frequency_q_cap, _smooth_log_grid
from awavesq.filters import acoustic_crossover_target, cascade_response, design_biquad


def test_effective_eq_band_respects_enabled_hpf_and_lpf_only():
    fs = 48000
    # HPF-only: the top end remains unrestricted by an inactive LPF control.
    assert effective_eq_band(
        20, 20000, fs, hpf_enabled=True, hpf_frequency_hz=400,
        lpf_enabled=False, lpf_frequency_hz=500,
    ) == pytest.approx((400, 20000))
    # A band-pass speaker is equalized only inside its active acoustic band.
    assert effective_eq_band(
        20, 20000, fs, hpf_enabled=True, hpf_frequency_hz=70,
        lpf_enabled=True, lpf_frequency_hz=400,
    ) == pytest.approx((70, 400))
    # LPF-only: lower edge is not artificially raised.
    assert effective_eq_band(
        20, 20000, fs, hpf_enabled=False, hpf_frequency_hz=400,
        lpf_enabled=True, lpf_frequency_hz=70,
    ) == pytest.approx((20, 70))


def test_effective_eq_band_rejects_crossed_or_empty_passband():
    with pytest.raises(ValueError):
        effective_eq_band(
            20, 20000, 48000, hpf_enabled=True, hpf_frequency_hz=500,
            lpf_enabled=True, lpf_frequency_hz=400,
        )


def test_autoeq_does_not_flatten_intended_crossover_rolloff():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 800)
    hpf = acoustic_crossover_target(frequencies, 20, 4, "highpass", "Linkwitz-Riley")
    lpf = acoustic_crossover_target(frequencies, 70, 4, "lowpass", "Linkwitz-Riley")
    crossover_target_db = 20 * np.log10(np.maximum(hpf * lpf, 1e-12))
    solution = optimize_peq(
        frequencies, crossover_target_db, crossover_target_db, fs,
        max_filters=31, min_frequency_hz=20, max_frequency_hz=70,
    )
    assert solution.success
    assert solution.filters == ()


def test_autoeq_uses_positive_gain_to_fill_a_broad_response_dip():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 700)
    dip = design_biquad("peaking", fs, 1000, q=0.8, gain_db=-2.0)
    measured = 20 * np.log10(np.maximum(np.abs(cascade_response([dip], frequencies, fs)), 1e-12))
    solution = optimize_peq(
        frequencies, measured, np.zeros_like(frequencies), fs,
        max_filters=6, max_boost_db=8, max_cut_db=8,
    )
    assert solution.success
    assert any(section.gain_db > 0 for section in solution.filters)
    assert solution.error_rms_db < 0.5


def test_autoeq_can_use_a_boost_and_a_cut_in_the_same_cascade():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 900)
    source = [
        design_biquad("peaking", fs, 700, q=1.3, gain_db=2.5),
        design_biquad("peaking", fs, 1100, q=1.1, gain_db=-2.5),
    ]
    measured = 20 * np.log10(np.maximum(np.abs(cascade_response(source, frequencies, fs)), 1e-12))
    solution = optimize_peq(
        frequencies, measured, np.zeros_like(frequencies), fs,
        max_filters=8, max_boost_db=8, max_cut_db=8,
    )
    assert solution.success
    assert any(section.gain_db > 0 for section in solution.filters)
    assert any(section.gain_db < 0 for section in solution.filters)
    assert solution.error_rms_db < 0.7
    assert solution.recommended_preamp_db <= 0



def test_autoeq_caps_each_boost_at_six_db_and_reserves_headroom():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 800)
    dip = design_biquad("peaking", fs, 1200, q=0.9, gain_db=-8.0)
    measured = 20 * np.log10(np.maximum(np.abs(cascade_response([dip], frequencies, fs)), 1e-12))
    solution = optimize_peq(
        frequencies, measured, np.zeros_like(frequencies), fs,
        max_filters=8, max_boost_db=12.0, digital_input_peak_dbfs=0.0,
        clip_margin_db=1.0,
    )
    assert solution.filters
    assert all(section.gain_db <= 6.0 for section in solution.filters)
    assert solution.recommended_preamp_db <= 0.0
    assert solution.estimated_output_peak_dbfs <= -1.0 + 1e-6
    assert solution.recommended_preamp_db == pytest.approx(
        min(0.0, -1.0 - solution.peak_correction_db), abs=0.11
    )


def test_autoeq_headroom_peak_matches_dense_cascade_evaluation():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 360)
    source = design_biquad("peaking", fs, 1375, q=1.25, gain_db=-5.0)
    measured = 20 * np.log10(np.maximum(
        np.abs(cascade_response([source], frequencies, fs)), 1e-12
    ))
    solution = optimize_peq(
        frequencies, measured, np.zeros_like(frequencies), fs,
        max_filters=8, max_boost_db=6, max_cut_db=12,
    )
    dense = np.unique(np.concatenate((
        np.array([0.0]),
        np.geomspace(5.0, fs / 2.0, 32768),
    )))
    dense_db = 20 * np.log10(np.maximum(
        np.abs(cascade_response(solution.filters, dense, fs)), 1e-12
    ))
    assert solution.peak_correction_db == pytest.approx(float(np.max(dense_db)), abs=1e-8)


def test_autoeq_uses_known_input_peak_when_sizing_preamp():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 500)
    dip = design_biquad("peaking", fs, 900, q=0.8, gain_db=-2.0)
    measured = 20 * np.log10(np.maximum(np.abs(cascade_response([dip], frequencies, fs)), 1e-12))
    solution = optimize_peq(
        frequencies, measured, np.zeros_like(frequencies), fs,
        max_filters=4, digital_input_peak_dbfs=-12.0, clip_margin_db=1.0,
    )
    assert solution.estimated_output_peak_dbfs <= -1.0 + 1e-6



def test_autoeq_frequency_dependent_q_limits():
    assert _frequency_q_cap(50.0) == 6.0
    assert _frequency_q_cap(120.0) == 5.0
    assert _frequency_q_cap(1000.0) == 4.0
    assert _frequency_q_cap(8000.0) == 3.0


def test_autoeq_one_twelfth_octave_smoothing_reduces_narrow_interference():
    frequencies = np.geomspace(20.0, 20000.0, 1800)
    response = np.zeros_like(frequencies)
    response[np.argmin(np.abs(frequencies - 1000.0))] = -12.0
    smoothed = _smooth_log_grid(response, frequencies, 12)
    assert np.min(smoothed) > -12.0
    assert np.min(smoothed) < -0.5
    assert np.max(np.abs(smoothed)) < 12.0
