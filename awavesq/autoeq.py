"""Joint multi-band PEQ optimization with positive and negative gains."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares
from scipy.ndimage import gaussian_filter1d

from .filters import Biquad, cascade_response, design_biquad, quantize_a10d_biquad


def effective_eq_band(
    user_low_hz: float,
    user_high_hz: float,
    sample_rate: int,
    *,
    hpf_enabled: bool = False,
    hpf_frequency_hz: float = 0.0,
    lpf_enabled: bool = False,
    lpf_frequency_hz: float = 0.0,
) -> tuple[float, float]:
    """Intersect the user-selected EQ range with enabled crossover passband edges."""
    if sample_rate < 8000:
        raise ValueError("Частота дискретизации должна быть не ниже 8 кГц.")
    low_hz = float(user_low_hz)
    high_hz = min(float(user_high_hz), sample_rate / 2.0 - 1.0)
    # Restrict PEQ centers to the selected driver's crossover interval.
    # The ideal acoustic crossover magnitude is added to the EQ target in the
    # UI, so AutoEQ can follow the intended transition without trying to undo it.
    if hpf_enabled:
        low_hz = max(low_hz, float(hpf_frequency_hz))
    if lpf_enabled:
        high_hz = min(high_hz, float(lpf_frequency_hz))
    if not np.isfinite(low_hz) or not np.isfinite(high_hz) or not 0 < low_hz < high_hz < sample_rate / 2.0:
        raise ValueError(
            f"Рабочая полоса AutoEQ некорректна: {low_hz:.0f}–{high_hz:.0f} Hz."
        )
    return low_hz, high_hz


@dataclass(frozen=True)
class AutoEQSolution:
    filters: tuple[Biquad, ...]
    frequencies_hz: np.ndarray
    target_db: np.ndarray
    predicted_db: np.ndarray
    error_rms_db: float
    peak_correction_db: float
    recommended_preamp_db: float
    estimated_output_peak_dbfs: float
    success: bool
    message: str
    smoothing_fraction_octaves: int = 12


def _frequency_q_cap(frequency_hz: float) -> float:
    """Conservative bandwidth limits by frequency region."""
    frequency = float(frequency_hz)
    if frequency < 80.0:
        return 6.0
    if frequency < 200.0:
        return 5.0
    if frequency < 2000.0:
        return 4.0
    return 3.0


def _smooth_log_grid(values: np.ndarray, frequencies_hz: np.ndarray, fraction: int) -> np.ndarray:
    """Apply Gaussian 1/N-octave smoothing to a uniformly log-spaced grid."""
    if int(fraction) < 1:
        raise ValueError("Дробность октавного сглаживания должна быть положительной.")
    log_f = np.log2(np.asarray(frequencies_hz, dtype=float))
    samples_per_octave = (log_f.size - 1) / max(float(log_f[-1] - log_f[0]), 1e-12)
    sigma = samples_per_octave / (int(fraction) * 2.354820045)
    return gaussian_filter1d(
        np.asarray(values, dtype=float), sigma=max(float(sigma), 0.5), mode="nearest"
    )


def optimize_peq(
    frequencies_hz: np.ndarray,
    measured_response_db: np.ndarray,
    target_response_db: np.ndarray,
    sample_rate: int,
    max_filters: int = 31,
    min_frequency_hz: float = 20.0,
    max_frequency_hz: float = 20000.0,
    min_q: float = 0.3,
    max_q: float = 15.0,
    max_boost_db: float = 6.0,
    max_cut_db: float = 15.0,
    improvement_threshold_db: float = 0.035,
    joint_refine: bool = True,
    digital_input_peak_dbfs: float = 0.0,
    clip_margin_db: float = 1.0,
    smoothing_fraction_octaves: int = 12,
) -> AutoEQSolution:
    """Fit up to 31 RBJ peaking filters to a measured/target magnitude response.

    Boosts and cuts are both valid optimization variables. The objective uses
    the exact complex product of the full biquad cascade, converted to dB only
    after multiplication. A greedy initializer locates useful bands, followed
    by a joint least-squares refinement of all selected sections.
    """
    frequencies = np.asarray(frequencies_hz, dtype=float).reshape(-1)
    measured = np.asarray(measured_response_db, dtype=float).reshape(-1)
    target = np.asarray(target_response_db, dtype=float).reshape(-1)
    if frequencies.shape != measured.shape or frequencies.shape != target.shape or frequencies.size < 64:
        raise ValueError("Нужны три массива одинаковой длины, минимум 64 частотные точки.")
    if np.any(~np.isfinite(frequencies)) or np.any(~np.isfinite(measured)) or np.any(~np.isfinite(target)):
        raise ValueError("Измерение и целевая кривая должны содержать только конечные значения.")
    if np.any(frequencies <= 0) or np.any(np.diff(frequencies) <= 0):
        raise ValueError("Частоты должны быть положительными и строго возрастающими.")
    if frequencies[-1] > sample_rate / 2:
        raise ValueError("Измеренная частотная ось выходит за предел Nyquist.")
    if not 1 <= max_filters <= 31:
        raise ValueError("Количество PEQ должно быть от 1 до 31.")
    if not 0 < min_frequency_hz < max_frequency_hz < sample_rate / 2:
        raise ValueError("Некорректные границы частот оптимизации.")
    # A10D hardware limits: integer Hz, Gain -15…+15 dB in 0.1 dB,
    # Q 0.30…15.00 in 0.01. Clamp user settings to the device limits.
    min_q = max(0.30, float(min_q))
    max_q = min(15.0, float(max_q))
    # GD Projects tuning method: allow up to +6 dB per PEQ section.
    # The target level should be positioned first; narrow cancellation nulls
    # must not be chased with boosts. Low-frequency boosts need extra scrutiny.
    max_boost_db = min(6.0, float(max_boost_db))
    max_cut_db = min(15.0, float(max_cut_db))
    digital_input_peak_dbfs = float(digital_input_peak_dbfs)
    clip_margin_db = float(clip_margin_db)
    if not -60.0 <= digital_input_peak_dbfs <= 0.0:
        raise ValueError("Цифровой входной пик должен быть в диапазоне −60…0 dBFS.")
    if not 0.0 <= clip_margin_db <= 12.0:
        raise ValueError("Запас до клиппинга должен быть в диапазоне 0…12 дБ.")
    if not 0 < min_q < max_q <= 15:
        raise ValueError("Диапазон Q должен находиться в пределах 0,30…15,00.")
    if not 0 < max_boost_db <= 15 or not 0 < max_cut_db <= 15:
        raise ValueError("Gain A10D ограничен диапазоном ±15 дБ.")

    fit_mask = (frequencies >= min_frequency_hz) & (frequencies <= max_frequency_hz)
    fit_f = frequencies[fit_mask]
    fit_measured = measured[fit_mask]
    fit_target = target[fit_mask]
    if fit_f.size < 48:
        raise ValueError("В выбранной полосе слишком мало измерительных точек.")

    # Work on an evenly spaced logarithmic grid so that every octave has
    # approximately equal influence, independent of the source FFT spacing.
    grid_f = np.geomspace(fit_f[0], fit_f[-1], min(768, max(256, fit_f.size)))
    grid_measured_raw = np.interp(np.log(grid_f), np.log(fit_f), fit_measured)
    grid_target_raw = np.interp(np.log(grid_f), np.log(fit_f), fit_target)
    grid_measured = _smooth_log_grid(
        grid_measured_raw, grid_f, smoothing_fraction_octaves
    )
    grid_target = _smooth_log_grid(
        grid_target_raw, grid_f, smoothing_fraction_octaves
    )
    residual = grid_target - grid_measured
    log_spacing = np.gradient(np.log(grid_f))
    weights = np.sqrt(log_spacing / np.mean(log_spacing))
    sections: list[Biquad] = []
    correction = np.zeros_like(grid_f)
    q_initial = float(np.sqrt(min_q * max_q))
    lower_single = [np.log(min_frequency_hz), np.log(min_q), -max_cut_db]

    for _ in range(max_filters):
        current_error = residual - correction
        peak_index = int(np.argmax(np.abs(current_error)))
        if abs(current_error[peak_index]) < improvement_threshold_db:
            break
        center = float(grid_f[peak_index])
        candidate_q_max = min(max_q, _frequency_q_cap(center))
        upper_single = [np.log(max_frequency_hz), np.log(candidate_q_max), max_boost_db]
        initial_gain = float(np.clip(current_error[peak_index], -max_cut_db, max_boost_db))
        initial = [np.log(center), np.log(min(q_initial, candidate_q_max)), initial_gain]

        def make_one(parameters: np.ndarray) -> Biquad:
            return design_biquad(
                "peaking", sample_rate, float(np.exp(parameters[0])),
                float(np.exp(parameters[1])), float(parameters[2]),
            )

        def single_residual(parameters: np.ndarray) -> np.ndarray:
            response = cascade_response([make_one(parameters)], grid_f, sample_rate)
            section_db = 20.0 * np.log10(np.maximum(np.abs(response), 1e-12))
            # A very small penalty discourages gratuitous gain without
            # privileging cuts over boosts.
            return np.concatenate(((correction + section_db - residual) * weights,
                                   [0.008 * parameters[2]]))

        candidate = least_squares(
            single_residual, initial, bounds=(lower_single, upper_single),
            max_nfev=180, ftol=1e-7, xtol=1e-7, gtol=1e-7,
        )
        section = make_one(candidate.x)
        candidate_response = cascade_response([section], grid_f, sample_rate)
        candidate_db = 20.0 * np.log10(np.maximum(np.abs(candidate_response), 1e-12))
        old_rms = float(np.sqrt(np.mean(((correction - residual) * weights) ** 2)))
        new_rms = float(np.sqrt(np.mean(((correction + candidate_db - residual) * weights) ** 2)))
        if old_rms - new_rms < improvement_threshold_db:
            break
        sections.append(section)
        correction += candidate_db

    if sections and joint_refine:
        initial = []
        lower = []
        upper = []
        for section in sections:
            section_q_max = min(max_q, _frequency_q_cap(section.frequency_hz))
            initial.extend([
                np.log(section.frequency_hz),
                np.log(min(section.q, section_q_max)),
                section.gain_db,
            ])
            lower.extend(lower_single)
            upper.extend([
                np.log(max_frequency_hz), np.log(section_q_max), max_boost_db
            ])

        def build(parameters: np.ndarray) -> tuple[Biquad, ...]:
            return tuple(
                design_biquad(
                    "peaking", sample_rate,
                    float(np.exp(parameters[i * 3])),
                    float(np.exp(parameters[i * 3 + 1])),
                    float(parameters[i * 3 + 2]),
                )
                for i in range(len(sections))
            )

        def joint_residual(parameters: np.ndarray) -> np.ndarray:
            response = cascade_response(build(parameters), grid_f, sample_rate)
            response_db = 20.0 * np.log10(np.maximum(np.abs(response), 1e-12))
            gain_penalty = 0.008 * parameters[2::3]
            return np.concatenate(((grid_measured + response_db - grid_target) * weights,
                                   gain_penalty))

        refined = least_squares(
            joint_residual, np.asarray(initial), bounds=(np.asarray(lower), np.asarray(upper)),
            max_nfev=100, ftol=1e-6, xtol=1e-6, gtol=1e-6,
        )
        sections = list(build(refined.x))
        sections = [
            design_biquad(
                "peaking", sample_rate, section.frequency_hz,
                min(section.q, _frequency_q_cap(section.frequency_hz), max_q),
                section.gain_db,
            )
            for section in sections
        ]
        success = bool(refined.success)
        message = str(refined.message)
    else:
        success = True
        message = "Greedy PEQ fit completed; joint refinement was not requested or no filters were needed."

    # Quantize to values accepted by A10D, then calculate the prediction from
    # those exact realizable filters (not from the continuous optimizer values).
    sections = [
        quantize_a10d_biquad(section, sample_rate)
        for section in sections if abs(section.gain_db) >= 0.03
    ]
    full_response = cascade_response(sections, frequencies, sample_rate)
    correction_db = 20.0 * np.log10(np.maximum(np.abs(full_response), 1e-12))
    predicted = measured + correction_db
    final_error = predicted[fit_mask] - target[fit_mask]
    rms = float(np.sqrt(np.mean(final_error ** 2)))

    # Estimate cascade peak on a dense logarithmic grid across the complete
    # digital band, not on the comparatively sparse measurement bins. A narrow
    # PEQ resonance can otherwise sit between MMM/REW points and be missed,
    # causing an unsafe preamp recommendation.
    headroom_grid = np.unique(np.concatenate((
        np.array([0.0]),
        np.geomspace(max(1.0, min_frequency_hz / 4.0), sample_rate / 2.0, 32768),
    )))
    headroom_response = cascade_response(sections, headroom_grid, sample_rate)
    headroom_db = 20.0 * np.log10(np.maximum(np.abs(headroom_response), 1e-12))
    peak_correction = float(np.max(headroom_db))
    # Conservative peak bound: input peak + maximum cascade gain + preamp
    # must remain below -clip_margin_db. Programme crest factor is not
    # inferable from a magnitude-response measurement, so 0 dBFS is default.
    estimated_output_peak = digital_input_peak_dbfs + peak_correction
    recommended_preamp = min(0.0, -clip_margin_db - estimated_output_peak)
    return AutoEQSolution(
        filters=tuple(sections),
        frequencies_hz=frequencies.copy(),
        target_db=target.copy(),
        predicted_db=predicted,
        error_rms_db=rms,
        peak_correction_db=peak_correction,
        recommended_preamp_db=recommended_preamp,
        estimated_output_peak_dbfs=estimated_output_peak + recommended_preamp,
        success=success,
        message=message,
        smoothing_fraction_octaves=int(smoothing_fraction_octaves),
    )
