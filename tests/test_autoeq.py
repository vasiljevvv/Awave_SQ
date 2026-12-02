import numpy as np

from awavesq.autoeq import optimize_peq
from awavesq.filters import cascade_response, design_biquad


def test_autoeq_uses_positive_gain_to_fill_a_broad_response_dip():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 700)
    dip = design_biquad("peaking", fs, 1000, q=0.8, gain_db=-5.0)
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
        design_biquad("peaking", fs, 700, q=1.3, gain_db=5.0),
        design_biquad("peaking", fs, 1100, q=1.1, gain_db=-6.0),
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
