import pytest

from awavesq.core.mmm_contracts import (
    MmmAnalysisConfig,
    MmmAnalysisResult,
    MmmCaptureRequest,
)


def test_analysis_config_preserves_current_mmm_defaults():
    config = MmmAnalysisConfig()
    assert config.sample_rate_hz == 48000
    assert config.segment_length_samples == 65536
    assert config.hop_length_samples == 4096
    assert config.reference_band_hz == (500.0, 1000.0)


def test_analysis_config_accepts_explicit_calibration_points():
    config = MmmAnalysisConfig(
        sample_rate_hz=96000,
        reference_band_hz=(150.0, 300.0),
        calibration_points=((20.0, -1.0), (1000.0, 0.5), (20000.0, 1.0)),
    )
    assert config.sample_rate_hz == 96000
    assert len(config.calibration_points) == 3


@pytest.mark.parametrize(
    "kwargs",
    [
        {"sample_rate_hz": 7999},
        {"sample_rate_hz": 48000.5},
        {"segment_length_samples": 1000},
        {"hop_length_samples": 0},
        {"hop_length_samples": 65537},
        {"reference_band_hz": (1000.0, 500.0)},
        {"reference_band_hz": (float("nan"), 1000.0)},
        {"calibration_points": ((1000.0, 0.0), (500.0, 1.0))},
        {"calibration_points": ((1000.0, 0.0),)},
        {"calibration_points": ((1000.0, float("inf")),)},
    ],
)
def test_analysis_config_rejects_invalid_values(kwargs):
    with pytest.raises(ValueError):
        MmmAnalysisConfig(**kwargs)


def test_analysis_result_requires_aligned_finite_arrays():
    result = MmmAnalysisResult(
        frequencies_hz=(100.0, 200.0, 300.0),
        raw_response_db=(-2.0, -1.0, 0.0),
        calibrated_response_db=(-1.5, -0.5, 0.5),
        normalized_response_db=(-1.0, 0.0, 1.0),
        segments_averaged=2,
        sample_rate_hz=48000,
        normalization_band_hz=(150.0, 300.0),
        normalization_reference_level_db=-0.5,
    )
    assert result.segments_averaged == 2
    assert result.normalization_reference_level_db == -0.5


def test_analysis_result_rejects_nonfinite_and_misaligned_data():
    common = dict(
        frequencies_hz=(100.0, 200.0),
        raw_response_db=(-1.0, 0.0),
        calibrated_response_db=(-1.0, 0.0),
        normalized_response_db=(-1.0, 0.0),
        segments_averaged=2,
        sample_rate_hz=48000,
        normalization_band_hz=(100.0, 200.0),
        normalization_reference_level_db=0.0,
    )
    with pytest.raises(ValueError):
        MmmAnalysisResult(**{**common, "normalized_response_db": (0.0,)})
    with pytest.raises(ValueError):
        MmmAnalysisResult(**{**common, "raw_response_db": (float("nan"), 0.0)})
    with pytest.raises(ValueError):
        MmmAnalysisResult(**{**common, "frequencies_hz": (100.0, 30000.0)})


@pytest.mark.parametrize(
    "kwargs",
    [
        {"input_device_id": "", "output_device_id": "out"},
        {"record_samples": 100},
        {"averages_count": 1},
        {"averages_count": 100, "record_samples": 100000},
        {"stimulus_peak_dbfs": -40.0},
        {"stimulus_peak_dbfs": float("nan")},
    ],
)
def test_capture_request_rejects_invalid_values(kwargs):
    values = dict(
        input_device_id="mic-1",
        output_device_id="out-1",
        record_samples=1440000,
    )
    values.update(kwargs)
    with pytest.raises(ValueError):
        MmmCaptureRequest(**values)


def test_capture_request_accepts_device_agnostic_identifiers():
    request = MmmCaptureRequest("mic:usb", "out:usb", 1440000)
    assert request.analysis_config.sample_rate_hz == 48000
    assert request.averages_count == 100
    assert request.stimulus_peak_dbfs == -3.0


def test_capture_request_rejects_invalid_sample_rate_in_analysis_config():
    with pytest.raises(ValueError):
        MmmCaptureRequest(
            "mic",
            "output",
            1440000,
            analysis_config=MmmAnalysisConfig(sample_rate_hz=4000),
        )
