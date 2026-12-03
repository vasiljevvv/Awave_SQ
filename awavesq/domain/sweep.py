"""Domain contracts for logarithmic sweep measurement."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def _vector(value, name: str, minimum_size: int = 1) -> np.ndarray:
    array = np.array(value, dtype=float, copy=True)
    if array.ndim != 1 or array.size < minimum_size or np.any(~np.isfinite(array)):
        raise ValueError(f"{name} должен быть конечным одномерным массивом минимум из {minimum_size} точек.")
    array.setflags(write=False)
    return array


@dataclass(frozen=True)
class SweepStimulus:
    audio: np.ndarray
    sweep: np.ndarray
    inverse_sweep: np.ndarray
    reference_marker: np.ndarray
    sample_rate: int
    sweep_start_sample: int
    marker_start_sample: int
    marker_end_sample: int
    sweep_channel: int
    reference_channel: int = 1

    def __post_init__(self) -> None:
        audio = np.array(self.audio, dtype=np.float32, copy=True)
        sweep = _vector(self.sweep, "Sweep", 2)
        inverse = _vector(self.inverse_sweep, "Обратный Sweep", 2)
        marker = _vector(self.reference_marker, "Опорный маркер", 32)
        if audio.ndim != 2 or audio.shape[1] != 2 or audio.shape[0] < 2:
            raise ValueError("Стимул Sweep должен быть непустым стереосигналом.")
        if np.any(~np.isfinite(audio)) or inverse.shape != sweep.shape:
            raise ValueError("Стереосигнал Sweep содержит NaN/Inf или обратный фильтр имеет неверную длину.")
        if isinstance(self.sample_rate, bool) or int(self.sample_rate) < 8000:
            raise ValueError("Частота дискретизации Sweep должна быть не ниже 8000 Hz.")
        if self.sweep_channel not in (0, 1) or self.reference_channel not in (0, 1):
            raise ValueError("Каналы Sweep и временной опоры должны быть 0 (L) или 1 (R).")
        positions = (
            self.sweep_start_sample, self.marker_start_sample, self.marker_end_sample,
        )
        if any(isinstance(value, bool) or not isinstance(value, (int, np.integer)) for value in positions):
            raise TypeError("Позиции маркеров и Sweep должны быть целыми числами.")
        sweep_start, marker_start, marker_end = map(int, positions)
        if (
            marker_start < 0 or sweep_start < marker_start + marker.size
            or marker_end < sweep_start + sweep.size
            or marker_end + marker.size > audio.shape[0]
        ):
            raise ValueError("Маркеры и Sweep выходят за границы аудиобуфера или расположены неверно.")
        if not np.allclose(
            audio[marker_start:marker_start + marker.size, self.reference_channel],
            marker, rtol=1e-5, atol=1e-6,
        ) or not np.allclose(
            audio[marker_end:marker_end + marker.size, self.reference_channel],
            marker, rtol=1e-5, atol=1e-6,
        ):
            raise ValueError("Опорные маркеры не совпадают с содержимым указанного канала.")
        if not np.allclose(
            audio[sweep_start:sweep_start + sweep.size, self.sweep_channel],
            sweep, rtol=1e-5, atol=1e-6,
        ):
            raise ValueError("Sweep не совпадает с содержимым указанного выходного канала.")
        audio.setflags(write=False)
        object.__setattr__(self, "audio", audio)
        object.__setattr__(self, "sweep", sweep)
        object.__setattr__(self, "inverse_sweep", inverse)
        object.__setattr__(self, "reference_marker", marker)
        object.__setattr__(self, "sample_rate", int(self.sample_rate))
        object.__setattr__(self, "sweep_start_sample", sweep_start)
        object.__setattr__(self, "marker_start_sample", marker_start)
        object.__setattr__(self, "marker_end_sample", marker_end)


@dataclass(frozen=True)
class TimingMarkers:
    first_sample: int
    second_sample: int
    expected_separation_samples: int
    observed_separation_samples: int
    drift_ppm: float
    correlation_first: float
    correlation_second: float

    def __post_init__(self) -> None:
        values = (
            self.first_sample, self.second_sample,
            self.expected_separation_samples, self.observed_separation_samples,
        )
        if any(isinstance(value, bool) or not isinstance(value, (int, np.integer)) for value in values):
            raise TypeError("Отсчёты временных маркеров должны быть целыми числами.")
        first, second, expected, observed = map(int, values)
        if first < 0 or expected <= 0 or observed <= 0 or second <= first or observed != second - first:
            raise ValueError("Позиции и расстояния временных маркеров противоречат друг другу.")
        drift = float(self.drift_ppm)
        correlations = (float(self.correlation_first), float(self.correlation_second))
        if not np.isfinite(drift) or any(
            not np.isfinite(value) or value < 0 or value > 1 for value in correlations
        ):
            raise ValueError("Clock drift и корреляции маркеров должны быть конечными.")
        object.__setattr__(self, "first_sample", first)
        object.__setattr__(self, "second_sample", second)
        object.__setattr__(self, "expected_separation_samples", expected)
        object.__setattr__(self, "observed_separation_samples", observed)
        object.__setattr__(self, "drift_ppm", drift)
        object.__setattr__(self, "correlation_first", correlations[0])
        object.__setattr__(self, "correlation_second", correlations[1])


@dataclass(frozen=True)
class SweepAnalysis:
    frequencies_hz: np.ndarray
    magnitude_db: np.ndarray
    phase_rad: np.ndarray
    group_delay_ms: np.ndarray
    impulse_response: np.ndarray
    impulse_time_seconds: np.ndarray
    arrival_delay_ms: float
    clock_drift_ppm: float
    timing_markers: TimingMarkers | None

    def __post_init__(self) -> None:
        frequencies = _vector(self.frequencies_hz, "Частотная ось Sweep", 3)
        magnitude = _vector(self.magnitude_db, "АЧХ Sweep", 3)
        phase = _vector(self.phase_rad, "Фаза Sweep", 3)
        group_delay = _vector(self.group_delay_ms, "Групповая задержка Sweep", 3)
        impulse = _vector(self.impulse_response, "Импульсная характеристика")
        impulse_time = _vector(self.impulse_time_seconds, "Временная ось импульса")
        if (
            np.any(frequencies <= 0) or np.any(np.diff(frequencies) <= 0)
            or any(array.shape != frequencies.shape for array in (magnitude, phase, group_delay))
        ):
            raise ValueError("Частотные массивы Sweep должны совпадать по размеру, быть конечными и возрастающими.")
        if (
            impulse.shape != impulse_time.shape
            or (impulse_time.size > 1 and np.any(np.diff(impulse_time) <= 0))
        ):
            raise ValueError("Импульсная характеристика и временная ось имеют несовместимый формат.")
        arrival = float(self.arrival_delay_ms)
        drift = float(self.clock_drift_ppm)
        if not np.isfinite(arrival) or not np.isfinite(drift):
            raise ValueError("Arrival delay и clock drift должны быть конечными.")
        if self.timing_markers is not None and not isinstance(self.timing_markers, TimingMarkers):
            raise TypeError("timing_markers должен быть TimingMarkers или None.")
        for name, value in (
            ("frequencies_hz", frequencies), ("magnitude_db", magnitude),
            ("phase_rad", phase), ("group_delay_ms", group_delay),
            ("impulse_response", impulse), ("impulse_time_seconds", impulse_time),
        ):
            object.__setattr__(self, name, value)
        object.__setattr__(self, "arrival_delay_ms", arrival)
        object.__setattr__(self, "clock_drift_ppm", drift)


@dataclass(frozen=True)
class PhaseAlignment:
    phase_difference_deg: float
    delay_to_add_to_reference_ms: float
    residual_phase_deg: float

    def __post_init__(self) -> None:
        values = tuple(map(float, (
            self.phase_difference_deg, self.delay_to_add_to_reference_ms,
            self.residual_phase_deg,
        )))
        if any(not np.isfinite(value) for value in values):
            raise ValueError("Параметры фазового согласования должны быть конечными.")
        object.__setattr__(self, "phase_difference_deg", values[0])
        object.__setattr__(self, "delay_to_add_to_reference_ms", values[1])
        object.__setattr__(self, "residual_phase_deg", values[2])


@dataclass(frozen=True)
class SweepSumResponse:
    frequencies_hz: np.ndarray
    magnitude_db: np.ndarray
    phase_rad: np.ndarray
    component_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        frequencies = _vector(self.frequencies_hz, "Частотная ось суммы Sweep", 2)
        magnitude = _vector(self.magnitude_db, "АЧХ суммы Sweep", 2)
        phase = _vector(self.phase_rad, "Фаза суммы Sweep", 2)
        components = tuple(self.component_ids)
        if (
            np.any(frequencies <= 0) or np.any(np.diff(frequencies) <= 0)
            or magnitude.shape != frequencies.shape or phase.shape != frequencies.shape
        ):
            raise ValueError("Массивы суммы Sweep должны совпадать по размеру и иметь возрастающую частотную ось.")
        if len(components) < 2 or any(not isinstance(item, str) or not item for item in components):
            raise ValueError("Для когерентной суммы нужны минимум два идентификатора компонентов.")
        if len(set(components)) != len(components):
            raise ValueError("Идентификаторы компонентов суммы Sweep должны быть уникальными.")
        object.__setattr__(self, "frequencies_hz", frequencies)
        object.__setattr__(self, "magnitude_db", magnitude)
        object.__setattr__(self, "phase_rad", phase)
        object.__setattr__(self, "component_ids", components)
