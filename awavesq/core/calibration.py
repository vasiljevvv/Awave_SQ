"""Deterministic microphone calibration calculations."""
from __future__ import annotations
import numpy as np
from awavesq.domain.calibration import CalibrationCurve

def calibration_correction_at(calibration: CalibrationCurve, frequencies_hz: np.ndarray) -> np.ndarray:
    """Interpolate correction in log-frequency without extrapolation."""
    return calibration.correction_at(frequencies_hz)

def apply_calibration_to_spectrum(frequencies_hz: np.ndarray, magnitude_db: np.ndarray, calibration: CalibrationCurve) -> np.ndarray:
    """Apply microphone correction to a measured spectrum in dB."""
    frequencies = np.asarray(frequencies_hz, dtype=float)
    magnitude = np.asarray(magnitude_db, dtype=float)
    if frequencies.shape != magnitude.shape:
        raise ValueError("Частотная ось и спектр должны иметь одинаковый размер.")
    return magnitude + calibration_correction_at(calibration, frequencies)
