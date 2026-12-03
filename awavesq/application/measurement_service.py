"""UI-independent application service for measurement workflows."""
from __future__ import annotations

from awavesq.application.ports import MeasurementPort


class MeasurementService:
    """Use-case boundary over injected audio and measurement adapters."""

    def __init__(self, port: MeasurementPort):
        self._port = port

    def capture_input_test(self, *args, **kwargs):
        return self._port.capture_input_test(*args, **kwargs)

    def list_input_devices(self, *args, **kwargs):
        return self._port.list_input_devices(*args, **kwargs)

    def capture_mmm(self, *args, **kwargs):
        return self._port.capture_mmm(*args, **kwargs)

    def list_output_devices(self, *args, **kwargs):
        return self._port.list_output_devices(*args, **kwargs)

    def reference_band_for_speaker(self, *args, **kwargs):
        return self._port.reference_band_for_speaker(*args, **kwargs)

    def capture_sweep(self, *args, **kwargs):
        return self._port.capture_sweep(*args, **kwargs)

    def analyze_sweep_recording(self, *args, **kwargs):
        return self._port.analyze_sweep_recording(*args, **kwargs)

    def load_sweep_analysis(self, *args, **kwargs):
        return self._port.load_sweep_analysis(*args, **kwargs)

    def load_frequency_response(self, *args, **kwargs):
        return self._port.load_frequency_response(*args, **kwargs)

    def save_sweep_analysis(self, *args, **kwargs):
        return self._port.save_sweep_analysis(*args, **kwargs)
