import numpy as np
import pytest

from awavesq.core.mmm_analysis import analyze_mmm_samples
from awavesq.core.mmm_contracts import MmmAnalysisConfig
from awavesq.mmm import analyze_mmm_recording
from awavesq.calibration import CalibrationCurve


def _signals(sample_rate=48000, seconds=4, gain=0.5):
    rng = np.random.default_rng(1407)
    output = rng.normal(0.0, 0.1, sample_rate * seconds)
    return output * gain, output


def test_extracted_engine_recovers_flat_gain_and_normalizes():
    incoming, outgoing = _signals(gain=10 ** (-6.0 / 20.0))
    result = analyze_mmm_samples(incoming, outgoing, MmmAnalysisConfig(
        segment_length_samples=4096,
        hop_length_samples=2048,
    ))
    band = (np.asarray(result.frequencies_hz) >= 500) & (np.asarray(result.frequencies_hz) <= 1000)
    assert result.segments_averaged >= 2
    assert abs(np.median(np.asarray(result.raw_response_db)[band]) + 6.0) < 0.15
    assert abs(np.median(np.asarray(result.normalized_response_db)[band])) < 1e-9
    assert result.normalization_reference_level_db == pytest.approx(-6.0, abs=0.15)


def test_extracted_engine_preserves_1_48_octave_spacing():
    incoming, outgoing = _signals(seconds=2, gain=0.7)
    result = analyze_mmm_samples(incoming, outgoing, MmmAnalysisConfig(
        segment_length_samples=4096,
        hop_length_samples=2048,
    ))
    frequencies = np.asarray(result.frequencies_hz)
    np.testing.assert_allclose(frequencies[1:] / frequencies[:-1], 2 ** (1 / 48), rtol=1e-10, atol=1e-10)


def test_extracted_engine_applies_log_frequency_calibration_without_extrapolation():
    incoming, outgoing = _signals(seconds=3)
    points = ((100.0, 1.0), (1000.0, 3.0), (10000.0, 5.0))
    result = analyze_mmm_samples(incoming, outgoing, MmmAnalysisConfig(
        segment_length_samples=4096,
        hop_length_samples=2048,
        calibration_points=points,
    ))
    frequencies = np.asarray(result.frequencies_hz)
    raw = np.asarray(result.raw_response_db)
    calibrated = np.asarray(result.calibrated_response_db)
    correction = calibrated - raw
    assert correction[frequencies < 100.0].tolist() == pytest.approx([0.0] * np.count_nonzero(frequencies < 100.0))
    assert correction[frequencies > 10000.0].tolist() == pytest.approx([0.0] * np.count_nonzero(frequencies > 10000.0))
    assert np.all(np.diff(correction[(frequencies >= 100.0) & (frequencies <= 10000.0)]) >= -1e-12)


def test_extracted_engine_rejects_mismatched_and_nonfinite_buffers():
    incoming, outgoing = _signals(seconds=2)
    config = MmmAnalysisConfig(segment_length_samples=4096, hop_length_samples=2048)
    with pytest.raises(ValueError, match="разную длину"):
        analyze_mmm_samples(incoming[:-1], outgoing, config)
    incoming[100] = np.nan
    with pytest.raises(ValueError, match="NaN"):
        analyze_mmm_samples(incoming, outgoing, config)


def test_legacy_analysis_api_delegates_and_preserves_return_shape():
    incoming, outgoing = _signals(seconds=4)
    legacy = analyze_mmm_recording(
        incoming, outgoing, 48000, segment_length=4096, hop_length=2048
    )
    extracted = analyze_mmm_samples(incoming, outgoing, MmmAnalysisConfig(
        segment_length_samples=4096,
        hop_length_samples=2048,
    ))
    assert len(legacy) == 4
    np.testing.assert_array_equal(legacy[0], np.asarray(extracted.frequencies_hz))
    np.testing.assert_allclose(legacy[1], extracted.raw_response_db)
    np.testing.assert_allclose(legacy[2], extracted.normalized_response_db)
    assert legacy[3] == extracted.segments_averaged


def test_legacy_calibration_argument_remains_compatible():
    incoming, outgoing = _signals(seconds=3)
    calibration = CalibrationCurve(
        frequencies_hz=np.asarray([100.0, 1000.0, 10000.0]),
        correction_db=np.asarray([1.0, 2.0, 3.0]),
        source="synthetic",
    )
    _, raw, normalized, _ = analyze_mmm_recording(
        incoming, outgoing, 48000, calibration,
        segment_length=4096, hop_length=2048,
    )
    assert np.isfinite(raw).all()
    assert np.isfinite(normalized).all()

def test_extracted_engine_rejects_silence_and_insufficient_recording():
    config = MmmAnalysisConfig(segment_length_samples=4096, hop_length_samples=2048)
    zeros = np.zeros(8192, dtype=float)
    with pytest.raises(ValueError, match="Недостаточная энергия"):
        analyze_mmm_samples(zeros, zeros, config)
    with pytest.raises(ValueError, match="слишком короткая"):
        analyze_mmm_samples(np.ones(4095), np.ones(4095), config)


def test_extracted_engine_preserves_requested_segment_count():
    incoming, outgoing = _signals(seconds=2)
    result = analyze_mmm_samples(incoming, outgoing, MmmAnalysisConfig(
        segment_length_samples=4096,
        hop_length_samples=2048,
    ))
    expected = 1 + (len(incoming) - 4096) // 2048
    assert result.segments_averaged == expected
