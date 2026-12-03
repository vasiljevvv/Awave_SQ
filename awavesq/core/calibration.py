"""Deterministic microphone calibration calculations."""
from __future__ import annotations

import numpy as np

from awavesq.domain.calibration import CalibrationCurve


def calibration_correction_at(
    calibration: CalibrationCurve, frequencies_hz: np.ndarray
) -> np.ndarray:
    """Interpolate correction in log-frequency without extrapolation."""
    frequencies = np.asarray(frequencies_hz, dtype=float)
    result = np.zeros_like(frequencies, dtype=float)
    valid = np.isfinite(frequencies) & (frequencies > 0)
    result[valid] = np.interp(
        np.log(frequencies[valid]),
        np.log(calibration.frequencies_hz),
        calibration.correction_db,
        left=0.0,
        right=0.0,
    )
    return result


def apply_calibration_to_spectrum(
    frequencies_hz: np.ndarray,
    magnitude_db: np.ndarray,
    calibration: CalibrationCurve,
) -> np.ndarray:
    """Apply microphone correction to a measured spectrum in dB."""
    frequencies = np.asarray(frequencies_hz, dtype=float)
    magnitude = np.asarray(magnitude_db, dtype=float)
    if frequencies.shape != magnitude.shape:
        raise ValueError("Частотная ось и спектр должны иметь одинаковый размер.")
    if np.any(~np.isfinite(magnitude)):
        raise ValueError("Измеренный спектр содержит NaN/Inf.")
    return magnitude + calibration_correction_at(calibration, frequencies)
