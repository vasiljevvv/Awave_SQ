"""Hardware-free tests for PortAudio capture failure handling."""
import pytest

from awavesq.core.mmm_contracts import MmmAnalysisConfig, MmmCaptureRequest
from awavesq.infrastructure.audio import sounddevice_mmm


class _InactiveStream:
    active = False

    def __init__(self, **kwargs):
        self.callback = kwargs["callback"]

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_capture_fails_fast_if_duplex_stream_stops_before_recording(monkeypatch):
    monkeypatch.setattr(sounddevice_mmm.sd, "query_devices", lambda device: {"hostapi": 0})
    monkeypatch.setattr(sounddevice_mmm.sd, "check_input_settings", lambda **kwargs: None)
    monkeypatch.setattr(sounddevice_mmm.sd, "check_output_settings", lambda **kwargs: None)
    monkeypatch.setattr(sounddevice_mmm.sd, "Stream", _InactiveStream)
    monkeypatch.setattr(sounddevice_mmm.sd, "sleep", lambda milliseconds: None)

    config = MmmAnalysisConfig(
        sample_rate_hz=8000,
        segment_length_samples=1024,
        hop_length_samples=512,
    )
    request = MmmCaptureRequest(
        input_device_id="0",
        output_device_id="1",
        record_samples=8000,
        averages_count=2,
        analysis_config=config,
    )
    with pytest.raises(RuntimeError, match="остановился преждевременно"):
        sounddevice_mmm.SoundDeviceMmmCaptureAdapter().capture(request)
