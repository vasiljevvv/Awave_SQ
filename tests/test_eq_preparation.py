"""Tests for deterministic EQ preparation functions."""
import numpy as np
import pytest

from awavesq.core.eq_preparation import (
    acoustic_crossover_target_db, bypass_crossover_solution,
    compose_target_curve, crossover_passband_mask, prepare_eq_data,
)


def test_prepare_eq_data_filters_invalid_points_and_normalizes_reference_band():
    frequencies = np.geomspace(20.0, 20000.0, 512)
    measured = np.full_like(frequencies, 6.0)
    frequencies[100] = np.nan
    measured[100] = np.nan
    target_f = np.geomspace(20.0, 20000.0, 128)
    target = np.full_like(target_f, 3.0)
    prepared = prepare_eq_data(
        frequencies, measured, 48000,
        target_frequencies_hz=target_f, target_response_db=target,
        active_band_hz=(400.0, 18000.0), reference_band_hz=(500.0, 1000.0),
        source_name="test",
    )
    assert prepared.source_name == "test"
    np.testing.assert_allclose(prepared.measured_db, 0.0)
    np.testing.assert_allclose(prepared.target_shape_db, 0.0)


def test_prepare_eq_data_rejects_target_without_active_band_coverage():
    frequencies = np.geomspace(20.0, 20000.0, 256)
    with pytest.raises(ValueError, match="не покрывает"):
        prepare_eq_data(
            frequencies, np.zeros_like(frequencies), 48000,
            target_frequencies_hz=np.geomspace(500.0, 10000.0, 64),
            target_response_db=np.zeros(64),
            active_band_hz=(400.0, 18000.0), reference_band_hz=(500.0, 1000.0),
        )


def test_acoustic_crossover_target_db_combines_enabled_filters():
    frequencies = np.geomspace(20.0, 20000.0, 512)
    response = acoustic_crossover_target_db(
        frequencies, hpf_enabled=True, hpf_frequency_hz=400.0, hpf_order=4,
        lpf_enabled=False, lpf_frequency_hz=0.0, lpf_order=0, family="Linkwitz-Riley",
    )
    assert response.shape == frequencies.shape
    assert np.all(np.isfinite(response))
    assert response[0] < -20.0


def test_crossover_passband_mask_uses_active_crossover_limits():
    frequencies = np.array([100.0, 400.0, 800.0, 1200.0, 2000.0])
    mask = crossover_passband_mask(
        frequencies, hpf_enabled=True, hpf_frequency_hz=400.0,
        lpf_enabled=False, lpf_frequency_hz=0.0,
        sample_rate=48000, fallback_band_hz=(20.0, 20000.0),
    )
    np.testing.assert_array_equal(mask, [False, False, True, True, True])


def test_compose_target_curve_rejects_reference_band_gain_shift():
    frequencies = np.geomspace(20.0, 20000.0, 512)
    with pytest.raises(RuntimeError, match="смещает"):
        compose_target_curve(
            frequencies, np.zeros_like(frequencies), 85.0,
            np.ones_like(frequencies),
            reference_band_hz=(500.0, 1000.0),
        )


def test_bypass_crossover_solution_preserves_measured_response():
    frequencies = np.geomspace(20.0, 20000.0, 128)
    measured = np.linspace(-4.0, 3.0, frequencies.size)
    solution = bypass_crossover_solution(frequencies, measured)
    assert solution.alignment == "bypass"
    np.testing.assert_allclose(solution.predicted_db, measured)
    np.testing.assert_allclose(solution.target_db, 0.0)



def test_bypass_crossover_rejects_non_monotonic_frequency_grid():
    frequencies = np.array([100.0, 200.0, 150.0])
    with pytest.raises(ValueError, match="корректные"):
        bypass_crossover_solution(frequencies, np.zeros(3))
