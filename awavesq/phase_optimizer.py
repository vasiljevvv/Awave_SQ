"""Quality-gated phase/polarity candidate ranking from complex Sweep measurements.

The ranking is a mathematical recommendation only. It never writes DSP settings.
Phase Rotation is represented as the user-confirmed fixed phase offset; its
actual A10D transfer function must be verified by a post-adjustment Sweep.
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from awavesq.domain.sweep import SweepAnalysis


@dataclass(frozen=True)
class PhaseCandidateScore:
    rotation_deg: int
    polarity: int
    mean_coherence: float
    p10_coherence: float
    valid_points: int
    frequency_min_hz: float
    frequency_max_hz: float


@dataclass(frozen=True)
class PhaseOptimizationResult:
    candidates: tuple[PhaseCandidateScore, ...]
    frequencies_hz: np.ndarray
    quality_message: str


def _complex_response(analysis: SweepAnalysis, grid: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    f = np.asarray(analysis.frequencies_hz, dtype=float)
    mag = np.asarray(analysis.magnitude_db, dtype=float)
    phase = np.asarray(analysis.phase_rad, dtype=float)
    if f.ndim != 1 or mag.shape != f.shape or phase.shape != f.shape:
        raise ValueError("Sweep: массивы частоты, уровня и фазы должны иметь одинаковую форму.")
    valid = np.isfinite(f) & np.isfinite(mag) & np.isfinite(phase) & (f > 0)
    if np.count_nonzero(valid) < 64:
        raise ValueError("Sweep содержит менее 64 валидных комплексных точек.")
    f, mag, phase = f[valid], mag[valid], phase[valid]
    order = np.argsort(f)
    f, mag, phase = f[order], mag[order], phase[order]
    unique = np.concatenate(([True], np.diff(f) > 0))
    f, mag, phase = f[unique], mag[unique], phase[unique]
    if f.size < 64:
        raise ValueError("После удаления повторяющихся частот осталось менее 64 точек.")
    log_grid = np.log(grid)
    magnitude = np.interp(log_grid, np.log(f), mag)
    # Unwrap before interpolation to avoid phase discontinuities at +/-pi.
    unwrapped = np.unwrap(phase)
    phase_grid = np.interp(log_grid, np.log(f), unwrapped)
    return 10.0 ** (magnitude / 20.0) * np.exp(1j * phase_grid), magnitude


def rank_phase_candidates(
    first: SweepAnalysis,
    second: SweepAnalysis,
    crossover_hz: float,
    *,
    octave_width: float = 1.0,
    points: int = 512,
    minimum_marker_correlation: float = 0.60,
    maximum_clock_drift_ppm: float = 100.0,
    minimum_coherence_points: int = 64,
) -> PhaseOptimizationResult:
    """Rank 0..360°/6° and polarity candidates by coherent summation quality.

    Quality gates use marker correlations, clock drift and a conservative
    per-driver level floor. No delay or all-pass response is synthesized.
    """
    fc = float(crossover_hz)
    width = float(octave_width)
    if not np.isfinite(fc) or fc <= 0 or not np.isfinite(width) or not 0 < width <= 2:
        raise ValueError("Некорректная частота раздела или ширина окна.")
    if int(points) < 128 or int(points) > 4096:
        raise ValueError("Число точек должно быть в диапазоне 128…4096.")
    if not 0 < minimum_marker_correlation <= 1:
        raise ValueError("Порог корреляции маркера должен быть в диапазоне 0…1.")
    if not np.isfinite(maximum_clock_drift_ppm) or maximum_clock_drift_ppm <= 0:
        raise ValueError("Допустимый clock drift должен быть положительным.")

    for label, analysis in (("первый", first), ("второй", second)):
        markers = analysis.timing_markers
        correlations = (float(markers.correlation_first), float(markers.correlation_second))
        if not np.all(np.isfinite(correlations)) or min(correlations) < minimum_marker_correlation:
            raise ValueError(
                f"Ненадёжная временная опора ({label} Sweep): корреляция маркеров "
                f"{correlations[0]:.2f}/{correlations[1]:.2f}, требуется не ниже "
                f"{minimum_marker_correlation:.2f}."
            )
        drift = float(analysis.clock_drift_ppm)
        if not np.isfinite(drift) or abs(drift) > maximum_clock_drift_ppm:
            raise ValueError(
                f"Clock drift ({label} Sweep) {drift:.1f} ppm превышает "
                f"допуск ±{maximum_clock_drift_ppm:.1f} ppm."
            )

    ratio = 2.0 ** (width / 2.0)
    low, high = fc / ratio, fc * ratio
    first_f = np.asarray(first.frequencies_hz, dtype=float)
    second_f = np.asarray(second.frequencies_hz, dtype=float)
    first_f = first_f[np.isfinite(first_f) & (first_f > 0)]
    second_f = second_f[np.isfinite(second_f) & (second_f > 0)]
    if first_f.size < 64 or second_f.size < 64:
        raise ValueError("Недостаточно валидных частотных точек в одном из Sweep.")
    f_low = max(low, float(np.min(first_f)), float(np.min(second_f)))
    f_high = min(high, float(np.max(first_f)), float(np.max(second_f)))
    if not f_high > f_low:
        raise ValueError("У пары нет общего измеренного диапазона вокруг частоты раздела.")
    grid = np.geomspace(f_low, f_high, int(points))
    h1, m1 = _complex_response(first, grid)
    h2, m2 = _complex_response(second, grid)

    # Ignore deep nulls/weak tails: phase is not a useful optimization target
    # where either driver's measured magnitude is far below its local peak.
    usable = (
        (m1 >= np.max(m1) - 20.0)
        & (m2 >= np.max(m2) - 20.0)
        & np.isfinite(h1.real) & np.isfinite(h1.imag)
        & np.isfinite(h2.real) & np.isfinite(h2.imag)
    )
    if np.count_nonzero(usable) < int(minimum_coherence_points):
        raise ValueError(
            "В окне раздела недостаточно надёжных точек после исключения глубоких "
            "провалов (требуется не менее 64). Расширьте измеренный диапазон или повторите Sweep."
        )

    a, b = h1[usable], h2[usable]
    denominator = np.maximum(np.abs(a) + np.abs(b), 1e-12)
    ranked = []
    for polarity in (1, -1):
        for rotation in range(0, 361, 6):
            adjusted = b * polarity * np.exp(1j * np.deg2rad(rotation))
            coherence = np.abs(a + adjusted) / denominator
            coherence = np.clip(coherence, 0.0, 1.0)
            ranked.append(PhaseCandidateScore(
                rotation_deg=rotation,
                polarity=polarity,
                mean_coherence=float(np.mean(coherence)),
                p10_coherence=float(np.percentile(coherence, 10)),
                valid_points=int(coherence.size),
                frequency_min_hz=float(grid[usable][0]),
                frequency_max_hz=float(grid[usable][-1]),
            ))
    # Deterministic tie-break: prefer the smallest rotation first. This makes
    # a 180° polarity inversion appear before its mathematically equivalent
    # constant 180° rotation when both yield identical coherence.
    ranked.sort(key=lambda item: (
        -item.mean_coherence, -item.p10_coherence,
        item.rotation_deg, 0 if item.polarity == -1 else 1,
    ))
    return PhaseOptimizationResult(
        candidates=tuple(ranked),
        frequencies_hz=grid[usable],
        quality_message=(
            f"В расчёте использовано {int(np.count_nonzero(usable))} точек "
            f"в диапазоне {grid[usable][0]:.1f}–{grid[usable][-1]:.1f} Hz. "
            "Глубокие провалы исключены. Задержка и All Pass не подбирались."
        ),
    )
