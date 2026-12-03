"""Independent post-EQ response validation and measured-response correction."""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
from scipy.ndimage import gaussian_filter1d

from .autoeq import AutoEQSolution, optimize_peq


@dataclass(frozen=True)
class ValidationReport:
    frequencies_hz: np.ndarray
    measured_smoothed_db: np.ndarray
    target_db: np.ndarray
    residual_db: np.ndarray
    bands: tuple[dict, ...]
    passed: bool
    smoothing: str = "1/12 octave"


def smooth_fractional_octave(
    frequencies_hz: np.ndarray, response_db: np.ndarray, fraction: int = 12
) -> np.ndarray:
    """Gaussian smoothing with an approximately 1/fraction-octave FWHM."""
    f = np.asarray(frequencies_hz, dtype=float)
    y = np.asarray(response_db, dtype=float)
    if f.ndim != 1 or y.shape != f.shape or f.size < 16:
        raise ValueError("Для сглаживания нужны два согласованных массива минимум из 16 точек.")
    if np.any(~np.isfinite(f)) or np.any(~np.isfinite(y)) or np.any(f <= 0) or np.any(np.diff(f) <= 0):
        raise ValueError("Частоты должны быть положительными, конечными и строго возрастающими.")
    if fraction < 1:
        raise ValueError("Дробность октавного сглаживания должна быть положительной.")
    grid = np.geomspace(float(f[0]), float(f[-1]), max(512, f.size))
    log_grid = np.log2(grid)
    values = np.interp(log_grid, np.log2(f), y)
    samples_per_octave = (grid.size - 1) / max(log_grid[-1] - log_grid[0], 1e-12)
    sigma = samples_per_octave / (fraction * 2.354820045)
    smoothed = gaussian_filter1d(values, sigma=max(sigma, 0.5), mode="nearest")
    return np.interp(np.log2(f), log_grid, smoothed)


def compare_post_eq_response(
    frequencies_hz: np.ndarray,
    measured_db: np.ndarray,
    target_frequencies_hz: np.ndarray,
    target_db: np.ndarray,
    *,
    active_band_hz: tuple[float, float] = (20.0, 20000.0),
    reference_band_hz: tuple[float, float] = (500.0, 1000.0),
    tolerances_db: tuple[float, float, float] = (1.5, 1.0, 1.5),
) -> ValidationReport:
    """Compare an independent physical measurement with the locked target."""
    f = np.asarray(frequencies_hz, dtype=float)
    measured = np.asarray(measured_db, dtype=float)
    tf = np.asarray(target_frequencies_hz, dtype=float)
    target = np.asarray(target_db, dtype=float)
    if f.ndim != 1 or measured.shape != f.shape or f.size < 64:
        raise ValueError("Контрольное измерение должно содержать минимум 64 согласованные точки.")
    if tf.ndim != 1 or target.shape != tf.shape or tf.size < 2:
        raise ValueError("Целевая кривая имеет некорректный формат.")
    if np.any(~np.isfinite(f)) or np.any(~np.isfinite(measured)) or np.any(f <= 0) or np.any(np.diff(f) <= 0):
        raise ValueError("Контрольное измерение содержит некорректные частоты или уровни.")
    if np.any(~np.isfinite(tf)) or np.any(~np.isfinite(target)) or np.any(tf <= 0) or np.any(np.diff(tf) <= 0):
        raise ValueError("Целевая кривая содержит некорректные частоты или уровни.")
    low, high = map(float, active_band_hz)
    if not 0 < low < high:
        raise ValueError("Некорректные границы рабочей полосы.")
    if f[0] > low * 1.05 or f[-1] < high * 0.95:
        raise ValueError("Контрольное измерение не покрывает всю активную полосу динамика.")
    if tf[0] > low or tf[-1] < high:
        raise ValueError("Зафиксированная цель не покрывает активную полосу.")
    ref_low, ref_high = map(float, reference_band_hz)
    measured_ref = (f >= ref_low) & (f <= ref_high)
    target_ref = (tf >= ref_low) & (tf <= ref_high)
    if np.count_nonzero(measured_ref) < 5 or np.count_nonzero(target_ref) < 5:
        raise ValueError("Измерение и цель должны покрывать фиксированную опорную полосу динамика.")
    # MMM is normalized in a fixed reference band. Apply the same reference
    # normalization to the locked target; do not pretend normalized MMM can
    # validate absolute SPL or a constant target-level offset.
    measured_relative = measured - float(np.median(measured[measured_ref]))
    target_relative = target - float(np.median(target[target_ref]))
    target_on_f = np.interp(np.log(f), np.log(tf), target_relative)
    # Apply identical smoothing to the target and measurement so the filter
    # does not create an artificial residual on an otherwise matching curve.
    target_smooth = smooth_fractional_octave(f, target_on_f, 12)
    measured_smooth = smooth_fractional_octave(f, measured_relative, 12)
    residual = target_smooth - measured_smooth
    ranges = ((20.0, 200.0, tolerances_db[0]), (200.0, 10000.0, tolerances_db[1]),
              (10000.0, 20000.0, tolerances_db[2]))
    bands = []
    for band_low, band_high, tolerance in ranges:
        mask = (f >= max(low, band_low)) & (f <= min(high, band_high))
        if np.count_nonzero(mask) < 8:
            continue
        error = residual[mask]
        p95 = float(np.percentile(np.abs(error), 95))
        rms = float(np.sqrt(np.mean(error ** 2)))
        bands.append({
            "range_hz": (max(low, band_low), min(high, band_high)),
            "tolerance_db": float(tolerance),
            "rms_db": rms,
            "p95_abs_db": p95,
            "passed": bool(p95 <= tolerance),
        })
    if not bands:
        raise ValueError("Недостаточно контрольных точек в рабочей полосе.")
    return ValidationReport(
        frequencies_hz=f.copy(),
        measured_smoothed_db=measured_smooth,
        target_db=target_smooth,
        residual_db=residual,
        bands=tuple(bands),
        passed=all(item["passed"] for item in bands),
    )




@dataclass(frozen=True)
class RepeatabilityResult:
    p95_difference_db: float
    stable: bool
    averaged_raw_response_db: np.ndarray | None


def compare_repeatability(
    current_frequencies_hz: np.ndarray,
    current_smoothed_db: np.ndarray,
    current_raw_db: np.ndarray,
    previous_frequencies_hz: np.ndarray,
    previous_smoothed_db: np.ndarray,
    previous_raw_db: np.ndarray,
    active_band_hz: tuple[float, float],
    *,
    maximum_p95_difference_db: float = 1.0,
) -> RepeatabilityResult:
    """Compare two independent MMM captures and average raw curves only if stable."""
    current_f = np.asarray(current_frequencies_hz, dtype=float)
    current_smooth = np.asarray(current_smoothed_db, dtype=float)
    current_raw = np.asarray(current_raw_db, dtype=float)
    previous_f = np.asarray(previous_frequencies_hz, dtype=float)
    previous_smooth = np.asarray(previous_smoothed_db, dtype=float)
    previous_raw = np.asarray(previous_raw_db, dtype=float)
    arrays = (
        (current_f, current_smooth, "текущее сглаженное измерение"),
        (current_f, current_raw, "текущее исходное измерение"),
        (previous_f, previous_smooth, "предыдущее сглаженное измерение"),
        (previous_f, previous_raw, "предыдущее исходное измерение"),
    )
    for frequencies, response, label in arrays:
        if frequencies.ndim != 1 or response.shape != frequencies.shape or frequencies.size < 8:
            raise ValueError(f"Некорректные массивы: {label}.")
        if (
            np.any(~np.isfinite(frequencies)) or np.any(~np.isfinite(response))
            or np.any(frequencies <= 0) or np.any(np.diff(frequencies) <= 0)
        ):
            raise ValueError(f"Некорректные частоты или уровни: {label}.")
    low, high = map(float, active_band_hz)
    if not np.isfinite(low) or not np.isfinite(high) or not 0 < low < high:
        raise ValueError("Некорректная рабочая полоса для проверки повторяемости.")
    if (
        current_f[0] > low or current_f[-1] < high
        or previous_f[0] > low or previous_f[-1] < high
    ):
        raise ValueError("Оба MMM должны покрывать всю рабочую полосу для оценки повторяемости.")
    threshold = float(maximum_p95_difference_db)
    if not np.isfinite(threshold) or threshold <= 0:
        raise ValueError("Допуск повторяемости должен быть положительным и конечным.")
    if previous_f[0] > current_f[0] or previous_f[-1] < current_f[-1]:
        raise ValueError(
            "Предыдущее MMM должно покрывать всю частотную сетку текущего измерения "
            "для безопасного усреднения."
        )
    previous_smooth_on_current = np.interp(
        np.log(current_f), np.log(previous_f), previous_smooth
    )
    previous_raw_on_current = np.interp(
        np.log(current_f), np.log(previous_f), previous_raw
    )
    mask = (current_f >= low) & (current_f <= high)
    if np.count_nonzero(mask) < 8:
        raise ValueError("Недостаточно точек в рабочей полосе для оценки повторяемости.")
    p95 = float(np.percentile(
        np.abs(current_smooth[mask] - previous_smooth_on_current[mask]), 95
    ))
    stable = p95 <= threshold
    averaged = (
        0.5 * (current_raw + previous_raw_on_current) if stable else None
    )
    return RepeatabilityResult(
        p95_difference_db=p95,
        stable=stable,
        averaged_raw_response_db=averaged,
    )

def reoptimize_from_validation(
    frequencies_hz: np.ndarray,
    validated_measured_db: np.ndarray,
    target_db: np.ndarray,
    current_eq_predicted_db: np.ndarray,
    crossover_predicted_db: np.ndarray,
    sample_rate: int,
    *,
    max_filters: int = 31,
    min_frequency_hz: float = 20.0,
    max_frequency_hz: float = 20000.0,
    max_boost_db: float = 6.0,
    max_cut_db: float = 15.0,
    reference_band_hz: tuple[float, float] = (500.0, 1000.0),
) -> AutoEQSolution:
    """Re-fit the complete PEQ bank using the independent validation result.

    The currently applied PEQ magnitude is removed from the measured response
    to estimate the post-crossover/pre-PEQ plant. A complete replacement bank
    is then optimized; this is not an additive filter suggestion.
    """
    f = np.asarray(frequencies_hz, dtype=float)
    measured = np.asarray(validated_measured_db, dtype=float)
    target = np.asarray(target_db, dtype=float)
    current = np.asarray(current_eq_predicted_db, dtype=float)
    crossover = np.asarray(crossover_predicted_db, dtype=float)
    if any(array.shape != f.shape for array in (measured, target, current, crossover)):
        raise ValueError("Частотные массивы контрольной коррекции не совпадают по размеру.")
    current_peq_db = current - crossover
    ref_low, ref_high = map(float, reference_band_hz)
    ref_mask = (f >= ref_low) & (f <= ref_high)
    if np.count_nonzero(ref_mask) < 5:
        raise ValueError("Недостаточно точек в опорной полосе для восстановления исходной АЧХ.")
    # The physical validation MMM is reference-normalized. Remove only the
    # relative PEQ shape here, retaining its reference-band offset so the
    # approved target level remains part of the complete replacement fit.
    current_peq_relative = current_peq_db - float(np.median(current_peq_db[ref_mask]))
    reconstructed_pre_eq = measured - current_peq_relative
    return optimize_peq(
        f, reconstructed_pre_eq, target, int(sample_rate),
        max_filters=max_filters,
        min_frequency_hz=min_frequency_hz,
        max_frequency_hz=max_frequency_hz,
        max_boost_db=max_boost_db,
        max_cut_db=max_cut_db,
    )
