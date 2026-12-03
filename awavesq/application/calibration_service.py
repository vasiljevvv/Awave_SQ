"""Application use case for loading microphone calibration data."""
from __future__ import annotations

from pathlib import Path

from awavesq.application.ports import CalibrationPort
from awavesq.domain.calibration import CalibrationCurve


class CalibrationService:
    def __init__(self, port: CalibrationPort):
        self._port = port

    def load_calibration(self, path: str | Path) -> CalibrationCurve:
        return self._port.load_calibration(path)
