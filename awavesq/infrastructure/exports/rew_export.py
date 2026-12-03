"""Export MMM measurements as an auditable REW comparison package."""
from __future__ import annotations

from io import BytesIO
import json
from pathlib import Path
from uuid import uuid4
import zipfile

import numpy as np
from scipy.io import wavfile

from awavesq.domain.mmm import MmmResult


def _float_wav_bytes(sample_rate: int, samples: np.ndarray) -> bytes:
    """Encode unscaled IEEE-float32 WAV data without normalization."""
    if isinstance(sample_rate, bool) or int(sample_rate) <= 0:
        raise ValueError("Частота дискретизации WAV должна быть положительной.")
    buffer = BytesIO()
    data = np.asarray(samples, dtype=np.float32)
    if data.ndim not in (1, 2):
        raise ValueError("WAV export supports mono or multichannel audio only.")
    if not np.all(np.isfinite(data)):
        raise ValueError("Нельзя экспортировать WAV: обнаружены NaN или бесконечные значения.")
    wavfile.write(buffer, int(sample_rate), data)
    return buffer.getvalue()


def _response_text(frequencies: np.ndarray, magnitude_db: np.ndarray) -> str:
    """Two-column frequency/magnitude text; intentionally contains no fake phase."""
    mask = (np.isfinite(frequencies) & np.isfinite(magnitude_db)
            & (frequencies >= 20.0) & (frequencies <= 20000.0))
    if not np.any(mask):
        raise ValueError("Нет конечных точек АЧХ в диапазоне 20 Гц–20 кГц.")
    lines = ["* AwaveSQ MMM magnitude-only response; no phase data",
             "* Frequency_Hz    Level_dB"]
    lines.extend(f"{f:.8g}\t{v:.8f}" for f, v in zip(frequencies[mask], magnitude_db[mask]))
    return "\n".join(lines) + "\n"


def export_mmm_rew(result: MmmResult, destination: str | Path,
                   metadata: dict | None = None,
                   calibration_file: str | Path | None = None) -> Path:
    """Write a ZIP containing synchronized raw audio, response text and metadata."""
    destination = Path(destination).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(f".{destination.stem}.{uuid4().hex}.tmp.zip")
    if metadata is not None and not isinstance(metadata, dict):
        raise TypeError("Метаданные REW-экспорта должны быть словарём.")
    mic = np.asarray(result.input_recording, dtype=np.float32).reshape(-1)
    reference = np.asarray(result.output_reference, dtype=np.float32).reshape(-1)
    if mic.size != reference.size or mic.size == 0:
        raise ValueError("Синхронные каналы записи имеют разную длину или пусты.")
    stereo = np.column_stack((reference, mic)).astype(np.float32, copy=False)
    files: dict[str, bytes] = {
        "audio/recording_stereo_float32.wav": _float_wav_bytes(result.sample_rate, stereo),
        "audio/stimulus_output_float32.wav": _float_wav_bytes(result.sample_rate, reference),
        "audio/microphone_input_float32.wav": _float_wav_bytes(result.sample_rate, mic),
        "response/response_raw_20Hz-20kHz.txt": _response_text(result.frequencies_hz, result.raw_response_db).encode("utf-8"),
        "response/response_calibrated_20Hz-20kHz.txt": _response_text(result.frequencies_hz, result.calibrated_response_db).encode("utf-8"),
        "response/response_normalized_20Hz-20kHz.txt": _response_text(result.frequencies_hz, result.normalized_response_db).encode("utf-8"),
    }
    details = dict(metadata or {})
    details.update({
        "application": "AwaveSQ", "measurement_mode": "MMM", "export_format_version": 1,
        "sample_rate_hz": int(result.sample_rate), "duration_seconds": float(result.duration_seconds),
        "sample_count": int(mic.size),
        "audio_encoding": "WAV IEEE float32; unscaled; no normalization or lossy processing",
        "stereo_channel_order": {"channel_1": "digital pink-noise stimulus sent to selected output",
                                 "channel_2": "raw mono microphone input"},
        "response": {"kind": "magnitude-only power-spectrum ratio", "phase_available": False,
                     "impulse_response_available": False, "segments_averaged": int(result.segments_averaged),
                     "normalization_band_hz": [float(result.normalization_band_hz[0]), float(result.normalization_band_hz[1])],
                     "raw_response": "input/output transfer magnitude before microphone calibration",
                     "calibrated_response": "raw response plus selected microphone calibration",
                     "normalized_response": (
                         "calibrated response offset by median "
                         f"{result.normalization_band_hz[0]:g}-{result.normalization_band_hz[1]:g} Hz"
                     ),
                     "frequency_range_export_hz": [20, 20000]},
        "levels": {"stimulus_peak_dbfs": float(20 * np.log10(max(result.output_peak, 1e-15))),
                   "microphone_peak_dbfs": float(20 * np.log10(max(result.input_peak, 1e-15))),
                   "microphone_rms_dbfs": float(20 * np.log10(max(result.input_rms, 1e-15)))},
        "audio_callback_warnings": list(result.callback_warnings),
        "important": ("This MMM package is not an impulse response. Do not import its WAV as an IR or infer phase/delay from it. Response text files contain frequency and magnitude only; no phase column is fabricated.")
    })
    files["metadata.json"] = (json.dumps(details, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    if calibration_file:
        cal_path = Path(calibration_file)
        if cal_path.is_file():
            files[f"calibration/{cal_path.name}"] = cal_path.read_bytes()
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, payload in files.items():
                archive.writestr(name, payload)
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination
