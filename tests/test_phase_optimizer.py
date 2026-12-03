import numpy as np
import pytest

from awavesq.phase_optimizer import rank_phase_candidates
from awavesq.sweep import SweepAnalysis, TimingMarkers


def make_analysis(phase_offset=0.0, correlation=0.95, drift=2.0):
    f = np.geomspace(40, 1000, 512)
    markers = TimingMarkers(100, 200000, 199900, 199900, drift, correlation, correlation)
    return SweepAnalysis(
        frequencies_hz=f,
        magnitude_db=np.zeros_like(f),
        phase_rad=np.full_like(f, phase_offset),
        group_delay_ms=np.zeros_like(f),
        impulse_response=np.zeros(32),
        impulse_time_seconds=np.arange(32) / 48000,
        arrival_delay_ms=0.0,
        clock_drift_ppm=drift,
        timing_markers=markers,
    )


def test_phase_optimizer_prefers_rotation_that_aligns_measured_phase():
    first = make_analysis(0.0)
    second = make_analysis(-np.deg2rad(36.0))
    result = rank_phase_candidates(first, second, 400.0)
    best = result.candidates[0]
    assert best.rotation_deg == 36
    assert best.polarity == 1
    assert best.mean_coherence == pytest.approx(1.0, abs=1e-8)


def test_phase_optimizer_keeps_polarity_as_separate_discrete_choice():
    first = make_analysis(0.0)
    second = make_analysis(np.pi)
    result = rank_phase_candidates(first, second, 400.0)
    best = result.candidates[0]
    assert best.rotation_deg == 0
    assert best.polarity == -1
    equivalent = next(
        item for item in result.candidates
        if item.rotation_deg == 180 and item.polarity == 1
    )
    assert equivalent.mean_coherence == pytest.approx(best.mean_coherence, abs=1e-8)


def test_phase_optimizer_rejects_bad_marker_quality_and_clock_drift():
    with pytest.raises(ValueError, match="Ненадёжная временная опора"):
        rank_phase_candidates(make_analysis(correlation=0.2), make_analysis(), 400.0)
    with pytest.raises(ValueError, match="Clock drift"):
        rank_phase_candidates(make_analysis(drift=150.0), make_analysis(), 400.0)


def test_phase_optimizer_rejects_invalid_frequency_band():
    with pytest.raises(ValueError, match="общего измеренного диапазона"):
        rank_phase_candidates(make_analysis(), make_analysis(), 5000.0)
