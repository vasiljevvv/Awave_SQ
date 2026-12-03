"""Domain contracts and policies for MMM measurements."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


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
