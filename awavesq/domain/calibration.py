"""Domain value object for microphone calibration data."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np

@dataclass(frozen=True)
class CalibrationCurve:
    frequencies_hz: np.ndarray
    correction_db: np.ndarray
    source: str

    @property
    def frequency_range(self) -> tuple[float, float]:
        return float(self.frequencies_hz[0]), float(self.frequencies_hz[-1])
