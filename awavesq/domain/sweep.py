"""Domain contracts for logarithmic sweep measurement.

These immutable value objects contain measurement data only; they do not
perform capture, analysis, file access or UI rendering.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class SweepStimulus:
    audio: np.ndarray
    sweep: np.ndarray
    inverse_sweep: np.ndarray
    reference_marker: np.ndarray
    sample_rate: int
    sweep_start_sample: int
    marker_start_sample: int
    marker_end_sample: int
    sweep_channel: int
    reference_channel: int = 1


@dataclass(frozen=True)
class TimingMarkers:
    first_sample: int
    second_sample: int
    expected_separation_samples: int
    observed_separation_samples: int
    drift_ppm: float
    correlation_first: float
    correlation_second: float


@dataclass(frozen=True)
class SweepAnalysis:
    frequencies_hz: np.ndarray
    magnitude_db: np.ndarray
    phase_rad: np.ndarray
    group_delay_ms: np.ndarray
    impulse_response: np.ndarray
    impulse_time_seconds: np.ndarray
    arrival_delay_ms: float
    clock_drift_ppm: float
    timing_markers: TimingMarkers

@dataclass(frozen=True)
class PhaseAlignment:
    phase_difference_deg: float
    delay_to_add_to_reference_ms: float
    residual_phase_deg: float

@dataclass(frozen=True)
class SweepSumResponse:
    frequencies_hz: np.ndarray
    magnitude_db: np.ndarray
    phase_rad: np.ndarray
    component_ids: tuple[str, ...]
