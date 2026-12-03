"""Deterministic preparation of measured curves and crossover targets for AutoEQ."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from awavesq.core.curves import interpolate_response
from awavesq.core.filters import CrossoverSolution, acoustic_crossover_target


@dataclass(frozen=True)
class PreparedEqData:
    frequencies_hz: np.ndarray
    measured_db: np.ndarray
    target_shape_db: np.ndarray
    sample_rate: int
    source_name: str


def prepare_eq_data(
    frequencies_hz: np.ndarray,
    measured_db: np.ndarray,
    sample_rate: int,
    *,
    target_frequencies_hz: np.ndarray | None = None,
    target_response_db: np.ndarray | None = None,
    active_band_hz: tuple[float, float],
    reference_band_hz: tuple[float, float],
    source_name: str = "",
) -> PreparedEqData:
    """Validate, align and reference-normalize the measurement and target."""
    frequencies = np.asarray(frequencies_hz, dtype=float)
    measured = np.asarray(measured_db, dtype=float)
    rate = int(sample_rate)
    if rate <= 0:
        raise ValueError("Частота дискретизации должна быть положительной.")
    if frequencies.ndim != 1 or measured.shape != frequencies.shape:
        raise ValueError("Частотная ось и измеренная АЧХ должны быть согласованными массивами.")
    valid = (
        np.isfinite(frequencies) & np.isfinite(measured)
        & (frequencies > 0) & (frequencies < rate / 2.0)
    )
    frequencies = frequencies[valid]
    measured = measured[valid]
    if frequencies.size < 64:
        raise ValueError("В измерении недостаточно пригодных частотных точек.")
    if np.any(np.diff(frequencies) <= 0):
        raise ValueError("Частоты измерения должны быть строго возрастающими.")

    low, high = map(float, active_band_hz)
    ref_low, ref_high = map(float, reference_band_hz)
    if not 0 < low < high or not 0 < ref_low < ref_high:
        raise ValueError("Рабочая и опорная полосы должны иметь корректные границы.")

    if target_frequencies_hz is None and target_response_db is None:
        target = np.zeros_like(frequencies)
    elif target_frequencies_hz is None or target_response_db is None:
        raise ValueError("Частоты и уровни целевой кривой должны задаваться вместе.")
    else:
        target_f = np.asarray(target_frequencies_hz, dtype=float)
        target_values = np.asarray(target_response_db, dtype=float)
        if (
            target_f.ndim != 1 or target_values.shape != target_f.shape
            or target_f.size < 2 or np.any(~np.isfinite(target_f))
            or np.any(~np.isfinite(target_values)) or np.any(target_f <= 0)
            or np.any(np.diff(target_f) <= 0)
        ):
            raise ValueError("Целевая кривая содержит некорректные частоты или уровни.")
        if low < target_f[0] or high > target_f[-1]:
            raise ValueError(
                f"Целевая кривая не покрывает рабочую полосу {low:.0f}–{high:.0f} Hz. "
                "Загрузите файл с полным диапазоном."
            )
        target = interpolate_response(target_f, target_values, frequencies)

    if ref_low < frequencies[0] or ref_high > frequencies[-1]:
        raise ValueError(
            f"Измерение не покрывает опорную полосу динамика {ref_low:.0f}–{ref_high:.0f} Hz."
        )
    reference_mask = (
        (frequencies >= ref_low) & (frequencies <= ref_high)
        & np.isfinite(measured) & np.isfinite(target)
    )
    if np.count_nonzero(reference_mask) < 3:
        raise ValueError(
            f"В фиксированной опорной полосе {ref_low:.0f}–{ref_high:.0f} Hz "
            "недостаточно точек для корректной нормировки. Проверьте измерение и тип динамика."
        )
    measured = measured - float(np.median(measured[reference_mask]))
    target = target - float(np.median(target[reference_mask]))
    return PreparedEqData(
        frequencies_hz=frequencies,
        measured_db=measured,
        target_shape_db=target,
        sample_rate=rate,
        source_name=str(source_name),
    )


def acoustic_crossover_target_db(
    frequencies_hz: np.ndarray,
    *,
    hpf_enabled: bool,
    hpf_frequency_hz: float,
    hpf_order: int,
    lpf_enabled: bool,
    lpf_frequency_hz: float,
    lpf_order: int,
    family: str,
) -> np.ndarray:
    """Combine enabled acoustic HPF/LPF magnitude targets in decibels."""
    frequencies = np.asarray(frequencies_hz, dtype=float)
    if (
        frequencies.ndim != 1 or frequencies.size < 2
        or np.any(~np.isfinite(frequencies)) or np.any(frequencies <= 0)
        or np.any(np.diff(frequencies) <= 0)
    ):
        raise ValueError("Для построения цели кроссовера нужна корректная возрастающая частотная ось.")
    amplitude = np.ones_like(frequencies)
    if hpf_enabled:
        amplitude *= acoustic_crossover_target(
            frequencies, float(hpf_frequency_hz), int(hpf_order), "highpass", family
        )
    if lpf_enabled:
        amplitude *= acoustic_crossover_target(
            frequencies, float(lpf_frequency_hz), int(lpf_order), "lowpass", family
        )
    return 20.0 * np.log10(np.maximum(amplitude, 1e-9))


def crossover_passband_mask(
    frequencies_hz: np.ndarray,
    *,
    hpf_enabled: bool,
    hpf_frequency_hz: float,
    lpf_enabled: bool,
    lpf_frequency_hz: float,
    sample_rate: int,
    fallback_band_hz: tuple[float, float],
) -> np.ndarray:
    """Return the broad crossover passband used for 0 dB shape referencing."""
    frequencies = np.asarray(frequencies_hz, dtype=float)
    if (
        frequencies.ndim != 1 or frequencies.size == 0
        or np.any(~np.isfinite(frequencies)) or np.any(frequencies <= 0)
        or (frequencies.size > 1 and np.any(np.diff(frequencies) <= 0))
    ):
        raise ValueError("Частотная ось кроссовера пуста или имеет неверный формат.")
    if int(sample_rate) <= 0:
        raise ValueError("Частота дискретизации должна быть положительной.")
    if hpf_enabled and float(hpf_frequency_hz) <= 0:
        raise ValueError("Частота HPF должна быть положительной.")
    if lpf_enabled and float(lpf_frequency_hz) <= 0:
        raise ValueError("Частота LPF должна быть положительной.")
    if hpf_enabled and lpf_enabled:
        low = float(hpf_frequency_hz) * 1.5
        high = float(lpf_frequency_hz) * 0.70
    elif hpf_enabled:
        cutoff = float(hpf_frequency_hz)
        low = cutoff * 2.0
        high = min(cutoff * 5.0, int(sample_rate) * 0.45)
    elif lpf_enabled:
        cutoff = float(lpf_frequency_hz)
        low = max(float(frequencies[0]), cutoff * 0.15)
        high = cutoff * 0.45
    else:
        low, high = map(float, fallback_band_hz)
    return (frequencies >= low) & (frequencies <= high)


def compose_target_curve(
    frequencies_hz: np.ndarray,
    target_shape_db: np.ndarray,
    target_level_db: float,
    crossover_shape_db: np.ndarray,
    *,
    reference_band_hz: tuple[float, float],
    maximum_reference_shift_db: float = 0.10,
) -> np.ndarray:
    """Compose the locked target and reject crossover gain in its reference band."""
    frequencies = np.asarray(frequencies_hz, dtype=float)
    shape = np.asarray(target_shape_db, dtype=float)
    crossover = np.asarray(crossover_shape_db, dtype=float)
    if (
        frequencies.ndim != 1 or shape.shape != frequencies.shape
        or crossover.shape != frequencies.shape
        or np.any(~np.isfinite(frequencies)) or np.any(frequencies <= 0)
        or np.any(np.diff(frequencies) <= 0)
        or np.any(~np.isfinite(shape)) or np.any(~np.isfinite(crossover))
        or not np.isfinite(float(target_level_db))
    ):
        raise ValueError("Массивы целевой кривой и кроссовера имеют несовместимый формат.")
    shift_limit = float(maximum_reference_shift_db)
    if not np.isfinite(shift_limit) or shift_limit < 0:
        raise ValueError("Допуск смещения опорной полосы должен быть конечным и неотрицательным.")
    low, high = map(float, reference_band_hz)
    mask = (frequencies >= low) & (frequencies <= high)
    if np.count_nonzero(mask) < 8:
        raise ValueError("Недостаточно точек в фиксированной опорной полосе для проверки уровня цели.")
    reference_shift = float(np.median(crossover[mask]))
    if abs(reference_shift) > shift_limit:
        raise RuntimeError(
            "Кроссовер смещает утверждённую целевую кривую относительно её опорной полосы "
            f"на {reference_shift:+.2f} dB. Расчёт остановлен."
        )
    return shape + float(target_level_db) + crossover


def bypass_crossover_solution(
    frequencies_hz: np.ndarray, measured_db: np.ndarray
) -> CrossoverSolution:
    """Create an explicit no-crossover solution without UI-side array math."""
    frequencies = np.asarray(frequencies_hz, dtype=float)
    measured = np.asarray(measured_db, dtype=float)
    if (
        frequencies.ndim != 1 or measured.shape != frequencies.shape or frequencies.size < 2
        or np.any(~np.isfinite(frequencies)) or np.any(frequencies <= 0)
        or np.any(np.diff(frequencies) <= 0) or np.any(~np.isfinite(measured))
    ):
        raise ValueError("Для обходного режима нужны корректные согласованные массивы АЧХ.")
    return CrossoverSolution(
        alignment="bypass", acoustic_family="Не применяется",
        acoustic_order=0, acoustic_frequency_hz=0.0, filters=(),
        frequencies_hz=frequencies.copy(), target_db=np.zeros_like(frequencies),
        predicted_db=measured.copy(), error_rms_db=0.0,
        success=True, message="Both crossover filters are disabled.",
    )
