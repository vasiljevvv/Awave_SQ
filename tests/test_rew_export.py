import json
import zipfile
from io import BytesIO
import numpy as np
from scipy.io import wavfile
from awavesq.mmm import MmmResult
from awavesq.rew_export import export_mmm_rew

def make_result():
    sample_rate = 48000
    count = 48000
    frequencies = np.fft.rfftfreq(8192, 1 / sample_rate)
    response = np.full(frequencies.shape, -3.0)
    return MmmResult(frequencies, response, response + 1.25, response + 3.0,
        np.linspace(-0.2, 0.2, count, dtype=np.float32),
        np.linspace(-0.1, 0.1, count, dtype=np.float32),
        sample_rate, 1.0, 9, 0.1, 0.2, 0.08, ())

def test_rew_export_contains_synchronized_float_wav_and_magnitude_files(tmp_path):
    destination = export_mmm_rew(make_result(), tmp_path / "rew_package.zip",
                                 metadata={"microphone": "Test mic", "sample_rate_hz": 44100})
    with zipfile.ZipFile(destination) as archive:
        names = set(archive.namelist())
        assert "audio/recording_stereo_float32.wav" in names
        assert "audio/stimulus_output_float32.wav" in names
        assert "audio/microphone_input_float32.wav" in names
        assert "response/response_raw_20Hz-20kHz.txt" in names
        assert "response/response_calibrated_20Hz-20kHz.txt" in names
        assert "response/response_normalized_20Hz-20kHz.txt" in names
        assert "metadata.json" in names
        rate, stereo = wavfile.read(BytesIO(archive.read("audio/recording_stereo_float32.wav")))
        assert rate == 48000 and stereo.dtype == np.float32 and stereo.shape == (48000, 2)
        np.testing.assert_allclose(stereo[:, 0], make_result().output_reference)
        np.testing.assert_allclose(stereo[:, 1], make_result().input_recording)
        meta = json.loads(archive.read("metadata.json"))
        assert meta["response"]["phase_available"] is False
        assert meta["sample_rate_hz"] == 48000
        response_text = archive.read("response/response_raw_20Hz-20kHz.txt").decode()
        assert "Frequency_Hz" in response_text and "Phase" not in response_text


def test_rew_export_uses_actual_normalization_band_and_preserves_existing_file_on_error(tmp_path):
    import json
    import zipfile
    import pytest

    result = make_result()
    result = MmmResult(
        result.frequencies_hz, result.raw_response_db,
        result.calibrated_response_db, result.normalized_response_db,
        result.input_recording, result.output_reference,
        result.sample_rate, result.duration_seconds, result.segments_averaged,
        result.output_peak, result.input_peak, result.input_rms,
        result.callback_warnings, (150.0, 300.0),
    )
    destination = tmp_path / "existing.zip"
    export_mmm_rew(result, destination)
    with zipfile.ZipFile(destination) as archive:
        metadata = json.loads(archive.read("metadata.json"))
    assert "150-300 Hz" in metadata["response"]["normalized_response"]

    original = destination.read_bytes()
    with pytest.raises(TypeError):
        export_mmm_rew(result, destination, metadata={"invalid": object()})
    assert destination.read_bytes() == original
