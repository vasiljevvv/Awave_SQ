"""Tests for the isolated PortAudio input-capture adapter."""
import numpy as np
import pytest

from awavesq.audio import CaptureReport, InputDevice, capture_input_test, list_input_devices


def test_legacy_audio_models_are_domain_contracts():
    from awavesq.domain.audio import CaptureReport as DomainCaptureReport
    from awavesq.domain.audio import InputDevice as DomainInputDevice
    assert CaptureReport is DomainCaptureReport
    assert InputDevice is DomainInputDevice


def test_input_device_discovery_maps_portaudio_metadata(monkeypatch):
    import awavesq.infrastructure.audio.input_capture as module
    monkeypatch.setattr(module.sd, "query_devices", lambda: [
        {"name": "Output only", "max_input_channels": 0, "hostapi": 0},
        {"name": "USB Mic", "max_input_channels": 2, "hostapi": 1, "default_samplerate": 96000},
    ])
    monkeypatch.setattr(module.sd, "query_hostapis", lambda: [{"name": "MME"}, {"name": "WASAPI"}])
    assert list_input_devices() == [InputDevice(1, "USB Mic", "WASAPI", 2, 96000.0)]


def test_capture_input_test_writes_pcm_wav_and_reports_levels(tmp_path, monkeypatch):
    import wave
    import awavesq.infrastructure.audio.input_capture as module
    signal = np.array([[0.5], [-0.5], [0.25], [-0.25]], dtype=np.float32)
    monkeypatch.setattr(module.sd, "check_input_settings", lambda **kwargs: None)
    monkeypatch.setattr(module.sd, "rec", lambda *args, **kwargs: signal)
    target = tmp_path / "diag" / "input.wav"
    report = capture_input_test(1, 48000, 1, 4 / 48000, target)
    assert isinstance(report, CaptureReport)
    assert report.frames == 4
    assert report.channels == 1
    assert report.clipped is False
    assert report.peak_dbfs == pytest.approx(20 * np.log10(0.5))
    with wave.open(str(target), "rb") as wav:
        assert wav.getnchannels() == 1
        assert wav.getframerate() == 48000
        assert wav.getnframes() == 4


def test_capture_input_test_rejects_invalid_duration(tmp_path):
    with pytest.raises(ValueError):
        capture_input_test(0, 48000, 1, 0, tmp_path / "invalid.wav")
