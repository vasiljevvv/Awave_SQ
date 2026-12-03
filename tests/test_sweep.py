import numpy as np
import pytest
from scipy.signal import fftconvolve, resample_poly

from awavesq.sweep import (
    build_sweep_stimulus,
    correct_clock_drift,
    deconvolve_sweep,
    detect_timing_markers,
    analyze_sweep_recording,
    SweepAnalysis,
    phase_at_frequency,
    calculate_phase_alignment,
    coherent_sum_responses,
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



def test_sweep_arrival_is_relative_to_right_cdt_reference():
    stimulus = build_sweep_stimulus(
        48000, sweep_duration_seconds=0.5, start_frequency_hz=40,
        end_frequency_hz=18000, marker_duration_seconds=0.02,
        guard_seconds=0.05, tail_seconds=0.2, sweep_channel=0,
    )
    reference_delay = 120
    measured_delay = reference_delay + 48
    recording = np.zeros(stimulus.audio.shape[0] + 4096, dtype=np.float32)
    marker = stimulus.reference_marker
    for start in (stimulus.marker_start_sample, stimulus.marker_end_sample):
        pos = start + reference_delay
        recording[pos:pos + marker.size] += marker
    room_ir = np.zeros(256, dtype=np.float32)
    room_ir[0] = 1.0
    sweep_response = fftconvolve(stimulus.sweep, room_ir)
    pos = stimulus.sweep_start_sample + measured_delay
    recording[pos:pos + sweep_response.size] += sweep_response
    result = analyze_sweep_recording(recording, stimulus)
    assert result.arrival_delay_ms == pytest.approx(48 / 48000 * 1000, abs=0.15)


def test_phase_alignment_uses_arrival_to_choose_correct_phase_cycle():
    frequency = 1000.0
    reference_phase = 0.35
    arrival_difference_ms = 1.2
    measured_phase = reference_phase - 2 * np.pi * frequency * arrival_difference_ms / 1000
    result = calculate_phase_alignment(
        reference_phase, measured_phase, frequency,
        arrival_difference_ms=arrival_difference_ms,
    )
    assert result.delay_to_add_to_reference_ms == pytest.approx(1.2, abs=1e-8)
    assert result.residual_phase_deg == pytest.approx(0.0, abs=1e-8)


def test_phase_interpolation_uses_log_frequency_axis():
    frequencies = np.geomspace(20, 20000, 300)
    phase = 0.2 * np.log(frequencies)
    analysis = SweepAnalysis(
        frequencies_hz=frequencies,
        magnitude_db=np.zeros_like(frequencies),
        phase_rad=phase,
        group_delay_ms=np.zeros_like(frequencies),
        impulse_response=np.array([1.0]),
        impulse_time_seconds=np.array([0.0]),
        arrival_delay_ms=0.0,
        clock_drift_ppm=0.0,
        timing_markers=None,
    )
    assert phase_at_frequency(analysis, 1000.0) == pytest.approx(0.2 * np.log(1000), abs=1e-4)



def _synthetic_sweep_analysis(phase_offset=0.0, low=20.0, high=20000.0):
    frequencies = np.geomspace(low, high, 1000)
    return SweepAnalysis(
        frequencies_hz=frequencies,
        magnitude_db=np.zeros_like(frequencies),
        phase_rad=np.full_like(frequencies, phase_offset),
        group_delay_ms=np.zeros_like(frequencies),
        impulse_response=np.array([1.0]),
        impulse_time_seconds=np.array([0.0]),
        arrival_delay_ms=0.0,
        clock_drift_ppm=0.0,
        timing_markers=None,
    )


def test_coherent_sum_of_two_identical_sources_is_plus_six_db():
    result = coherent_sum_responses({
        "left": _synthetic_sweep_analysis(),
        "right": _synthetic_sweep_analysis(),
    })
    assert result.component_ids == ("left", "right")
    assert result.magnitude_db == pytest.approx(6.0206, abs=1e-3)


def test_coherent_sum_accounts_for_polarity_and_delay():
    reference = _synthetic_sweep_analysis()
    same = _synthetic_sweep_analysis()
    inverted = coherent_sum_responses(
        {"reference": reference, "inverted": same},
        polarity_inverted={"inverted": True},
    )
    assert np.max(inverted.magnitude_db) < -100.0
    delayed = coherent_sum_responses(
        {"reference": reference, "delayed": same},
        delays_ms={"delayed": 0.25},
        frequency_min_hz=1000,
        frequency_max_hz=1000.1,
        points=128,
    )
    assert np.mean(delayed.magnitude_db) == pytest.approx(3.0103, abs=0.05)


def test_coherent_sum_uses_only_common_measured_frequency_range():
    result = coherent_sum_responses({
        "wide": _synthetic_sweep_analysis(20, 20, 20000),
        "sub": _synthetic_sweep_analysis(30, 30, 200),
    })
    assert result.frequencies_hz[0] >= 30.0
    assert result.frequencies_hz[-1] <= 200.0
    with pytest.raises(ValueError, match="общего частотного"):
        coherent_sum_responses({
            "a": _synthetic_sweep_analysis(20, 20, 100),
            "b": _synthetic_sweep_analysis(200, 200, 20000),
        })



def test_crossover_pair_sum_uses_one_octave_around_fc_and_only_two_sources():
    from awavesq.sweep import coherent_sum_crossover_pair

    analyses = {
        "wide_l": _synthetic_sweep_analysis(0.0, 20.0, 20000.0),
        "mid_l": _synthetic_sweep_analysis(0.0, 20.0, 20000.0),
        "wide_r": _synthetic_sweep_analysis(0.0, 20.0, 20000.0),
    }
    result = coherent_sum_crossover_pair(
        analyses, "wide_l", "mid_l", 400.0, octave_width=1.0, points=256
    )
    assert result.component_ids == ("wide_l", "mid_l")
    assert result.frequencies_hz[0] == pytest.approx(400.0 / np.sqrt(2.0))
    assert result.frequencies_hz[-1] == pytest.approx(400.0 * np.sqrt(2.0))
    assert result.magnitude_db == pytest.approx(6.0206, abs=1e-3)


def test_crossover_pair_sum_rejects_same_driver_and_invalid_octave_width():
    from awavesq.sweep import coherent_sum_crossover_pair

    analyses = {"a": _synthetic_sweep_analysis(), "b": _synthetic_sweep_analysis()}
    with pytest.raises(ValueError, match="два разных"):
        coherent_sum_crossover_pair(analyses, "a", "a", 400.0)
    with pytest.raises(ValueError, match="Ширина окна"):
        coherent_sum_crossover_pair(analyses, "a", "b", 400.0, octave_width=0.0)


def test_coherent_sum_applies_phase_rotation_separately_from_delay_and_polarity():
    frequencies = np.geomspace(20.0, 20000.0, 128)
    first = _synthetic_sweep_analysis(0.0, 20.0, 20000.0)
    second = _synthetic_sweep_analysis(0.0, 20.0, 20000.0)
    base = coherent_sum_responses({"a": first, "b": second}, frequency_min_hz=100, frequency_max_hz=1000)
    rotated = coherent_sum_responses(
        {"a": first, "b": second}, frequency_min_hz=100, frequency_max_hz=1000,
        phase_rotation_deg={"b": 180},
    )
    assert np.all(rotated.magnitude_db < base.magnitude_db - 40.0)
    with pytest.raises(ValueError, match="шагом 6"):
        coherent_sum_responses(
            {"a": first, "b": second}, frequency_min_hz=100, frequency_max_hz=1000,
            phase_rotation_deg={"b": 5},
        )


def test_timing_marker_correlation_is_normalized_and_gain_independent():
    rng = np.random.default_rng(20261203)
    marker = rng.standard_normal(512).astype(np.float32)
    recording = np.zeros(24000, dtype=np.float32)
    recording[1200:1712] = marker * 0.25
    recording[11200:11712] = marker * 0.25
    result = detect_timing_markers(
        recording, marker, 10000,
        max_drift_ppm=100.0,
        first_search_samples=5000,
        sample_rate=48000,
    )
    assert result.correlation_first == pytest.approx(1.0, abs=1e-6)
    assert result.correlation_second == pytest.approx(1.0, abs=1e-6)
    assert 0.0 <= result.correlation_first <= 1.0
    assert 0.0 <= result.correlation_second <= 1.0

    quieter = recording * 0.01
    quiet_result = detect_timing_markers(
        quieter, marker, 10000,
        max_drift_ppm=100.0,
        first_search_samples=5000,
        sample_rate=48000,
    )
    assert quiet_result.correlation_first == pytest.approx(
        result.correlation_first, abs=1e-6
    )
    assert quiet_result.correlation_second == pytest.approx(
        result.correlation_second, abs=1e-6
    )


def test_capture_sweep_fails_fast_if_stream_stops_before_all_samples(monkeypatch):
    import sounddevice as sd
    from awavesq.sweep import capture_sweep

    class InactiveStream:
        active = False

        def __init__(self, **kwargs):
            self.callback = kwargs["callback"]

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    monkeypatch.setattr(sd, "query_devices", lambda device: {
        "hostapi": 0, "max_output_channels": 2
    })
    monkeypatch.setattr(sd, "check_input_settings", lambda **kwargs: None)
    monkeypatch.setattr(sd, "check_output_settings", lambda **kwargs: None)
    monkeypatch.setattr(sd, "Stream", InactiveStream)
    monkeypatch.setattr(sd, "sleep", lambda milliseconds: None)
    stimulus = build_sweep_stimulus(
        8000, sweep_duration_seconds=0.25,
        start_frequency_hz=100, end_frequency_hz=3000,
        marker_duration_seconds=0.008,
        marker_start_hz=500, marker_end_hz=3000,
        guard_seconds=0.02, tail_seconds=0.1,
    )
    with pytest.raises(RuntimeError, match="остановился преждевременно"):
        capture_sweep(0, 1, stimulus)



def _record_sweep_with_system(stimulus, reference_delay, measured_delay, room_ir):
    recording = np.zeros(stimulus.audio.shape[0] + 2048, dtype=np.float32)
    marker = stimulus.reference_marker
    for start in (stimulus.marker_start_sample, stimulus.marker_end_sample):
        position = start + reference_delay
        recording[position:position + marker.size] += marker
    recorded_sweep = fftconvolve(stimulus.sweep, room_ir, mode="full")
    position = stimulus.sweep_start_sample + measured_delay
    recording[position:position + recorded_sweep.size] += recorded_sweep
    return recording


def test_sweep_phase_is_independent_of_pre_roll_window_length():
    common = dict(
        sample_rate=8000, sweep_duration_seconds=0.25,
        start_frequency_hz=100, end_frequency_hz=3000,
        marker_duration_seconds=0.02, marker_start_hz=500,
        marker_end_hz=3000, tail_seconds=0.1, sweep_channel=0,
    )
    short_guard = build_sweep_stimulus(**common, guard_seconds=0.05)
    long_guard = build_sweep_stimulus(**common, guard_seconds=0.20)
    room_ir = np.zeros(96, dtype=np.float32)
    room_ir[0] = 1.0
    room_ir[32] = 0.4
    reference_delay = 40
    measured_delay = reference_delay + 24
    first = analyze_sweep_recording(
        _record_sweep_with_system(short_guard, reference_delay, measured_delay, room_ir),
        short_guard,
    )
    second = analyze_sweep_recording(
        _record_sweep_with_system(long_guard, reference_delay, measured_delay, room_ir),
        long_guard,
    )
    assert first.arrival_delay_ms == pytest.approx(3.0, abs=0.15)
    assert second.arrival_delay_ms == pytest.approx(3.0, abs=0.15)
    phase_first = phase_at_frequency(first, 997.0)
    phase_second = phase_at_frequency(second, 997.0)
    wrapped_difference = (phase_first - phase_second + np.pi) % (2 * np.pi) - np.pi
    assert wrapped_difference == pytest.approx(0.0, abs=0.12)



def test_timing_marker_detection_rejects_weak_correlation_and_invalid_limits():
    marker = np.random.default_rng(7).standard_normal(256).astype(np.float32)
    silence = np.zeros(12000, dtype=np.float32)
    with pytest.raises(ValueError, match="Надёжность временных маркеров"):
        detect_timing_markers(
            silence, marker, 5000, sample_rate=48000,
            first_search_samples=4000,
        )
    with pytest.raises(ValueError, match="Предел clock drift"):
        detect_timing_markers(
            silence, marker, 5000, max_drift_ppm=float("nan"),
            sample_rate=48000,
        )
