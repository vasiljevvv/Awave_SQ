"""Regression parity checks against the pre-extraction MMM algorithm.

The reference implementation below intentionally mirrors the algorithm that
was present on release/0.9.2-car-model before extraction into core.
"""
import numpy as np
import pytest

from awavesq.calibration import CalibrationCurve
from awavesq.core.mmm_analysis import analyze_mmm_samples
from awavesq.core.mmm_contracts import MmmAnalysisConfig


def _legacy_reference(input_signal, output_reference, sample_rate, calibration=None,
                      segment_length=65536, hop_length=4096,
                      reference_band_hz=(500.0, 1000.0)):
    incoming = np.asarray(input_signal, dtype=np.float64).reshape(-1)
    outgoing = np.asarray(output_reference, dtype=np.float64).reshape(-1)
    if sample_rate < 8000:
        raise ValueError("sample rate")
    if incoming.size != outgoing.size:
        raise ValueError("length")
    if incoming.size < segment_length:
        raise ValueError("short")
    if not (np.all(np.isfinite(incoming)) and np.all(np.isfinite(outgoing))):
        raise ValueError("nonfinite")
    if segment_length < 1024 or hop_length < 1 or hop_length > segment_length:
        raise ValueError("segments")

    window = np.ones(segment_length, dtype=np.float64)
    scale = float(segment_length ** 2)
    input_power = None
    output_power = None
    segments = 0
    for start in range(0, incoming.size - segment_length + 1, hop_length):
        x = incoming[start:start + segment_length]
        y = outgoing[start:start + segment_length]
        if not (np.all(np.isfinite(x)) and np.all(np.isfinite(y))):
            continue
        px = np.abs(np.fft.rfft(x * window)) ** 2 / scale
        py = np.abs(np.fft.rfft(y * window)) ** 2 / scale
        input_power = px if input_power is None else input_power + px
        output_power = py if output_power is None else output_power + py
        segments += 1
    if segments < 2 or input_power is None or output_power is None:
        raise ValueError("segments")
    input_power /= segments
    output_power /= segments
    fft_frequencies = np.fft.rfftfreq(segment_length, 1.0 / sample_rate)

    centers = 1000.0 * (2.0 ** (np.arange(-300, 240, dtype=float) / 48.0))
    centers = centers[(centers >= max(20.0, fft_frequencies[1])) &
                      (centers <= min(20000.0, sample_rate / 2.0))]
    band_input = np.empty(centers.size, dtype=float)
    band_output = np.empty(centers.size, dtype=float)
    half_ratio = 2.0 ** (1.0 / 96.0)
    for index, center in enumerate(centers):
        mask = (fft_frequencies >= center / half_ratio) & (fft_frequencies < center * half_ratio)
        if np.any(mask):
            band_input[index] = float(np.mean(input_power[mask]))
            band_output[index] = float(np.mean(output_power[mask]))
        else:
            nearest = int(np.argmin(np.abs(fft_frequencies - center)))
            band_input[index] = input_power[nearest]
            band_output[index] = output_power[nearest]

    valid = band_output > np.max(band_output) * 1e-12
    response = np.full_like(centers, np.nan, dtype=float)
    response[valid] = 10.0 * np.log10(
        np.maximum(band_input[valid], 1e-30) / band_output[valid]
    )
    finite = np.isfinite(response)
    if np.count_nonzero(finite) < 10:
        raise ValueError("energy")
    response[~finite] = np.interp(centers[~finite], centers[finite], response[finite])
    calibrated = response.copy()
    if calibration is not None:
        calibrated += calibration.correction_at(centers)
    low, high = map(float, reference_band_hz)
    mask = (centers >= low) & (centers <= high)
    if np.count_nonzero(mask) < 3:
        raise ValueError("reference band")
    normalized = calibrated - float(np.median(calibrated[mask]))
    return centers, response, calibrated, normalized, segments


@pytest.mark.parametrize(
    "sample_rate,segment_length,hop_length,gain",
    [
        (48000, 4096, 2048, 0.5),
        (48000, 8192, 4096, 1.25),
        (44100, 4096, 1024, 0.8),
    ],
)
def test_extracted_mmm_matches_pre_extraction_algorithm(
    sample_rate, segment_length, hop_length, gain
):
    rng = np.random.default_rng(20261203 + segment_length)
    output = rng.normal(0.0, 0.1, sample_rate * 2)
    incoming = output * gain
    calibration = CalibrationCurve(
        frequencies_hz=np.asarray([30.0, 100.0, 1000.0, 10000.0, 20000.0]),
        correction_db=np.asarray([-1.0, 0.5, 1.5, 2.0, 1.0]),
        source="synthetic-parity",
    )
    band = (500.0, 1000.0)
    expected = _legacy_reference(
        incoming, output, sample_rate, calibration,
        segment_length, hop_length, band,
    )
    actual = analyze_mmm_samples(
        incoming,
        output,
        MmmAnalysisConfig(
            sample_rate_hz=sample_rate,
            segment_length_samples=segment_length,
            hop_length_samples=hop_length,
            reference_band_hz=band,
            calibration_points=tuple(zip(
                calibration.frequencies_hz.tolist(),
                calibration.correction_db.tolist(),
            )),
        ),
    )
    np.testing.assert_array_equal(actual.frequencies_hz, expected[0])
    np.testing.assert_allclose(actual.raw_response_db, expected[1], rtol=0, atol=1e-12)
    np.testing.assert_allclose(actual.calibrated_response_db, expected[2], rtol=0, atol=1e-12)
    np.testing.assert_allclose(actual.normalized_response_db, expected[3], rtol=0, atol=1e-12)
    assert actual.segments_averaged == expected[4]
