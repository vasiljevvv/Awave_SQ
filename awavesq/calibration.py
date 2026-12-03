"""Backward-compatible calibration API; calculations live in awavesq.core."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from awavesq.core.calibration import (
    apply_calibration_to_spectrum, calibration_correction_at,
)
from awavesq.domain.calibration import CalibrationCurve as DomainCalibrationCurve
from awavesq.infrastructure.calibration_files import load_calibration as _load_calibration


class CalibrationCurve(DomainCalibrationCurve):
    """Legacy value-object facade retaining the historical correction_at method."""

    def correction_at(self, frequencies_hz: np.ndarray) -> np.ndarray:
        return calibration_correction_at(self, frequencies_hz)


def load_calibration(path: str | Path) -> CalibrationCurve:
    curve = _load_calibration(path)
    return CalibrationCurve(curve.frequencies_hz, curve.correction_db, curve.source)


__all__ = [
    "CalibrationCurve", "DomainCalibrationCurve", "load_calibration",
    "calibration_correction_at", "apply_calibration_to_spectrum",
]
