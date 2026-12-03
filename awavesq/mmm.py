"""Windows duplex audio capture and analysis for MMM."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import threading
from scipy.io import wavfile

import numpy as np
import sounddevice as sd

from .calibration import CalibrationCurve
from .core.mmm import (MmmResult, analyze_mmm_recording, generate_periodic_pink_noise,
                       reference_band_for_speaker)


@dataclass(frozen=True)
class OutputDevice:
    index: int
    name: str
    host_api: str
    channels: int
    default_samplerate: float


def list_output_devices() -> list[OutputDevice]:
    devices = sd.query_devices()
    host_apis = sd.query_hostapis()
    found: list[OutputDevice] = []
    for index, device in enumerate(devices):
        channels = int(device.get("max_output_channels", 0))
        if channels < 1:
            continue
        api_index = int(device.get("hostapi", -1))
        api_name = host_apis[api_index]["name"] if 0 <= api_index < len(host_apis) else "Unknown"
        found.append(OutputDevice(
            index=index,
            name=str(device["name"]),
            host_api=str(api_name),
            channels=channels,
            default_samplerate=float(device.get("default_samplerate", 48000.0)),
        ))
    return found


def capture_mmm(
    input_device: int,
    output_device: int,
    sample_rate: int,
    record_samples: int,
    averages_count: int = 100,
    level_dbfs: float = -3.0,
    calibration: CalibrationCurve | None = None,
    output_directory: str | Path | None = None,
    cancel_event: threading.Event | None = None,
    normalization_band_hz: tuple[float, float] = (500.0, 1000.0),
) -> tuple[MmmResult, Path, Path]:
    """Play periodic pink noise and capture mono microphone input simultaneously."""
    if record_samples < sample_rate or record_samples > sample_rate * 600:
        raise ValueError("Длина записи должна составлять от 1 до 600 секунд в сэмплах.")
    if not 2 <= averages_count <= 500:
        raise ValueError("Число усреднений должно быть от 2 до 500.")
    segment_length, hop_length = 65536, 4096
    required_samples = segment_length + (averages_count - 1) * hop_length
    if record_samples < required_samples:
        raise ValueError(
            f"Для {averages_count} усреднений требуется не менее {required_samples} сэмплов "
            f"({required_samples / sample_rate:.1f} с при {sample_rate} Hz)."
        )
    input_info = sd.query_devices(input_device)
    output_info = sd.query_devices(output_device)
    if int(input_info.get("hostapi", -1)) != int(output_info.get("hostapi", -2)):
        raise ValueError(
            "Для синхронного MMM выберите микрофон и выходное устройство "
            "через один и тот же аудиодрайвер/Host API (например, оба WASAPI)."
        )
    sd.check_input_settings(device=input_device, samplerate=sample_rate, channels=1, dtype="float32")
    sd.check_output_settings(device=output_device, samplerate=sample_rate, channels=1, dtype="float32")

    stimulus = generate_periodic_pink_noise(sample_rate, level_dbfs=level_dbfs)
    total_frames = int(required_samples)
    captured_in: list[np.ndarray] = []
    captured_out: list[np.ndarray] = []
    warnings: list[str] = []
    cursor = 0
    completed = 0

    def callback(indata, outdata, frames, time_info, status):
        nonlocal cursor, completed
        if status:
            warnings.append(str(status))
        if cancel_event is not None and cancel_event.is_set():
            outdata.fill(0)
            raise sd.CallbackStop
        indices = (np.arange(frames) + cursor) % stimulus.size
        block = stimulus[indices]
        outdata[:, 0] = block
        captured_in.append(indata[:, 0].copy())
        captured_out.append(block.copy())
        cursor = (cursor + frames) % stimulus.size
        completed += frames
        if completed >= total_frames:
            outdata[max(0, total_frames - (completed - frames)):, 0] = 0
            raise sd.CallbackStop

    with sd.Stream(
        device=(input_device, output_device),
        samplerate=sample_rate,
        channels=(1, 1),
        dtype="float32",
        blocksize=1024,
        callback=callback,
    ):
        while True:
            if cancel_event is not None and cancel_event.is_set():
                break
            if completed >= total_frames:
                break
            sd.sleep(50)

    if cancel_event is not None and cancel_event.is_set():
        raise InterruptedError("Измерение MMM остановлено пользователем.")
    if not captured_in or not captured_out:
        raise RuntimeError("Аудиоустройство не вернуло измерительную запись.")

    incoming = np.concatenate(captured_in).astype(np.float32, copy=False)[:total_frames]
    outgoing = np.concatenate(captured_out).astype(np.float32, copy=False)[:total_frames]
    frequencies, raw, normalized, segments = analyze_mmm_recording(
        incoming, outgoing, sample_rate, calibration,
        segment_length=segment_length, hop_length=hop_length,
        reference_band_hz=normalization_band_hz,
    )
    if segments != averages_count:
        raise RuntimeError(
            f"Ожидалось {averages_count} усреднений, фактически получено {segments}."
        )
    calibrated = raw.copy()
    if calibration is not None:
        calibrated += calibration.correction_at(frequencies)

    result = MmmResult(
        frequencies_hz=frequencies,
        raw_response_db=raw,
        calibrated_response_db=calibrated,
        normalized_response_db=normalized,
        input_recording=incoming,
        output_reference=outgoing,
        sample_rate=sample_rate,
        duration_seconds=len(incoming) / sample_rate,
        segments_averaged=segments,
        output_peak=float(np.max(np.abs(outgoing))),
        input_peak=float(np.max(np.abs(incoming))),
        input_rms=float(np.sqrt(np.mean(incoming.astype(np.float64) ** 2))),
        callback_warnings=tuple(warnings),
        normalization_band_hz=tuple(map(float, normalization_band_hz)),
    )

    root = Path(output_directory) if output_directory else Path.home() / "AppData" / "Local" / "AwaveSQ" / "Measurements" / "MMM"
    root.mkdir(parents=True, exist_ok=True)
    from datetime import datetime
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    wav_path = root / f"MMM_{stamp}.wav"
    csv_path = root / f"MMM_{stamp}.csv"
    stereo = np.column_stack((outgoing, incoming)).astype(np.float32, copy=False)
    wavfile.write(str(wav_path), sample_rate, stereo)
    table = np.column_stack((frequencies, raw, calibrated, normalized))
    np.savetxt(
        csv_path, table, delimiter=",",
        header="Frequency_Hz,Raw_transfer_dB,Calibrated_transfer_dB,Normalized_response_dB",
        comments="", fmt="%.8g",
    )
    return result, wav_path, csv_path
