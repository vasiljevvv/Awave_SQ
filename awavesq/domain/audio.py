"""Domain data contracts for audio devices and capture diagnostics."""
from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True)
class InputDevice:
    index: int
    name: str
    host_api: str
    channels: int
    default_samplerate: float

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

@dataclass(frozen=True)
class OutputDevice:
    index: int
    name: str
    host_api: str
    channels: int
    default_samplerate: float
