"""Compatibility facade for the layered microphone-calibration implementation."""
from awavesq.core.calibration import apply_calibration_to_spectrum, calibration_correction_at
from awavesq.domain.calibration import CalibrationCurve
from awavesq.infrastructure.calibration_files import load_calibration

__all__ = [
    "CalibrationCurve", "load_calibration", "calibration_correction_at",
    "apply_calibration_to_spectrum",
]
