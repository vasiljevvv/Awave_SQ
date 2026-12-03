import numpy as np
import pytest
import pytest

from awavesq.advanced_eq import optimize_shelves_then_peq, phase_candidate_bank
from awavesq.filters import design_biquad


def test_phase_candidate_bank_quantizes_rotation_and_keeps_polarity_separate():
    f = np.geomspace(60, 800, 64)
    left = np.ones(64, dtype=complex)
    right = np.ones(64, dtype=complex)
    bank = phase_candidate_bank(left, right, f, rotations_deg=(0, 6, 360))
    assert len(bank) == 6
    assert {(c.rotation_deg, c.polarity) for c in bank} == {
        (0, 1), (6, 1), (360, 1), (0, -1), (6, -1), (360, -1)
    }
    assert np.allclose(bank[0].combined, 2.0)
    assert np.allclose(bank[1].combined, 0.0)


def test_phase_candidate_bank_rejects_non_hardware_rotation_step():
    f = np.geomspace(60, 800, 64)
    with pytest.raises(ValueError, match="шагом 6"):
        phase_candidate_bank(np.ones(64), np.ones(64), f, rotations_deg=(5,))


def test_phase_candidate_bank_applies_allpass_as_complex_phase_only():
    f = np.geomspace(60, 800, 64)
    ap = design_biquad("allpass", 48000, 400, q=0.707)
    bank = phase_candidate_bank(
        np.ones(64), np.ones(64), f, rotations_deg=(0,),
        include_polarity=False, allpass_sections=(ap,), sample_rate=48000,
    )
    assert len(bank) == 1
    assert np.all(np.isfinite(bank[0].combined))


def test_shelf_assisted_eq_returns_explicit_shelves_and_peq_bank():
    f = np.geomspace(20, 20000, 300)
    measured = np.zeros_like(f)
    target = np.where(f < 200, 3.0, np.where(f > 5000, -2.0, 0.0))
    solution = optimize_shelves_then_peq(
        f, measured, target, 48000,
        min_frequency_hz=30, max_frequency_hz=18000,
        shelf_gain_limit_db=4.0, max_peq_filters=8,
        max_boost_db=3.0, max_cut_db=10.0,
    )
    assert solution.success
    assert solution.low_shelf is not None
    assert solution.high_shelf is not None
    assert solution.peq is not None
    assert np.all(np.isfinite(solution.predicted_db))


@pytest.mark.parametrize("low_hz,high_hz", [(20.0, 70.0), (70.0, 400.0), (400.0, 20000.0)])
def test_shelf_assisted_eq_accepts_realistic_driver_passbands(low_hz, high_hz):
    frequencies = np.geomspace(low_hz, high_hz, 160)
    measured = np.zeros_like(frequencies)
    target = np.zeros_like(frequencies)
    solution = optimize_shelves_then_peq(
        frequencies, measured, target, 48000,
        min_frequency_hz=low_hz,
        max_frequency_hz=high_hz,
        max_peq_filters=2,
    )
    assert solution.success
    assert solution.error_rms_db < 0.1


def test_shelf_assisted_eq_allows_fixed_slope_bounds():
    frequencies = np.geomspace(400.0, 20000.0, 160)
    solution = optimize_shelves_then_peq(
        frequencies, np.zeros_like(frequencies), np.zeros_like(frequencies), 48000,
        min_frequency_hz=400.0,
        max_frequency_hz=20000.0,
        shelf_slope_min=0.7,
        shelf_slope_max=0.7,
        max_peq_filters=2,
    )
    assert solution.success
