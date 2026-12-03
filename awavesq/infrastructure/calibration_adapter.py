"""Filesystem adapter for the application calibration port."""
from pathlib import Path

from awavesq.domain.calibration import CalibrationCurve
from awavesq.infrastructure.calibration_files import load_calibration


class CalibrationFileAdapter:
    def load_calibration(self, path: str | Path) -> CalibrationCurve:
        return load_calibration(path)
