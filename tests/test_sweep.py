import numpy as np
import pytest
from scipy.signal import fftconvolve, resample_poly

from awavesq.sweep import (
    build_sweep_stimulus,
    correct_clock_drift,
    deconvolve_sweep,
    detect_timing_markers,
)


def test_dual_channel_sweep_keeps_acoustic_reference_on_right():
    stimulus = build_sweep_stimulus(
        48000, sweep_duration_seconds=0.5, start_frequency_hz=40,
        end_frequency_hz=18000, sweep_channel=0,
    )
    assert stimulus.audio.ndim == 2 and stimulus.audio.shape[1] == 2
    assert np.max(np.abs(stimulus.audio[:, 1])) > 0
    assert np.max(np.abs(stimulus.audio[:, 0])) > 0
    assert np.all(stimulus.audio[stimulus.marker_start_sample:
                                 stimulus.marker_start_sample + stimulus.reference_marker.size, 0] == 0)
    assert np.all(stimulus.audio[stimulus.marker_end_sample:
                                 stimulus.marker_end_sample + stimulus.reference_marker.size, 0] == 0)
    assert stimulus.sweep_channel == 0
    right_sweep = build_sweep_stimulus(
        48000, sweep_duration_seconds=0.5, start_frequency_hz=40,
        end_frequency_hz=18000, sweep_channel=1,
    )
    assert right_sweep.sweep_channel == 1


def test_two_markers_measure_clock_drift_and_correct_recording_rate():
    stimulus = build_sweep_stimulus(
        48000, sweep_duration_seconds=0.5, start_frequency_hz=40,
        end_frequency_hz=18000, marker_duration_seconds=0.02,
        guard_seconds=0.05, tail_seconds=0.1, sweep_channel=0,
    )
    offset = 321
    recording = np.zeros(stimulus.audio.shape[0] + offset + 100, dtype=np.float32)
    marker = stimulus.reference_marker
    for start in (stimulus.marker_start_sample, stimulus.marker_end_sample):
        recording[offset + start:offset + start + marker.size] += marker
    # Simulate a recording clock that runs 1000 ppm slower than the output clock.
    recording = resample_poly(recording, 1001, 1000)
    result = detect_timing_markers(
        recording, marker,
        stimulus.marker_end_sample - stimulus.marker_start_sample,
        sample_rate=48000,
    )
    assert result.drift_ppm == pytest.approx(1000.0, abs=80.0)
    corrected, drift = correct_clock_drift(recording, result)
    assert drift == pytest.approx(result.drift_ppm)
    assert abs(corrected.size - (recording.size * 1000 / 1001)) <= 2


def test_deconvolution_recovers_known_impulse_arrival():
    stimulus = build_sweep_stimulus(
        48000, sweep_duration_seconds=0.5, start_frequency_hz=40,
        end_frequency_hz=18000, marker_duration_seconds=0.02,
        guard_seconds=0.05, tail_seconds=0.2, sweep_channel=0,
    )
    delay = 576
    room_ir = np.zeros(1024, dtype=np.float64)
    room_ir[delay] = 1.0
    room_ir[delay + 13] = 0.25
    recorded_sweep = fftconvolve(stimulus.sweep, room_ir, mode="full")
    recording = np.concatenate((recorded_sweep, np.zeros(2048)))
    ir, arrival = deconvolve_sweep(
        recording, stimulus.sweep, stimulus.inverse_sweep, 0
    )
    assert arrival == pytest.approx(delay, abs=2)
    assert np.max(np.abs(ir)) > 0.5


def test_sweep_rejects_invalid_channel_and_too_short_markers():
    with pytest.raises(ValueError, match="Канал Sweep"):
        build_sweep_stimulus(sweep_channel=2)
    with pytest.raises(ValueError, match="двух временных маркеров"):
        detect_timing_markers(np.zeros(100), np.ones(64), 1000)
