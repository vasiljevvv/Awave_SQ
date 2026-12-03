"""Filesystem adapter for the application calibration port."""
from awavesq.infrastructure.calibration_files import load_calibration

class CalibrationFileAdapter:
    def load_calibration(self, path):
        return load_calibration(path)
