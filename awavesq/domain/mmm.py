"""Domain contracts and policies for MMM measurements."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def _readonly_vector(value, name: str, minimum_size: int = 1) -> np.ndarray:
    array = np.array(value, dtype=float, copy=True)
    if array.ndim != 1 or array.size < minimum_size:
        raise ValueError(f"{name} должен быть одномерным массивом минимум из {minimum_size} точек.")
    if np.any(~np.isfinite(array)):
        raise ValueError(f"{name} содержит NaN/Inf.")
    array.setflags(write=False)
    return array


@dataclass(frozen=True)
class MmmResult:
    frequencies_hz: np.ndarray
    raw_response_db: np.ndarray
    calibrated_response_db: np.ndarray
    normalized_response_db: np.ndarray
    input_recording: np.ndarray
    output_reference: np.ndarray
    sample_rate: int
    duration_seconds: float
    segments_averaged: int
    output_peak: float
    input_peak: float
    input_rms: float
    callback_warnings: tuple[str, ...]
    normalization_band_hz: tuple[float, float] = (500.0, 1000.0)

    def __post_init__(self) -> None:
        frequencies = _readonly_vector(self.frequencies_hz, "Частотная ось MMM", 3)
        if np.any(frequencies < 0) or np.any(np.diff(frequencies) <= 0):
            raise ValueError("Частоты MMM должны быть неотрицательными и строго возрастающими.")
        responses = (
            _readonly_vector(self.raw_response_db, "Исходная АЧХ MMM", 3),
            _readonly_vector(self.calibrated_response_db, "Калиброванная АЧХ MMM", 3),
            _readonly_vector(self.normalized_response_db, "Нормированная АЧХ MMM", 3),
        )
        if any(response.shape != frequencies.shape for response in responses):
            raise ValueError("Все массивы АЧХ MMM должны совпадать по размеру с частотной осью.")
        recording = _readonly_vector(self.input_recording, "Запись микрофона")
        reference = _readonly_vector(self.output_reference, "Опорный сигнал")
        if recording.shape != reference.shape:
            raise ValueError("Запись микрофона и опорный сигнал должны иметь одинаковую длину.")
        if isinstance(self.sample_rate, bool) or int(self.sample_rate) < 8000:
            raise ValueError("Частота дискретизации MMM должна быть не ниже 8000 Hz.")
        rate = int(self.sample_rate)
        duration = float(self.duration_seconds)
        expected_duration = recording.size / rate
        if not np.isfinite(duration) or duration <= 0 or abs(duration - expected_duration) > 1.0 / rate:
            raise ValueError("Длительность MMM не соответствует длине записи и частоте дискретизации.")
        if isinstance(self.segments_averaged, bool) or int(self.segments_averaged) < 1:
            raise ValueError("Число усреднённых сегментов MMM должно быть положительным.")
        peaks = (float(self.output_peak), float(self.input_peak), float(self.input_rms))
        if any(not np.isfinite(value) or value < 0 for value in peaks):
            raise ValueError("Пиковые и RMS-уровни MMM должны быть конечными и неотрицательными.")
        low, high = map(float, self.normalization_band_hz)
        if not np.isfinite(low) or not np.isfinite(high) or not 0 < low < high:
            raise ValueError("Опорная полоса MMM имеет некорректные границы.")
        warnings = tuple(self.callback_warnings)
        if any(not isinstance(item, str) for item in warnings):
            raise TypeError("Предупреждения аудиоколбэка должны быть строками.")
        object.__setattr__(self, "frequencies_hz", frequencies)
        object.__setattr__(self, "raw_response_db", responses[0])
        object.__setattr__(self, "calibrated_response_db", responses[1])
        object.__setattr__(self, "normalized_response_db", responses[2])
        object.__setattr__(self, "input_recording", recording)
        object.__setattr__(self, "output_reference", reference)
        object.__setattr__(self, "sample_rate", rate)
        object.__setattr__(self, "duration_seconds", duration)
        object.__setattr__(self, "segments_averaged", int(self.segments_averaged))
        object.__setattr__(self, "output_peak", peaks[0])
        object.__setattr__(self, "input_peak", peaks[1])
        object.__setattr__(self, "input_rms", peaks[2])
        object.__setattr__(self, "callback_warnings", warnings)
        object.__setattr__(self, "normalization_band_hz", (low, high))


def reference_band_for_speaker(speaker_id: str | None) -> tuple[float, float]:
    """Choose a sensible MMM shape reference band inside typical driver passbands."""
    if str(speaker_id or "").startswith("mid_"):
        return (150.0, 300.0)
    if str(speaker_id or "") == "sub":
        return (30.0, 60.0)
    return (500.0, 1000.0)
