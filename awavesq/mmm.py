"""Backward-compatible public MMM API."""
from __future__ import annotations
import numpy as np
from awavesq.domain.audio import OutputDevice
from awavesq.domain.calibration import CalibrationCurve
from awavesq.domain.mmm import MmmResult, reference_band_for_speaker
from awavesq.core.mmm_analysis import analyze_mmm_samples
from awavesq.core.mmm_contracts import MmmAnalysisConfig
from awavesq.core.mmm_stimulus import generate_periodic_pink_noise
from awavesq.infrastructure.audio.sounddevice_mmm import query_output_devices
from awavesq.infrastructure.audio.mmm_capture import capture_mmm

def list_output_devices() -> list[OutputDevice]:
    """Compatibility facade over infrastructure device discovery."""
    return [OutputDevice(**device) for device in query_output_devices()]

def analyze_mmm_recording(
    input_signal: np.ndarray, output_reference: np.ndarray, sample_rate: int,
    calibration: CalibrationCurve | None = None, segment_length: int = 65536,
    hop_length: int = 4096,
    reference_band_hz: tuple[float, float] = (500.0, 1000.0),
) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    """Compatibility wrapper retaining the historical four-item return value."""
    calibration_points = ()
    if calibration is not None:
        calibration_points = tuple(
            (float(frequency), float(correction))
            for frequency, correction in zip(calibration.frequencies_hz, calibration.correction_db)
        )
    config = MmmAnalysisConfig(
        sample_rate_hz=sample_rate, segment_length_samples=segment_length,
        hop_length_samples=hop_length, reference_band_hz=tuple(map(float, reference_band_hz)),
        calibration_points=calibration_points,
    )
    result = analyze_mmm_samples(input_signal, output_reference, config)
    return (
        np.asarray(result.frequencies_hz, dtype=float),
        np.asarray(result.raw_response_db, dtype=float),
        np.asarray(result.normalized_response_db, dtype=float),
        result.segments_averaged,
    )

__all__ = [
    "MmmResult", "OutputDevice", "reference_band_for_speaker", "list_output_devices",
    "generate_periodic_pink_noise", "analyze_mmm_recording", "capture_mmm",
]
