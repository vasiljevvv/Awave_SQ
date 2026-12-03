"""Stable, dependency-free data contracts for MMM analysis.

These DTOs deliberately use Python scalars and tuples rather than NumPy arrays,
Qt objects, audio-device handles, or filesystem paths. Infrastructure adapters
may convert to/from efficient array representations at the boundary.
"""
from __future__ import annotations

from dataclasses import dataclass
import math


_DEFAULT_REFERENCE_BAND_HZ = (500.0, 1000.0)


def _validate_frequency_band(band: tuple[float, float], name: str) -> None:
    if len(band) != 2:
        raise ValueError(f"{name} must contain exactly two frequencies.")
    low, high = map(float, band)
    if not (math.isfinite(low) and math.isfinite(high) and 0.0 < low < high):
        raise ValueError(f"{name} must be finite, positive, and increasing.")


@dataclass(frozen=True)
class MmmAnalysisConfig:
    """Inputs defining deterministic MMM spectrum analysis.

    Frequencies are Hz, calibration corrections are dB, and sample counts are
    samples (not seconds). Defaults preserve current implementation settings.
    """

    sample_rate_hz: int = 48000
    segment_length_samples: int = 65536
    hop_length_samples: int = 4096
    reference_band_hz: tuple[float, float] = _DEFAULT_REFERENCE_BAND_HZ
    calibration_points: tuple[tuple[float, float], ...] = ()

    def __post_init__(self) -> None:
        if isinstance(self.sample_rate_hz, bool) or self.sample_rate_hz < 8000:
            raise ValueError("sample_rate_hz must be an integer of at least 8000 Hz.")
        if self.segment_length_samples < 1024:
            raise ValueError("segment_length_samples must be at least 1024.")
        if not 1 <= self.hop_length_samples <= self.segment_length_samples:
            raise ValueError("hop_length_samples must be between 1 and segment length.")
        _validate_frequency_band(self.reference_band_hz, "reference_band_hz")
        previous_frequency = 0.0
        for point in self.calibration_points:
            if len(point) != 2:
                raise ValueError("Each calibration point must contain frequency and correction.")
            frequency, correction = map(float, point)
            if not (math.isfinite(frequency) and math.isfinite(correction)):
                raise ValueError("Calibration points must contain finite values.")
            if frequency <= previous_frequency:
                raise ValueError("Calibration frequencies must be positive and strictly increasing.")
            previous_frequency = frequency


@dataclass(frozen=True)
class MmmAnalysisResult:
    """Magnitude-only MMM output, independent of capture devices and the UI.

    normalized_response_db is relative to the median calibrated response in
    normalization_band_hz; it is not absolute SPL.
    """

    frequencies_hz: tuple[float, ...]
    raw_response_db: tuple[float, ...]
    calibrated_response_db: tuple[float, ...]
    normalized_response_db: tuple[float, ...]
    segments_averaged: int
    sample_rate_hz: int
    normalization_band_hz: tuple[float, float]
    normalization_reference_level_db: float

    def __post_init__(self) -> None:
        size = len(self.frequencies_hz)
        responses = (
            self.raw_response_db,
            self.calibrated_response_db,
            self.normalized_response_db,
        )
        if size < 1 or any(len(values) != size for values in responses):
            raise ValueError("MMM frequency and response arrays must have equal non-zero lengths.")
        if any(not math.isfinite(float(value)) or float(value) <= 0 for value in self.frequencies_hz):
            raise ValueError("MMM frequencies must be finite and positive.")
        if any(float(b) <= float(a) for a, b in zip(self.frequencies_hz, self.frequencies_hz[1:])):
            raise ValueError("MMM frequencies must be strictly increasing.")
        for values in responses:
            if any(not math.isfinite(float(value)) for value in values):
                raise ValueError("MMM response values must be finite.")
        if self.segments_averaged < 1:
            raise ValueError("segments_averaged must be positive.")
        if self.sample_rate_hz < 8000:
            raise ValueError("sample_rate_hz must be at least 8000 Hz.")
        _validate_frequency_band(self.normalization_band_hz, "normalization_band_hz")
        if not math.isfinite(float(self.normalization_reference_level_db)):
            raise ValueError("normalization_reference_level_db must be finite.")


@dataclass(frozen=True)
class MmmCaptureRequest:
    """Application request passed to an audio-capture adapter.

    Device identifiers are adapter-owned opaque identifiers. The core contract
    does not enumerate devices, open streams, play signals, or write files.
    """

    input_device_id: str
    output_device_id: str
    sample_rate_hz: int
    record_samples: int
    averages_count: int = 100
    stimulus_peak_dbfs: float = -3.0

    def __post_init__(self) -> None:
        if not self.input_device_id or not self.output_device_id:
            raise ValueError("Input and output device identifiers are required.")
        if self.sample_rate_hz < 8000:
            raise ValueError("sample_rate_hz must be at least 8000 Hz.")
        if self.record_samples < self.sample_rate_hz or self.record_samples > self.sample_rate_hz * 600:
            raise ValueError("record_samples must represent between 1 and 600 seconds.")
        if not 2 <= self.averages_count <= 500:
            raise ValueError("averages_count must be between 2 and 500.")
        if not (math.isfinite(self.stimulus_peak_dbfs) and -30.0 <= self.stimulus_peak_dbfs <= -0.1):
            raise ValueError("stimulus_peak_dbfs must be between -30 and -0.1 dBFS peak.")
