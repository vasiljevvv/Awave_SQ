"""Hardware adapter for full-duplex stereo Sweep capture."""
import threading
import time
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from awavesq.domain.sweep import SweepStimulus


def capture_sweep(
    input_device: int,
    output_device: int,
    stimulus: SweepStimulus,
    *,
    cancel_event: threading.Event | None = None,
    output_directory: str | Path | None = None,
) -> tuple[np.ndarray, Path | None]:
    """Synchronous full-duplex capture: mono microphone input, stereo L/R playback."""
    import sounddevice as sd

    rate = stimulus.sample_rate
    input_info = sd.query_devices(input_device)
    output_info = sd.query_devices(output_device)
    if int(input_info.get("hostapi", -1)) != int(output_info.get("hostapi", -2)):
        raise ValueError("USB-микрофон и стереовыход должны использовать один Host API.")
    if int(output_info.get("max_output_channels", 0)) < 2:
        raise ValueError("Для Sweep необходимы два независимых выходных канала L/R.")
    sd.check_input_settings(device=input_device, samplerate=rate, channels=1, dtype="float32")
    sd.check_output_settings(device=output_device, samplerate=rate, channels=2, dtype="float32")

    recorded: list[np.ndarray] = []
    cursor = 0
    total = stimulus.audio.shape[0]
    callback_warnings: list[str] = []

    def callback(indata, outdata, frames, time_info, status):
        nonlocal cursor
        if status:
            callback_warnings.append(str(status))
        if cancel_event is not None and cancel_event.is_set():
            outdata.fill(0)
            raise sd.CallbackStop
        end = min(total, cursor + frames)
        count = end - cursor
        outdata.fill(0)
        if count > 0:
            outdata[:count, :] = stimulus.audio[cursor:end, :]
        if count < frames:
            outdata[count:, :] = 0
        recorded.append(indata[:, 0].copy())
        cursor = end
        if cursor >= total:
            raise sd.CallbackStop

    capture_timeout = max(10.0, 3.0 * total / rate + 5.0)
    deadline = time.monotonic() + capture_timeout
    with sd.Stream(
        device=(input_device, output_device),
        samplerate=rate,
        channels=(1, 2),
        dtype="float32",
        blocksize=1024,
        callback=callback,
    ) as stream:
        while stream.active and cursor < total:
            if cancel_event is not None and cancel_event.is_set():
                break
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f"Дуплексный аудиопоток Sweep не завершил запись за {capture_timeout:.1f} с."
                )
            sd.sleep(30)
    if cancel_event is not None and cancel_event.is_set():
        raise InterruptedError("Sweep остановлен пользователем.")
    if cursor < total:
        raise RuntimeError(
            f"Аудиопоток Sweep остановился преждевременно: записано {cursor} "
            f"из {total} сэмплов."
        )
    if not recorded:
        raise RuntimeError("Аудиоустройство не вернуло запись Sweep.")
    signal = np.concatenate(recorded).astype(np.float32, copy=False)[:total]
    if callback_warnings:
        raise RuntimeError("Аудиопоток Sweep сообщил предупреждения: " + "; ".join(callback_warnings))
    saved_path = None
    if output_directory is not None:
        folder = Path(output_directory)
        folder.mkdir(parents=True, exist_ok=True)
        saved_path = folder / "sweep_input.wav"
        wavfile.write(saved_path, rate, signal)
    return signal, saved_path
