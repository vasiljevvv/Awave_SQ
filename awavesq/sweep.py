"""Audio-device and project-file adapters for the pure Sweep core."""
from __future__ import annotations

from pathlib import Path
import json
import threading

import numpy as np
from scipy.io import wavfile

from .core.sweep import (
    PhaseAlignment, SweepAnalysis, SweepStimulus, SweepSumResponse, TimingMarkers,
    analyze_sweep_recording, build_sweep_stimulus, calculate_phase_alignment,
    coherent_sum_crossover_pair, coherent_sum_responses, correct_clock_drift,
    deconvolve_sweep, detect_timing_markers, phase_at_frequency,
)


def capture_sweep(
    input_device: int,
    output_device: int,
    stimulus: SweepStimulus,
    *,
    cancel_event: threading.Event | None = None,
    output_directory: str | Path | None = None,
) -> tuple[np.ndarray, Path | None]:
    """Synchronous full-duplex capture: mono microphone input, stereo L/R playback."""
    import sounddevice as sd

    rate = stimulus.sample_rate
    input_info = sd.query_devices(input_device)
    output_info = sd.query_devices(output_device)
    if int(input_info.get("hostapi", -1)) != int(output_info.get("hostapi", -2)):
        raise ValueError("USB-микрофон и стереовыход должны использовать один Host API.")
    if int(output_info.get("max_output_channels", 0)) < 2:
        raise ValueError("Для Sweep необходимы два независимых выходных канала L/R.")
    sd.check_input_settings(device=input_device, samplerate=rate, channels=1, dtype="float32")
    sd.check_output_settings(device=output_device, samplerate=rate, channels=2, dtype="float32")

    recorded: list[np.ndarray] = []
    cursor = 0
    total = stimulus.audio.shape[0]
    callback_warnings: list[str] = []

    def callback(indata, outdata, frames, time_info, status):
        nonlocal cursor
        if status:
            callback_warnings.append(str(status))
        if cancel_event is not None and cancel_event.is_set():
            outdata.fill(0)
            raise sd.CallbackStop
        end = min(total, cursor + frames)
        count = end - cursor
        outdata.fill(0)
        if count > 0:
            outdata[:count, :] = stimulus.audio[cursor:end, :]
        if count < frames:
            outdata[count:, :] = 0
        recorded.append(indata[:, 0].copy())
        cursor = end
        if cursor >= total:
            raise sd.CallbackStop

    with sd.Stream(
        device=(input_device, output_device),
        samplerate=rate,
        channels=(1, 2),
        dtype="float32",
        blocksize=1024,
        callback=callback,
    ):
        while cursor < total:
            if cancel_event is not None and cancel_event.is_set():
                break
            sd.sleep(30)
    if cancel_event is not None and cancel_event.is_set():
        raise InterruptedError("Sweep остановлен пользователем.")
    if not recorded:
        raise RuntimeError("Аудиоустройство не вернуло запись Sweep.")
    signal = np.concatenate(recorded).astype(np.float32, copy=False)[:total]
    if callback_warnings:
        raise RuntimeError("Аудиопоток Sweep сообщил предупреждения: " + "; ".join(callback_warnings))
    saved_path = None
    if output_directory is not None:
        folder = Path(output_directory)
        folder.mkdir(parents=True, exist_ok=True)
        saved_path = folder / "sweep_input.wav"
        wavfile.write(saved_path, rate, signal)
    return signal, saved_path



def load_sweep_analysis(directory: str | Path) -> SweepAnalysis:
    """Reload a completed Sweep analysis from its project folder."""
    folder = Path(directory)
    metadata = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
    with np.load(folder / "sweep_analysis.npz") as archive:
        frequencies = np.asarray(archive["frequencies_hz"], dtype=float)
        magnitude = np.asarray(archive["magnitude_db"], dtype=float)
        phase = np.asarray(archive["phase_rad"], dtype=float)
        group_delay = (
            np.asarray(archive["group_delay_ms"], dtype=float)
            if "group_delay_ms" in archive else np.zeros_like(phase)
        )
        impulse = np.asarray(archive["impulse_response"], dtype=float)
        times = np.asarray(archive["impulse_time_seconds"], dtype=float)
    markers = TimingMarkers(
        first_sample=int(metadata["marker_first_sample"]),
        second_sample=int(metadata["marker_second_sample"]),
        expected_separation_samples=int(metadata["marker_expected_separation_samples"]),
        observed_separation_samples=int(metadata["marker_observed_separation_samples"]),
        drift_ppm=float(metadata["clock_drift_ppm"]),
        correlation_first=float(metadata.get("marker_correlation_first", 0.0)),
        correlation_second=float(metadata.get("marker_correlation_second", 0.0)),
    )
    return SweepAnalysis(
        frequencies_hz=frequencies,
        magnitude_db=magnitude,
        phase_rad=phase,
        group_delay_ms=group_delay,
        impulse_response=impulse,
        impulse_time_seconds=times,
        arrival_delay_ms=float(metadata["arrival_delay_ms"]),
        clock_drift_ppm=float(metadata["clock_drift_ppm"]),
        timing_markers=markers,
    )




