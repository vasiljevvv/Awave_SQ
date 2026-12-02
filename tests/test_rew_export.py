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