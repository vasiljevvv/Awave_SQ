"""Optional broad-tone and phase candidate tools for Awave A10D workflows.

This module deliberately keeps magnitude and phase optimization separate.
RBJ shelves are mathematical candidates; their numeric ranges must be limited
by a verified A10D control profile before exporting hardware settings.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Sequence

import numpy as np
from scipy.optimize import least_squares

from .autoeq import AutoEQSolution, optimize_peq
from .filters import (
    Biquad, biquad_response, cascade_response, design_biquad,
    phase_rotation_response,
)


@dataclass(frozen=True)
class AdvancedEQSolution:
    low_shelf: Biquad | None
    high_shelf: Biquad | None
    peq: AutoEQSolution
    predicted_db: np.ndarray
    error_rms_db: float
    success: bool
    message: str


@dataclass(frozen=True)
class PhaseCandidate:
    rotation_deg: int
    polarity: int
    allpass: tuple[Biquad, ...]
    combined: np.ndarray


def _db(response: np.ndarray) -> np.ndarray:
    return 20.0 * np.log10(np.maximum(np.abs(response), 1e-12))


def optimize_shelves_then_peq(
    frequencies_hz: np.ndarray,
    measured_response_db: np.ndarray,
    target_response_db: np.ndarray,
    sample_rate: int,
    *,
    min_frequency_hz: float,
    max_frequency_hz: float,
    shelf_gain_limit_db: float = 6.0,
    shelf_slope_min: float = 0.3,
    shelf_slope_max: float = 1.0,
    max_peq_filters: int = 31,
    **peq_options,
) -> AdvancedEQSolution:
    """Fit one low and one high shelf, then fit PEQ to the remaining residual.

    The caller must pass hardware-verified shelf limits. The defaults are
    intentionally conservative model limits, not claims about A10D firmware.
    """
    f = np.asarray(frequencies_hz, dtype=float).reshape(-1)
    measured = np.asarray(measured_response_db, dtype=float).reshape(-1)
    target = np.asarray(target_response_db, dtype=float).reshape(-1)
    if f.shape != measured.shape or f.shape != target.shape or f.size < 64:
        raise ValueError("Нужны три согласованных массива минимум из 64 точек.")
    if np.any(~np.isfinite(f)) or np.any(~np.isfinite(measured)) or np.any(~np.isfinite(target)):
        raise ValueError("Входные данные содержат NaN или бесконечные значения.")
    if np.any(f <= 0) or np.any(np.diff(f) <= 0) or f[-1] > sample_rate / 2:
        raise ValueError("Частотная ось должна быть возрастающей и не выходить за Nyquist.")
    if not 0 < min_frequency_hz < max_frequency_hz < sample_rate / 2:
        raise ValueError("Некорректная рабочая полоса.")
    if not 0 < shelf_gain_limit_db <= 15:
        raise ValueError("Предел Gain полочного фильтра должен быть 0…15 дБ.")
    if not 0.1 <= shelf_slope_min <= shelf_slope_max <= 2.0:
        raise ValueError("Некорректный диапазон Shelf slope.")

    mask = (f >= min_frequency_hz) & (f <= max_frequency_hz)
    if np.count_nonzero(mask) < 48:
        raise ValueError("В рабочей полосе недостаточно точек.")
    ff = f[mask]
    residual_db = target[mask] - measured[mask]
    logf = np.log(ff)
    weights = np.sqrt(np.gradient(logf) / np.mean(np.gradient(logf)))
    # Optimize both shelves jointly. Frequencies are log-parameterized;
    # gains are signed and slopes remain inside caller-supplied limits.
    lo = np.array([np.log(min_frequency_hz), -shelf_gain_limit_db,
                   shelf_slope_min, np.log(min_frequency_hz), -shelf_gain_limit_db,
                   shelf_slope_min])
    hi = np.array([np.log(max_frequency_hz), shelf_gain_limit_db,
                   shelf_slope_max, np.log(max_frequency_hz), shelf_gain_limit_db,
                   shelf_slope_max])
    initial = np.array([np.log(np.sqrt(min_frequency_hz * max_frequency_hz) / 3),
                        0.0, 0.7,
                        np.log(np.sqrt(min_frequency_hz * max_frequency_hz) * 3),
                        0.0, 0.7])
    # Narrow driver passbands (sub/midbass) can put the heuristic shelf
    # starting frequencies outside the optimizer's bounds. Fixed slope limits
    # are also legal UI input, but scipy requires strictly separated bounds.
    lower = lo.copy()
    upper = hi.copy()
    fixed = (upper - lower) < 1e-12
    lower[fixed] -= 1e-9
    upper[fixed] += 1e-9
    margin = np.maximum(1e-12, (upper - lower) * 1e-9)
    initial = np.clip(initial, lower + margin, upper - margin)

    def build(p):
        return (
            design_biquad("lowshelf", sample_rate, float(np.exp(p[0])),
                          q=1 / np.sqrt(2), gain_db=float(p[1]), slope=float(p[2])),
            design_biquad("highshelf", sample_rate, float(np.exp(p[3])),
                          q=1 / np.sqrt(2), gain_db=float(p[4]), slope=float(p[5])),
        )

    def residual(p):
        return (_db(cascade_response(build(p), ff, sample_rate)) - residual_db) * weights

    fit = least_squares(residual, initial, bounds=(lower, upper), max_nfev=700,
                        ftol=1e-8, xtol=1e-8, gtol=1e-8)
    shelves = build(fit.x)
    shelf_db = _db(cascade_response(shelves, f, sample_rate))
    peq_target = target - shelf_db
    peq = optimize_peq(
        f, measured, peq_target, sample_rate,
        max_filters=max_peq_filters,
        min_frequency_hz=min_frequency_hz,
        max_frequency_hz=max_frequency_hz,
        **peq_options,
    )
    predicted = measured + shelf_db + _db(
        cascade_response(peq.filters, f, sample_rate)
    )
    final_error = predicted[mask] - target[mask]
    rms = float(np.sqrt(np.mean(final_error ** 2)))
    return AdvancedEQSolution(
        low_shelf=shelves[0] if abs(shelves[0].gain_db) >= 0.05 else None,
        high_shelf=shelves[1] if abs(shelves[1].gain_db) >= 0.05 else None,
        peq=peq,
        predicted_db=predicted,
        error_rms_db=rms,
        success=bool(fit.success and peq.success),
        message="Совместный подбор двух Shelf-кандидатов и остаточного PEQ. "
                "Перед экспортом сверить диапазоны Shelf с подтверждённым профилем A10D.",
    )


def phase_candidate_bank(
    left_complex: np.ndarray,
    right_complex: np.ndarray,
    frequencies_hz: np.ndarray,
    *,
    rotations_deg: Sequence[int] = tuple(range(0, 361, 6)),
    include_polarity: bool = True,
    allpass_sections: Sequence[Biquad] = (),
    sample_rate: int = 48000,
) -> tuple[PhaseCandidate, ...]:
    """Build phase/polarity candidates for measured complex crossover responses.

    No delay is synthesized here. All-pass parameters are supplied explicitly
    by the caller and must come from a verified hardware profile.
    """
    f = np.asarray(frequencies_hz, dtype=float).reshape(-1)
    left = np.asarray(left_complex, dtype=np.complex128).reshape(-1)
    right = np.asarray(right_complex, dtype=np.complex128).reshape(-1)
    if f.shape != left.shape or f.shape != right.shape or f.size < 8:
        raise ValueError("Нужны три согласованных массива минимум из 8 точек.")
    if np.any(~np.isfinite(f)) or np.any(f < 0) or np.any(np.diff(f) <= 0):
        raise ValueError("Частоты должны быть конечными, неотрицательными и возрастающими.")
    if not np.all(np.isfinite(left)) or not np.all(np.isfinite(right)):
        raise ValueError("Комплексные измерения содержат недопустимые значения.")
    allowed = tuple(int(v) for v in rotations_deg)
    if not allowed or any(v < 0 or v > 360 or v % 6 for v in allowed):
        raise ValueError("Phase Rotation: только значения 0…360° с шагом 6°.")
    ap = cascade_response(tuple(allpass_sections), f, sample_rate)
    candidates = []
    for rotation, polarity in product(allowed, (1, -1) if include_polarity else (1,)):
        right_adjusted = right * phase_rotation_response(f, rotation) * polarity * ap
        candidates.append(PhaseCandidate(
            rotation_deg=rotation,
            polarity=polarity,
            allpass=tuple(allpass_sections),
            combined=left + right_adjusted,
        ))
    return tuple(candidates)
