import csv
import numpy as np
from scipy.io import wavfile

from awavesq.core.mmm_analysis import analyze_mmm_samples
from awavesq.core.mmm_contracts import MmmAnalysisConfig
from awavesq.core.mmm_ports import MmmCapturedAudio
from awavesq.infrastructure.projects.mmm_repository import CsvWavMmmRepository


def test_mmm_repository_writes_stereo_capture_and_analysis_csv(tmp_path):
    sample_rate = 48000
    rng = np.random.default_rng(20261203)
    output = rng.normal(0.0, 0.1, sample_rate * 2).astype(np.float32)
    incoming = (output * 0.5).astype(np.float32)
    config = MmmAnalysisConfig(
        sample_rate_hz=sample_rate,
        segment_length_samples=4096,
        hop_length_samples=2048,
    )
    analysis = analyze_mmm_samples(incoming, output, config)
    captured = MmmCapturedAudio(
        input_samples=incoming,
        output_reference_samples=output,
        sample_rate_hz=sample_rate,
        duration_seconds=len(incoming) / sample_rate,
        input_peak=float(np.max(np.abs(incoming))),
        output_peak=float(np.max(np.abs(output))),
        input_rms=float(np.sqrt(np.mean(incoming.astype(np.float64) ** 2))),
    )

    wav_path, csv_path = CsvWavMmmRepository(tmp_path).save_mmm(
        captured, analysis, metadata={"test": True}
    )

    actual_rate, stereo = wavfile.read(wav_path)
    assert actual_rate == sample_rate
    assert stereo.shape == (len(incoming), 2)
    np.testing.assert_array_equal(stereo[:, 0], output)
    np.testing.assert_array_equal(stereo[:, 1], incoming)

    with csv_path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.reader(stream))
    assert rows[0] == [
        "Frequency_Hz", "Raw_transfer_dB",
        "Calibrated_transfer_dB", "Normalized_response_dB",
    ]
    assert len(rows) == len(analysis.frequencies_hz) + 1
    assert len(rows[1]) == 4
    metadata_path = wav_path.with_suffix(".json")
    assert metadata_path.is_file()
    metadata = __import__("json").loads(metadata_path.read_text(encoding="utf-8"))
    assert metadata["metadata"] == {"test": True}
    assert metadata["sample_rate_hz"] == sample_rate
    assert metadata["segments_averaged"] == analysis.segments_averaged


def test_mmm_repository_uses_distinct_paths_for_rapid_successive_saves(tmp_path):
    sample_rate = 48000
    output = np.random.default_rng(3).normal(0.0, 0.1, 8192).astype(np.float32)
    incoming = output * 0.5
    config = MmmAnalysisConfig(
        sample_rate_hz=sample_rate,
        segment_length_samples=4096,
        hop_length_samples=2048,
    )
    analysis = analyze_mmm_samples(incoming, output, config)
    captured = MmmCapturedAudio(
        input_samples=incoming,
        output_reference_samples=output,
        sample_rate_hz=sample_rate,
        duration_seconds=len(incoming) / sample_rate,
        input_peak=float(np.max(np.abs(incoming))),
        output_peak=float(np.max(np.abs(output))),
        input_rms=float(np.sqrt(np.mean(incoming.astype(np.float64) ** 2))),
    )
    repository = CsvWavMmmRepository(tmp_path)
    first = repository.save_mmm(captured, analysis)
    second = repository.save_mmm(captured, analysis)
    assert first[0] != second[0]
    assert first[1] != second[1]



def test_mmm_repository_rejects_mismatched_capture_channels_without_artifacts(tmp_path):
    import pytest

    sample_rate = 48000
    rng = np.random.default_rng(42)
    output = (0.1 * rng.standard_normal(8192)).astype(np.float32)
    input_samples = (0.2 * rng.standard_normal(8192)).astype(np.float32)
    incoming = input_samples[:4096]
    config = MmmAnalysisConfig(
        sample_rate_hz=sample_rate, segment_length_samples=4096,
        hop_length_samples=2048,
    )
    analysis = analyze_mmm_samples(input_samples, output, config)
    captured = MmmCapturedAudio(
        input_samples=incoming, output_reference_samples=output,
        sample_rate_hz=sample_rate, duration_seconds=len(incoming) / sample_rate,
        input_peak=0.0, output_peak=0.0, input_rms=0.0,
    )
    with pytest.raises(ValueError, match="согласованные"):
        CsvWavMmmRepository(tmp_path).save_mmm(captured, analysis)
    assert list(tmp_path.iterdir()) == []
