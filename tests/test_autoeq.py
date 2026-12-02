import numpy as np
import pytest

from awavesq.autoeq import optimize_peq
from awavesq.filters import cascade_response, design_biquad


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
