"""Windows audio input discovery and short diagnostic capture."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import wave

import numpy as np
import sounddevice as sd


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


def list_input_devices() -> list[InputDevice]:
    devices = sd.query_devices()
    host_apis = sd.query_hostapis()
    found: list[InputDevice] = []
    for index, device in enumerate(devices):
        channels = int(device.get("max_input_channels", 0))
        if channels < 1:
            continue
        api_index = int(device.get("hostapi", -1))
        api_name = host_apis[api_index]["name"] if 0 <= api_index < len(host_apis) else "Unknown"
        found.append(InputDevice(
            index=index,
            name=str(device["name"]),
            host_api=str(api_name),
            channels=channels,
            default_samplerate=float(device.get("default_samplerate", 48000.0)),
        ))
    return found


def validate_input(device_index: int, sample_rate: int, channels: int) -> None:
    sd.check_input_settings(
        device=device_index,
        samplerate=sample_rate,
        channels=channels,
        dtype="float32",
    )


def capture_input_test(
    device_index: int,
    sample_rate: int,
    channels: int,
    duration_seconds: float,
    output_path: str | Path,
) -> CaptureReport:
    """Record a short raw input sample and report level/clipping.

    This is an input-path diagnostic, not an SNR measurement: without a known
    acoustic test signal and calibrated SPL, SNR cannot be inferred reliably.
    """
    validate_input(device_index, sample_rate, channels)
    frames = int(round(sample_rate * duration_seconds))
    recording = sd.rec(
        frames,
        samplerate=sample_rate,
        channels=channels,
        dtype="float32",
        device=device_index,
        blocking=True,
    )
    recording = np.asarray(recording, dtype=np.float32)
    if recording.ndim == 1:
        recording = recording[:, None]
    if recording.size == 0 or not np.all(np.isfinite(recording)):
        raise RuntimeError("Аудиоустройство вернуло пустую или некорректную запись.")

    peak = float(np.max(np.abs(recording)))
    rms = float(np.sqrt(np.mean(np.square(recording, dtype=np.float64))))
    peak_dbfs = 20.0 * np.log10(max(peak, 1e-12))
    rms_dbfs = 20.0 * np.log10(max(rms, 1e-12))
    clipped = peak >= 0.999

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(recording, -1.0, 1.0)
    pcm16 = np.asarray(np.round(pcm * 32767.0), dtype="<i2")
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm16.tobytes())

    return CaptureReport(
        path=str(path),
        sample_rate=sample_rate,
        channels=channels,
        duration_seconds=duration_seconds,
        peak_dbfs=peak_dbfs,
        rms_dbfs=rms_dbfs,
        clipped=clipped,
        frames=frames,
    )
