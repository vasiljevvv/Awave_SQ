"""Infrastructure adapter implementing the application measurement port."""
from awavesq.core.sweep import analyze_sweep_recording
from awavesq.domain.audio import OutputDevice
from awavesq.domain.mmm import reference_band_for_speaker
from awavesq.infrastructure.audio.input_capture import capture_input_test, list_input_devices
from awavesq.infrastructure.audio.mmm_capture import capture_mmm
from awavesq.infrastructure.audio.sounddevice_mmm import query_output_devices
from awavesq.infrastructure.audio.sweep_capture import capture_sweep
from awavesq.infrastructure.projects.sweep_repository import load_sweep_analysis, save_sweep_analysis
from awavesq.infrastructure.response_files import load_frequency_response

class AudioMeasurementAdapter:
    def capture_input_test(self, *args, **kwargs):
        return capture_input_test(*args, **kwargs)
    def list_input_devices(self, *args, **kwargs):
        return list_input_devices(*args, **kwargs)
    def capture_mmm(self, *args, **kwargs):
        return capture_mmm(*args, **kwargs)
    def list_output_devices(self, *args, **kwargs):
        return [OutputDevice(**device) for device in query_output_devices()]
    def reference_band_for_speaker(self, *args, **kwargs):
        return reference_band_for_speaker(*args, **kwargs)
    def capture_sweep(self, *args, **kwargs):
        return capture_sweep(*args, **kwargs)
    def analyze_sweep_recording(self, *args, **kwargs):
        return analyze_sweep_recording(*args, **kwargs)
    def load_sweep_analysis(self, *args, **kwargs):
        return load_sweep_analysis(*args, **kwargs)
    def load_frequency_response(self, *args, **kwargs):
        return load_frequency_response(*args, **kwargs)

    def save_sweep_analysis(self, *args, **kwargs):
        return save_sweep_analysis(*args, **kwargs)
