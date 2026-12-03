"""Domain data contracts for audio devices and capture diagnostics."""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class InputDevice:
    index: int
    name: str
    host_api: str
    channels: int
    default_samplerate: float

    def __post_init__(self) -> None:
        if isinstance(self.index, bool) or self.index < 0 or self.channels < 1:
            raise ValueError("Индекс и число входных каналов должны быть допустимыми.")
        if not self.name or not self.host_api:
            raise ValueError("У входного устройства должны быть имя и host API.")
        if not math.isfinite(float(self.default_samplerate)) or self.default_samplerate <= 0:
            raise ValueError("Частота дискретизации входного устройства должна быть положительной.")


@dataclass(frozen=True)
class CaptureReport:
    path: str
    sample_rate: int
    channels: int
    duration_seconds: float
    peak_dbfs: float
    rms_dbfs: float
    clipped: bool
    frames: int

    def __post_init__(self) -> None:
        if not isinstance(self.path, str) or not self.path:
            raise ValueError("Для отчёта записи нужен путь к сохранённому файлу.")
        if self.sample_rate <= 0 or self.channels <= 0 or self.frames <= 0:
            raise ValueError("Параметры записи должны быть положительными.")
        if (
            not math.isfinite(float(self.duration_seconds)) or self.duration_seconds <= 0
            or not math.isfinite(float(self.peak_dbfs))
            or not math.isfinite(float(self.rms_dbfs))
        ):
            raise ValueError("Уровни и длительность записи должны быть конечными.")


@dataclass(frozen=True)
class OutputDevice:
    index: int
    name: str
    host_api: str
    channels: int
    default_samplerate: float

    def __post_init__(self) -> None:
        if isinstance(self.index, bool) or self.index < 0 or self.channels < 1:
            raise ValueError("Индекс и число выходных каналов должны быть допустимыми.")
        if not self.name or not self.host_api:
            raise ValueError("У выходного устройства должны быть имя и host API.")
        if not math.isfinite(float(self.default_samplerate)) or self.default_samplerate <= 0:
            raise ValueError("Частота дискретизации выходного устройства должна быть положительной.")
