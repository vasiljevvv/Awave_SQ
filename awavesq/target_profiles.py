"""Target-curve profiles and robust target-level alignment."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import numpy as np


@dataclass(frozen=True)
class TargetLevelRecommendation:
    offset_db: float
    confidence: str
    robust_spread_db: float
    point_count: int
    inlier_count: int
    coverage_octaves: float
    feasible: bool
    feasible_interval_db: tuple[float, float] | None
    message: str


def weighted_median(values: np.ndarray, weights: np.ndarray) -> float:
    """Return a weighted median, ignoring invalid/non-positive weights."""
    values = np.asarray(values, dtype=float).reshape(-1)
    weights = np.asarray(weights, dtype=float).reshape(-1)
    if values.shape != weights.shape:
        raise ValueError("Массивы значений и весов должны иметь одинаковый размер.")
    valid = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    if not np.any(valid):
        raise ValueError("Нет пригодных значений для расчёта взвешенной медианы.")
    values, weights = values[valid], weights[valid]
    order = np.argsort(values)
    values, weights = values[order], weights[order]
    cutoff = 0.5 * float(np.sum(weights))
    return float(values[min(int(np.searchsorted(np.cumsum(weights), cutoff, side="left")), values.size - 1)])


def _log_frequency_weights(frequencies_hz: np.ndarray) -> np.ndarray:
    """Approximate equal weight per logarithmic frequency interval."""
    log_f = np.log(np.asarray(frequencies_hz, dtype=float))
    if log_f.size == 1:
        return np.ones(1, dtype=float)
    edges = np.empty(log_f.size + 1, dtype=float)
    edges[1:-1] = (log_f[:-1] + log_f[1:]) / 2.0
    edges[0] = log_f[0] - (edges[1] - log_f[0])
    edges[-1] = log_f[-1] + (log_f[-1] - edges[-2])
    weights = np.diff(edges)
    return weights / max(float(np.median(weights)), 1e-12)


def recommend_target_level(
    frequencies_hz: Iterable[float],
    measured_db: Iterable[float],
    target_shape_db: Iterable[float],
    low_hz: float,
    high_hz: float,
    *,
    max_boost_db: float = 6.0,
    max_cut_db: float = 12.0,
    min_points: int = 8,
    min_coverage_octaves: float = 0.25,
) -> TargetLevelRecommendation:
    """Estimate vertical target offset robustly inside a user-selected band.

    Positive offset raises the target. The desired PEQ correction is
    target_shape + offset - measured. The feasible interval is calculated
    from robust 5th/95th percentiles rather than extrema, so isolated
    resonances/nulls do not dictate the level.
    """
    f = np.asarray(frequencies_hz, dtype=float).reshape(-1)
    measured = np.asarray(measured_db, dtype=float).reshape(-1)
    target = np.asarray(target_shape_db, dtype=float).reshape(-1)
    if f.shape != measured.shape or f.shape != target.shape:
        raise ValueError("Частотная ось, измерение и цель должны иметь одинаковую длину.")
    low, high = float(low_hz), float(high_hz)
    if not (np.isfinite(low) and np.isfinite(high) and 0 < low < high):
        raise ValueError("Некорректное частотное окно подгонки уровня.")
    if max_boost_db <= 0 or max_cut_db <= 0:
        raise ValueError("Ограничения Gain должны быть положительными.")
    mask = (
        np.isfinite(f) & np.isfinite(measured) & np.isfinite(target)
        & (f >= low) & (f <= high) & (f > 0)
    )
    f, measured, target = f[mask], measured[mask], target[mask]
    if f.size < int(min_points):
        raise ValueError(f"В окне {low:g}–{high:g} Hz недостаточно точек: {f.size}, требуется {min_points}.")
    order = np.argsort(f)
    f, measured, target = f[order], measured[order], target[order]
    unique = np.concatenate(([True], np.diff(f) > 0))
    f, measured, target = f[unique], measured[unique], target[unique]
    coverage = float(np.log2(f[-1] / f[0])) if f.size > 1 else 0.0
    if f.size < int(min_points) or coverage < float(min_coverage_octaves):
        raise ValueError(
            f"Недостаточное покрытие окна: {coverage:.2f} октавы; "
            f"требуется не менее {min_coverage_octaves:.2f}."
        )

    required = measured - target
    weights = _log_frequency_weights(f)
    center = weighted_median(required, weights)
    deviations = np.abs(required - center)
    mad = weighted_median(deviations, weights)
    # Robustly reject isolated spikes/nulls; retain all samples if MAD is zero.
    threshold = max(0.75, 3.5 * 1.4826 * mad)
    inliers = deviations <= threshold
    if np.count_nonzero(inliers) >= max(int(min_points), int(np.ceil(0.60 * f.size))):
        values, w = required[inliers], weights[inliers]
    else:
        values, w = required, weights
        inliers = np.ones(required.size, dtype=bool)

    offset = weighted_median(values, w)
    abs_dev = np.abs(values - offset)
    spread = weighted_median(abs_dev, w) * 1.4826
    # Robust interval: the central 90% of the response can fit the available
    # cut/boost range. Outlying points are not allowed to force the whole band.
    lower_req = float(np.quantile(values - max_cut_db, 0.95))
    upper_req = float(np.quantile(values + max_boost_db, 0.05))
    feasible = lower_req <= upper_req
    interval = (lower_req, upper_req) if feasible else None
    if feasible:
        offset = float(np.clip(offset, lower_req, upper_req))

    if spread <= 1.0 and coverage >= 0.75 and np.count_nonzero(inliers) >= 0.8 * f.size:
        confidence = "Высокая"
    elif spread <= 2.0 and coverage >= 0.4:
        confidence = "Средняя"
    else:
        confidence = "Низкая"
    message = (
        f"Взвешенная медиана по логарифмической частотной шкале; "
        f"разброс робастной оценки {spread:.2f} dB, покрытие {coverage:.2f} октавы. "
        + ("Ограничения Gain совместимы с уровнем." if feasible
           else "Нет общего уровня, при котором 90% точек укладываются в ограничения Gain.")
    )
    return TargetLevelRecommendation(
        offset_db=float(offset),
        confidence=confidence,
        robust_spread_db=float(spread),
        point_count=int(f.size),
        inlier_count=int(np.count_nonzero(inliers)),
        coverage_octaves=coverage,
        feasible=bool(feasible),
        feasible_interval_db=interval,
        message=message,
    )



@dataclass(frozen=True)
class TargetCoverageFit:
    offset_db: float
    coverage_percent: float
    measurement_coverage_percent: float
    required_coverage_percent: float
    step_count: int
    reached: bool
    message: str


def fit_target_level_coverage(
    frequencies_hz: Iterable[float],
    measured_db: Iterable[float],
    target_shape_db: Iterable[float],
    low_hz: float,
    high_hz: float,
    start_offset_db: float,
    *,
    max_boost_db: float = 6.0,
    max_cut_db: float = 12.0,
    required_coverage_percent: float = 85.0,
    step_db: float = 0.1,
    minimum_offset_db: float = -60.0,
    grid_points: int = 1200,
    max_gap_octaves: float = 1.0 / 6.0,
) -> TargetCoverageFit:
    """Lower the target until 85% of measured log-band bins fit PEQ gain limits.

    Interpolation is permitted only between adjacent measurements separated by
    no more than max_gap_octaves. Unsupported edges and internal gaps remain
    uncovered; the routine never extrapolates or bridges large missing spans.
    """
    f = np.asarray(frequencies_hz, dtype=float).reshape(-1)
    measured = np.asarray(measured_db, dtype=float).reshape(-1)
    target = np.asarray(target_shape_db, dtype=float).reshape(-1)
    if f.shape != measured.shape or f.shape != target.shape:
        raise ValueError("Частотная ось, измерение и цель должны иметь одинаковый размер.")
    low, high = float(low_hz), float(high_hz)
    if not (np.isfinite(low) and np.isfinite(high) and 0 < low < high):
        raise ValueError("Некорректное частотное окно оценки покрытия.")
    numeric_limits = (
        max_boost_db, max_cut_db, required_coverage_percent, step_db,
        start_offset_db, minimum_offset_db, max_gap_octaves,
    )
    if not all(np.isfinite(value) for value in numeric_limits):
        raise ValueError("Параметры подбора уровня должны быть конечными числами.")
    if max_boost_db <= 0 or max_cut_db <= 0 or step_db <= 0:
        raise ValueError("Ограничения Gain и шаг снижения должны быть положительными.")
    if not 0 < required_coverage_percent <= 100:
        raise ValueError("Требуемое покрытие должно находиться в диапазоне 0–100%.")
    if max_gap_octaves <= 0:
        raise ValueError("Максимальный разрыв измерений должен быть положительным числом.")
    valid = np.isfinite(f) & np.isfinite(measured) & np.isfinite(target) & (f > 0)
    f, measured, target = f[valid], measured[valid], target[valid]
    if f.size < 2:
        raise ValueError("Недостаточно валидных измерительных точек для оценки покрытия.")
    order = np.argsort(f)
    f, measured, target = f[order], measured[order], target[order]
    unique = np.concatenate(([True], np.diff(f) > 0))
    f, measured, target = f[unique], measured[unique], target[unique]
    if f.size < 2:
        raise ValueError("После удаления повторяющихся частот осталось менее двух точек.")

    start = float(np.clip(start_offset_db, -60.0, 12.0))
    floor = max(-60.0, min(float(minimum_offset_db), start))
    grid = np.geomspace(low, high, max(100, int(grid_points)))
    log_f = np.log(f)
    log_grid = np.log(grid)
    right = np.searchsorted(log_f, log_grid, side="right")
    inside = (right > 0) & (right < f.size)
    left_idx = np.clip(right - 1, 0, f.size - 1)
    right_idx = np.clip(right, 0, f.size - 1)
    gap_octaves = (log_f[right_idx] - log_f[left_idx]) / np.log(2.0)
    supported = inside & (gap_octaves <= float(max_gap_octaves) + 1e-12)

    measured_coverage = 100.0 * float(np.count_nonzero(supported)) / float(grid.size)
    if not np.any(supported):
        return TargetCoverageFit(
            offset_db=start,
            coverage_percent=0.0,
            measurement_coverage_percent=0.0,
            required_coverage_percent=float(required_coverage_percent),
            step_count=0,
            reached=False,
            message=(
                "Нет непрерывных участков с допустимым шагом измерительных точек "
                f"(не более {max_gap_octaves:.3f} октавы). Повторите измерение "
                "или проверьте импортированный файл."
            ),
        )
    measured_grid = np.interp(log_grid[supported], log_f, measured)
    target_grid = np.interp(log_grid[supported], log_f, target)

    steps = int(np.floor((start - floor) / float(step_db) + 1e-9)) + 1
    best_coverage = 0.0
    best_offset = start
    for index in range(steps):
        offset = start - index * float(step_db)
        correction = target_grid + offset - measured_grid
        covered = (correction >= -float(max_cut_db)) & (correction <= float(max_boost_db))
        coverage = 100.0 * float(np.count_nonzero(covered)) / float(grid.size)
        # If several offsets provide the same best coverage, retain the lowest
        # tested offset. This makes the reported result reflect the full search
        # down to the configured floor instead of incorrectly leaving it at start.
        if coverage >= best_coverage - 1e-12:
            best_coverage, best_offset = coverage, offset
        if coverage + 1e-9 >= required_coverage_percent:
            return TargetCoverageFit(
                offset_db=float(offset),
                coverage_percent=float(coverage),
                measurement_coverage_percent=float(measured_coverage),
                required_coverage_percent=float(required_coverage_percent),
                step_count=index,
                reached=True,
                message=(
                    f"Покрытие коррекцией {coverage:.1f}% достигнуто после снижения цели "
                    f"на {index * float(step_db):.1f} dB. "
                    f"Достоверное покрытие измерением: {measured_coverage:.1f}%."
                ),
            )
    return TargetCoverageFit(
        offset_db=float(best_offset),
        coverage_percent=float(best_coverage),
        measurement_coverage_percent=float(measured_coverage),
        required_coverage_percent=float(required_coverage_percent),
        step_count=max(0, steps - 1),
        reached=False,
        message=(
            f"Покрытие коррекцией {best_coverage:.1f}% не достигло требуемых "
            f"{required_coverage_percent:.1f}%. Достоверное покрытие измерением: "
            f"{measured_coverage:.1f}%. Максимальный допустимый разрыв точек: "
            f"{max_gap_octaves:.3f} октавы. Непокрытые области нельзя считать "
            "измеренными или исправимыми."
        ),
    )


def resolve_target_profile(global_profile: dict | None, driver_profiles: dict | None, driver_type: str):
    """Resolve the effective profile: driver-type override, then global fallback."""
    profiles = driver_profiles if isinstance(driver_profiles, dict) else {}
    return profiles.get(str(driver_type)) or global_profile


def target_profile_payload(frequencies_hz, response_db, source_name: str) -> dict:
    """Serialize a target curve for project-manifest storage."""
    f = np.asarray(frequencies_hz, dtype=float).reshape(-1)
    y = np.asarray(response_db, dtype=float).reshape(-1)
    if f.shape != y.shape or f.size < 3:
        raise ValueError("Целевая кривая должна содержать минимум три пары частота/уровень.")
    if np.any(~np.isfinite(f)) or np.any(~np.isfinite(y)) or np.any(f <= 0):
        raise ValueError("Целевая кривая содержит недопустимые значения.")
    order = np.argsort(f)
    f, y = f[order], y[order]
    if np.any(np.diff(f) <= 0):
        raise ValueError("Частоты целевой кривой должны быть уникальными.")
    return {
        "frequencies_hz": f.tolist(),
        "response_db": y.tolist(),
        "source_name": str(source_name),
    }


def target_profile_from_payload(payload: dict | None):
    """Deserialize a project target profile into NumPy arrays."""
    if not payload:
        return None
    f = np.asarray(payload.get("frequencies_hz", []), dtype=float)
    y = np.asarray(payload.get("response_db", []), dtype=float)
    if f.size < 3 or f.shape != y.shape or np.any(~np.isfinite(f)) or np.any(~np.isfinite(y)):
        return None
    order = np.argsort(f)
    f, y = f[order], y[order]
    if np.any(f <= 0) or np.any(np.diff(f) <= 0):
        return None
    return f, y, str(payload.get("source_name", "Сохранённая целевая кривая"))
