"""Backward-compatible MMM API.

Public functions remain available to the existing UI while hardware access,
numerical analysis, and file persistence live in separate modules.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import threading

import numpy as np

from .calibration import CalibrationCurve


@dataclass(frozen=True)
class OutputDevice:
    index: int
    name: str
    host_api: str
    channels: int
    default_samplerate: float


@dataclass(frozen=True)
class MmmResult:
    frequencies_hz: np.ndarray
    raw_response_db: np.ndarray
    calibrated_response_db: np.ndarray
    normalized_response_db: np.ndarray
    input_recording: np.ndarray
    output_reference: np.ndarray
    sample_rate: int
    duration_seconds: float
    segments_averaged: int
    output_peak: float
    input_peak: float
    input_rms: float
    callback_warnings: tuple[str, ...]
    normalization_band_hz: tuple[float, float] = (500.0, 1000.0)


def reference_band_for_speaker(speaker_id: str | None) -> tuple[float, float]:
    """Choose a sensible MMM shape reference band inside typical driver passbands."""
    if str(speaker_id or "").startswith("mid_"):
        return (150.0, 300.0)
    if str(speaker_id or "") == "sub":
        return (30.0, 60.0)
    return (500.0, 1000.0)


def list_output_devices() -> list[OutputDevice]:
    """Compatibility facade over infrastructure device discovery."""
    from .infrastructure.audio.sounddevice_mmm import query_output_devices

    return [OutputDevice(**device) for device in query_output_devices()]


def generate_periodic_pink_noise(
    sample_rate: int,
    duration_seconds: float = 65536 / 48000,
    level_dbfs: float = -3.0,
    seed: int = 20261202,
) -> np.ndarray:
    """Compatibility facade for the established MMM stimulus generator."""
    from .infrastructure.audio.sounddevice_mmm import generate_periodic_pink_noise as generate

    return generate(sample_rate, duration_seconds, level_dbfs, seed)


def analyze_mmm_recording(
    input_signal: np.ndarray,
    output_reference: np.ndarray,
    sample_rate: int,
    calibration: CalibrationCurve | None = None,
    segment_length: int = 65536,
    hop_length: int = 4096,
    reference_band_hz: tuple[float, float] = (500.0, 1000.0),
) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    """Compatibility wrapper retaining the historical four-item return value."""
    from .core.mmm_analysis import analyze_mmm_samples
    from .core.mmm_contracts import MmmAnalysisConfig

    calibration_points = ()
    if calibration is not None:
        calibration_points = tuple(
            (float(frequency), float(correction))
            for frequency, correction in zip(
                calibration.frequencies_hz, calibration.correction_db
            )
        )
    config = MmmAnalysisConfig(
        sample_rate_hz=sample_rate,
        segment_length_samples=segment_length,
        hop_length_samples=hop_length,
        reference_band_hz=tuple(map(float, reference_band_hz)),
        calibration_points=calibration_points,
    )
    result = analyze_mmm_samples(input_signal, output_reference, config)
    return (
        np.asarray(result.frequencies_hz, dtype=float),
        np.asarray(result.raw_response_db, dtype=float),
        np.asarray(result.normalized_response_db, dtype=float),
        result.segments_averaged,
    )


def capture_mmm(
    input_device: int,
    output_device: int,
    sample_rate: int,
    record_samples: int,
    averages_count: int = 100,
    level_dbfs: float = -3.0,
    calibration: CalibrationCurve | None = None,
    output_directory: str | Path | None = None,
    cancel_event: threading.Event | None = None,
    normalization_band_hz: tuple[float, float] = (500.0, 1000.0),
) -> tuple[MmmResult, Path, Path]:
    """Capture, analyze and persist MMM using replaceable infrastructure adapters."""
    from .core.mmm_analysis import analyze_mmm_samples
    from .core.mmm_contracts import MmmAnalysisConfig, MmmCaptureRequest
    from .infrastructure.audio.sounddevice_mmm import SoundDeviceMmmCaptureAdapter
    from .infrastructure.projects.mmm_repository import CsvWavMmmRepository

    calibration_points = ()
    if calibration is not None:
        calibration_points = tuple(
            (float(frequency), float(correction))
            for frequency, correction in zip(
                calibration.frequencies_hz, calibration.correction_db
            )
        )
    analysis_config = MmmAnalysisConfig(
        sample_rate_hz=sample_rate,
        segment_length_samples=65536,
        hop_length_samples=4096,
        reference_band_hz=tuple(map(float, normalization_band_hz)),
        calibration_points=calibration_points,
    )
    request = MmmCaptureRequest(
        input_device_id=str(input_device),
        output_device_id=str(output_device),
        record_samples=record_samples,
        averages_count=averages_count,
        stimulus_peak_dbfs=level_dbfs,
        analysis_config=analysis_config,
    )

    captured = SoundDeviceMmmCaptureAdapter(cancel_event).capture(request)
    analysis = analyze_mmm_samples(
        captured.input_samples, captured.output_reference_samples, analysis_config
    )
    if analysis.segments_averaged != averages_count:
        raise RuntimeError(
            f"Ожидалось {averages_count} усреднений, фактически получено "
            f"{analysis.segments_averaged}."
        )

    frequencies = np.asarray(analysis.frequencies_hz, dtype=float)
    raw = np.asarray(analysis.raw_response_db, dtype=float)
    calibrated = np.asarray(analysis.calibrated_response_db, dtype=float)
    normalized = np.asarray(analysis.normalized_response_db, dtype=float)
    incoming = np.asarray(captured.input_samples, dtype=np.float32)
    outgoing = np.asarray(captured.output_reference_samples, dtype=np.float32)
    result = MmmResult(
        frequencies_hz=frequencies,
        raw_response_db=raw,
        calibrated_response_db=calibrated,
        normalized_response_db=normalized,
        input_recording=incoming,
        output_reference=outgoing,
        sample_rate=sample_rate,
        duration_seconds=captured.duration_seconds,
        segments_averaged=analysis.segments_averaged,
        output_peak=captured.output_peak,
        input_peak=captured.input_peak,
        input_rms=captured.input_rms,
        callback_warnings=captured.callback_warnings,
        normalization_band_hz=tuple(map(float, normalization_band_hz)),
    )
    wav_path, csv_path = CsvWavMmmRepository(output_directory).save_mmm(
        captured, analysis, metadata={"normalization_band_hz": normalization_band_hz}
    )
    return result, wav_path, csv_path
