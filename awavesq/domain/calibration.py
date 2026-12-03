"""Domain value object for microphone calibration data."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class CalibrationCurve:
    frequencies_hz: np.ndarray
    correction_db: np.ndarray
    source: str

    def __post_init__(self) -> None:
        frequencies = np.array(self.frequencies_hz, dtype=float, copy=True)
        correction = np.array(self.correction_db, dtype=float, copy=True)
        if (
            frequencies.ndim != 1 or correction.shape != frequencies.shape
            or frequencies.size < 3
        ):
            raise ValueError("Калибровочная кривая должна содержать не менее трёх согласованных точек.")
        if (
            np.any(~np.isfinite(frequencies)) or np.any(~np.isfinite(correction))
            or np.any(frequencies <= 0) or np.any(np.diff(frequencies) <= 0)
        ):
            raise ValueError("Частоты калибровки должны быть конечными, положительными и строго возрастающими.")
        if not isinstance(self.source, str):
            raise TypeError("Источник калибровки должен быть строкой.")
        frequencies.setflags(write=False)
        correction.setflags(write=False)
        object.__setattr__(self, "frequencies_hz", frequencies)
        object.__setattr__(self, "correction_db", correction)

    @property
    def frequency_range(self) -> tuple[float, float]:
        return float(self.frequencies_hz[0]), float(self.frequencies_hz[-1])
