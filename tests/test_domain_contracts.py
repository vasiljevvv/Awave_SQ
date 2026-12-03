"""Invariant tests for domain value objects crossing layer boundaries."""
import numpy as np
import pytest

from awavesq.domain.audio import CaptureReport, InputDevice, OutputDevice
from awavesq.domain.mmm import MmmResult
from awavesq.domain.sweep import (
    PhaseAlignment, SweepAnalysis, SweepStimulus, SweepSumResponse, TimingMarkers,
)


def test_mmm_result_validates_shapes_duration_and_immutable_arrays():
    frequencies = np.geomspace(20.0, 20000.0, 64)
    recording = np.zeros(4800)
    result = MmmResult(
        frequencies, np.zeros(64), np.zeros(64), np.zeros(64),
        recording, recording, 48000, 0.1, 4,
        0.2, 0.1, 0.05, (), (500.0, 1000.0),
    )
    assert not result.frequencies_hz.flags.writeable
    assert not result.input_recording.flags.writeable
    with pytest.raises(ValueError, match="одинаковую длину"):
        MmmResult(
            frequencies, np.zeros(64), np.zeros(64), np.zeros(64),
            recording, recording[:-1], 48000, 0.1, 4,
            0.2, 0.1, 0.05, (),
        )
    with pytest.raises(ValueError, match="Длительность"):
        MmmResult(
            frequencies, np.zeros(64), np.zeros(64), np.zeros(64),
            recording, recording, 48000, 1.0, 4,
            0.2, 0.1, 0.05, (),
        )


def test_sweep_stimulus_validates_channels_markers_and_is_immutable():
    from awavesq.core.sweep import build_sweep_stimulus

    stimulus = build_sweep_stimulus(
        48000, sweep_duration_seconds=0.25, start_frequency_hz=40,
        end_frequency_hz=18000, marker_duration_seconds=0.02,
        guard_seconds=0.05, tail_seconds=0.1,
    )
    assert not stimulus.audio.flags.writeable
    with pytest.raises(ValueError, match="выходят за границы"):
        SweepStimulus(
            stimulus.audio, stimulus.sweep, stimulus.inverse_sweep,
            stimulus.reference_marker, stimulus.sample_rate,
            stimulus.audio.shape[0] + 1, stimulus.marker_start_sample,
            stimulus.marker_end_sample, stimulus.sweep_channel,
        )


def test_timing_markers_reject_inconsistent_sample_separation():
    with pytest.raises(ValueError, match="противоречат"):
        TimingMarkers(10, 100, 90, 89, 0.0, 0.9, 0.9)


def test_sweep_analysis_rejects_mismatched_response_arrays():
    frequencies = np.geomspace(20.0, 20000.0, 32)
    with pytest.raises(ValueError, match="совпадать по размеру"):
        SweepAnalysis(
            frequencies, np.zeros(32), np.zeros(31), np.zeros(32),
            np.array([1.0]), np.array([0.0]), 0.0, 0.0, None,
        )


def test_sweep_sum_requires_two_unique_components():
    frequencies = np.geomspace(20.0, 20000.0, 32)
    with pytest.raises(ValueError, match="минимум два"):
        SweepSumResponse(frequencies, np.zeros(32), np.zeros(32), ("left",))
    with pytest.raises(ValueError, match="уникальными"):
        SweepSumResponse(frequencies, np.zeros(32), np.zeros(32), ("left", "left"))


def test_phase_alignment_rejects_non_finite_values():
    with pytest.raises(ValueError, match="конечными"):
        PhaseAlignment(float("nan"), 0.0, 0.0)


def test_audio_device_and_capture_contracts_reject_invalid_values():
    with pytest.raises(ValueError):
        InputDevice(-1, "Mic", "WASAPI", 1, 48000.0)
    with pytest.raises(ValueError):
        OutputDevice(0, "Speakers", "WASAPI", 0, 48000.0)
    with pytest.raises(ValueError):
        CaptureReport("capture.wav", 48000, 1, 0.0, -3.0, -20.0, False, 0)



def test_spectral_domain_models_allow_dc_as_the_first_bin():
    frequencies = np.array([0.0, 100.0, 200.0])
    analysis = SweepAnalysis(
        frequencies, np.zeros(3), np.zeros(3), np.zeros(3),
        np.array([1.0]), np.array([0.0]), 0.0, 0.0, None,
    )
    assert analysis.frequencies_hz[0] == 0.0
