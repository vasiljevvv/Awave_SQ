"""Application service boundary for audio capture and measurement repositories.

No Qt or Matplotlib dependency is permitted here. UI workers call this service;
hardware and file adapters remain behind the application-facing API.
"""
from awavesq.audio import capture_input_test, list_input_devices
from awavesq.mmm import capture_mmm, list_output_devices, reference_band_for_speaker
from awavesq.core.sweep import analyze_sweep_recording
from awavesq.infrastructure.audio.sweep_capture import capture_sweep
from awavesq.infrastructure.projects.sweep_repository import load_sweep_analysis
from awavesq.infrastructure.response_files import load_frequency_response


class MeasurementService:
    @staticmethod
    def capture_input_test(*args, **kwargs):
        return capture_input_test(*args, **kwargs)

    @staticmethod
    def list_input_devices(*args, **kwargs):
        return list_input_devices(*args, **kwargs)

    @staticmethod
    def capture_mmm(*args, **kwargs):
        return capture_mmm(*args, **kwargs)

    @staticmethod
    def list_output_devices(*args, **kwargs):
        return list_output_devices(*args, **kwargs)

    @staticmethod
    def reference_band_for_speaker(*args, **kwargs):
        return reference_band_for_speaker(*args, **kwargs)

    @staticmethod
    def capture_sweep(*args, **kwargs):
        return capture_sweep(*args, **kwargs)

    @staticmethod
    def analyze_sweep_recording(*args, **kwargs):
        return analyze_sweep_recording(*args, **kwargs)

    @staticmethod
    def load_frequency_response(*args, **kwargs):
        return load_frequency_response(*args, **kwargs)

    @staticmethod
    def load_sweep_analysis(*args, **kwargs):
        return load_sweep_analysis(*args, **kwargs)


measurement_service = MeasurementService()
