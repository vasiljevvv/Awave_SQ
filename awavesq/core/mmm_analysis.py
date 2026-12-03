"""Deterministic, hardware-independent MMM spectrum analysis.

This module contains only the numerical analysis stage. It does not discover
or open audio devices, create files, schedule workers, or import UI modules.
"""
from __future__ import annotations

import numpy as np

from .mmm_contracts import MmmAnalysisConfig, MmmAnalysisResult


def _calibration_correction(
    frequencies_hz: np.ndarray,
    points: tuple[tuple[float, float], ...],
) -> np.ndarray:
    """Interpolate calibration in log-frequency; never extrapolate."""
    correction = np.zeros_like(frequencies_hz, dtype=np.float64)
    if not points:
        return correction
    calibration_frequencies = np.asarray([point[0] for point in points], dtype=np.float64)
    calibration_db = np.asarray([point[1] for point in points], dtype=np.float64)
    valid = frequencies_hz > 0
    correction[valid] = np.interp(
        np.log(frequencies_hz[valid]),
        np.log(calibration_frequencies),
        calibration_db,
        left=0.0,
        right=0.0,
    )
    return correction


def analyze_mmm_samples(
    input_signal: np.ndarray,
    output_reference: np.ndarray,
    config: MmmAnalysisConfig,
) -> MmmAnalysisResult:
    """Calculate magnitude-only MMM response from paired sample buffers.

    The implementation intentionally preserves the existing production
    algorithm: rectangular windows, power-spectrum ratio, 1/48-octave
    logarithmic bands, nearest-bin fallback for empty bands, 1e-12 output
    energy gate, and median normalization after calibration.
    """
    incoming = np.asarray(input_signal, dtype=np.float64).reshape(-1)
    outgoing = np.asarray(output_reference, dtype=np.float64).reshape(-1)
    sample_rate = config.sample_rate_hz
    segment_length = config.segment_length_samples
    hop_length = config.hop_length_samples

    if incoming.size != outgoing.size:
        raise ValueError("Входная запись и опорный сигнал имеют разную длину.")
    if incoming.size < segment_length:
        raise ValueError("Запись слишком короткая для спектрального анализа.")
    if not (np.all(np.isfinite(incoming)) and np.all(np.isfinite(outgoing))):
        raise ValueError("Запись содержит NaN или бесконечные значения; измерение недействительно.")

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
        raise ValueError("Недостаточно пригодных спектральных сегментов для MMM.")
    input_power /= segments
    output_power /= segments
    fft_frequencies = np.fft.rfftfreq(segment_length, 1.0 / sample_rate)

    centers = 1000.0 * (2.0 ** (np.arange(-300, 240, dtype=float) / 48.0))
    centers = centers[
        (centers >= max(20.0, fft_frequencies[1]))
        & (centers <= min(20000.0, sample_rate / 2.0))
    ]
    band_input = np.empty(centers.size, dtype=float)
    band_output = np.empty(centers.size, dtype=float)
    half_ratio = 2.0 ** (1.0 / 96.0)
    for index, center in enumerate(centers):
        mask = (
            (fft_frequencies >= center / half_ratio)
            & (fft_frequencies < center * half_ratio)
        )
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
        raise ValueError("Недостаточная энергия тестового сигнала для расчёта АЧХ.")
    response[~finite] = np.interp(
        centers[~finite], centers[finite], response[finite]
    )

    calibrated = response + _calibration_correction(
        centers, config.calibration_points
    )
    reference_low, reference_high = map(float, config.reference_band_hz)
    reference_mask = (
        (centers >= reference_low) & (centers <= reference_high)
    )
    if np.count_nonzero(reference_mask) < 3:
        raise ValueError(
            f"В опорной полосе {reference_low:.0f}–{reference_high:.0f} Hz "
            "недостаточно точек для нормировки MMM."
        )
    reference_level = float(np.median(calibrated[reference_mask]))
    normalized = calibrated - reference_level

    return MmmAnalysisResult(
        frequencies_hz=tuple(float(value) for value in centers),
        raw_response_db=tuple(float(value) for value in response),
        calibrated_response_db=tuple(float(value) for value in calibrated),
        normalized_response_db=tuple(float(value) for value in normalized),
        segments_averaged=segments,
        sample_rate_hz=sample_rate,
        normalization_band_hz=tuple(config.reference_band_hz),
        normalization_reference_level_db=reference_level,
    )
