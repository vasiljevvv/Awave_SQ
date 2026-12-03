"""PortAudio-backed MMM capture adapter.

This is infrastructure code: device APIs and callback mechanics stay outside
the numerical analysis core.
"""
from __future__ import annotations

import threading
import time
import numpy as np
import sounddevice as sd

from ...core.mmm_contracts import MmmCaptureRequest
from ...core.mmm_ports import MmmCapturedAudio


def query_output_devices() -> list[dict[str, object]]:
    """Return output-capable PortAudio devices as plain data."""
    devices = sd.query_devices()
    host_apis = sd.query_hostapis()
    found: list[dict[str, object]] = []
    for index, device in enumerate(devices):
        channels = int(device.get("max_output_channels", 0))
        if channels < 1:
            continue
        api_index = int(device.get("hostapi", -1))
        api_name = host_apis[api_index]["name"] if 0 <= api_index < len(host_apis) else "Unknown"
        found.append({
            "index": index,
            "name": str(device["name"]),
            "host_api": str(api_name),
            "channels": channels,
            "default_samplerate": float(device.get("default_samplerate", 48000.0)),
        })
    return found


def generate_periodic_pink_noise(
    sample_rate: int,
    duration_seconds: float = 65536 / 48000,
    level_dbfs: float = -3.0,
    seed: int = 20261202,
) -> np.ndarray:
    """Create the established 65536-sample periodic pink-noise stimulus."""
    if sample_rate < 8000:
        raise ValueError("Частота дискретизации должна быть не ниже 8 кГц.")
    if not -30.0 <= level_dbfs <= -0.1:
        raise ValueError("Пиковый уровень шума должен быть от -30 до -0,1 dBFS.")
    count = 65536
    rng = np.random.default_rng(seed)
    spectrum = np.fft.rfft(rng.standard_normal(count))
    frequencies = np.fft.rfftfreq(count, 1.0 / sample_rate)
    weights = np.zeros_like(frequencies)
    weights[1:] = 1.0 / np.sqrt(frequencies[1:])
    spectrum *= weights
    noise = np.fft.irfft(spectrum, n=count)
    noise -= np.mean(noise)
    peak = float(np.max(np.abs(noise)))
    if peak <= 0 or not np.isfinite(peak):
        raise RuntimeError("Не удалось сформировать тестовый сигнал.")
    noise *= (10.0 ** (level_dbfs / 20.0)) / peak
    return np.asarray(noise, dtype=np.float32)


class SoundDeviceMmmCaptureAdapter:
    """Synchronous full-duplex mono capture using sounddevice/PortAudio."""

    def __init__(self, cancel_event: threading.Event | None = None) -> None:
        self._cancel_event = cancel_event

    def capture(self, request: MmmCaptureRequest) -> MmmCapturedAudio[np.ndarray]:
        sample_rate = request.analysis_config.sample_rate_hz
        segment_length = request.analysis_config.segment_length_samples
        hop_length = request.analysis_config.hop_length_samples
        required_samples = segment_length + (request.averages_count - 1) * hop_length

        input_device = int(request.input_device_id)
        output_device = int(request.output_device_id)
        input_info = sd.query_devices(input_device)
        output_info = sd.query_devices(output_device)
        if int(input_info.get("hostapi", -1)) != int(output_info.get("hostapi", -2)):
            raise ValueError(
                "Для синхронного MMM выберите микрофон и выходное устройство "
                "через один и тот же аудиодрайвер/Host API (например, оба WASAPI)."
            )
        sd.check_input_settings(
            device=input_device, samplerate=sample_rate, channels=1, dtype="float32"
        )
        sd.check_output_settings(
            device=output_device, samplerate=sample_rate, channels=1, dtype="float32"
        )

        stimulus = generate_periodic_pink_noise(
            sample_rate, level_dbfs=request.stimulus_peak_dbfs
        )
        captured_in: list[np.ndarray] = []
        captured_out: list[np.ndarray] = []
        warnings: list[str] = []
        cursor = 0
        completed = 0

        def callback(indata, outdata, frames, time_info, status):
            nonlocal cursor, completed
            if status:
                warnings.append(str(status))
            if self._cancel_event is not None and self._cancel_event.is_set():
                outdata.fill(0)
                raise sd.CallbackStop
            indices = (np.arange(frames) + cursor) % stimulus.size
            block = stimulus[indices]
            outdata[:, 0] = block
            captured_in.append(indata[:, 0].copy())
            captured_out.append(block.copy())
            cursor = (cursor + frames) % stimulus.size
            completed += frames
            if completed >= required_samples:
                outdata[max(0, required_samples - (completed - frames)):, 0] = 0
                raise sd.CallbackStop

        capture_timeout = max(10.0, 3.0 * required_samples / sample_rate + 5.0)
        deadline = time.monotonic() + capture_timeout
        with sd.Stream(
            device=(input_device, output_device),
            samplerate=sample_rate,
            channels=(1, 1),
            dtype="float32",
            blocksize=1024,
            callback=callback,
        ) as stream:
            while stream.active and completed < required_samples:
                if self._cancel_event is not None and self._cancel_event.is_set():
                    break
                if time.monotonic() >= deadline:
                    raise TimeoutError(
                        f"Дуплексный аудиопоток MMM не завершил запись за {capture_timeout:.1f} с."
                    )
                sd.sleep(50)

        if self._cancel_event is not None and self._cancel_event.is_set():
            raise InterruptedError("Измерение MMM остановлено пользователем.")
        if completed < required_samples:
            raise RuntimeError(
                f"Аудиопоток MMM остановился преждевременно: получено {completed} "
                f"из {required_samples} сэмплов."
            )
        if not captured_in or not captured_out:
            raise RuntimeError("Аудиоустройство не вернуло измерительную запись.")

        incoming = np.concatenate(captured_in).astype(np.float32, copy=False)[:required_samples]
        outgoing = np.concatenate(captured_out).astype(np.float32, copy=False)[:required_samples]
        return MmmCapturedAudio(
            input_samples=incoming,
            output_reference_samples=outgoing,
            sample_rate_hz=sample_rate,
            duration_seconds=len(incoming) / sample_rate,
            input_peak=float(np.max(np.abs(incoming))),
            output_peak=float(np.max(np.abs(outgoing))),
            input_rms=float(np.sqrt(np.mean(incoming.astype(np.float64) ** 2))),
            callback_warnings=tuple(warnings),
        )
