"""Application use case for loading microphone calibration data."""
from __future__ import annotations
from awavesq.application.ports import CalibrationPort

class CalibrationService:
    def __init__(self, port: CalibrationPort):
        self._port = port

    def load_calibration(self, path):
        return self._port.load_calibration(path)
