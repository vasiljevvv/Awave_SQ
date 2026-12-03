"""Atomic filesystem persistence for MMM capture and analysis artifacts."""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
from typing import Mapping
from uuid import uuid4

import numpy as np
from scipy.io import wavfile

from awavesq.core.mmm_analysis import MmmAnalysisResult
from awavesq.core.mmm_ports import MmmCapturedAudio
from awavesq.infrastructure.paths import user_data_dir


class CsvWavMmmRepository:
    """Persist paired capture, response CSV and capture metadata sidecar."""

    def __init__(self, output_directory: str | Path | None = None) -> None:
        self._root = (
            Path(output_directory).expanduser().resolve()
            if output_directory is not None
            else (user_data_dir() / "Measurements" / "MMM").resolve()
        )

    def save_mmm(
        self,
        captured_audio: MmmCapturedAudio[np.ndarray],
        analysis: MmmAnalysisResult,
        metadata: Mapping[str, object] | None = None,
    ) -> tuple[Path, Path]:
        sample_rate = int(captured_audio.sample_rate_hz)
        incoming = np.asarray(captured_audio.input_samples, dtype=np.float32)
        outgoing = np.asarray(captured_audio.output_reference_samples, dtype=np.float32)
        if (
            sample_rate <= 0 or incoming.ndim != 1 or outgoing.shape != incoming.shape
            or incoming.size < 1 or np.any(~np.isfinite(incoming))
            or np.any(~np.isfinite(outgoing))
        ):
            raise ValueError("Запись MMM должна содержать конечные согласованные моно-сигналы.")
        if int(analysis.sample_rate_hz) != sample_rate:
            raise ValueError("Частота анализа MMM не совпадает с частотой записанного сигнала.")
        duration = float(captured_audio.duration_seconds)
        expected_duration = incoming.size / sample_rate
        if not np.isfinite(duration) or abs(duration - expected_duration) > 1.0 / sample_rate:
            raise ValueError("Длительность MMM не совпадает с длиной записанных сигналов.")
        frequencies = np.asarray(analysis.frequencies_hz, dtype=float)
        response_arrays = (
            np.asarray(analysis.raw_response_db, dtype=float),
            np.asarray(analysis.calibrated_response_db, dtype=float),
            np.asarray(analysis.normalized_response_db, dtype=float),
        )
        if (
            frequencies.ndim != 1 or frequencies.size < 3
            or any(values.shape != frequencies.shape for values in response_arrays)
            or np.any(~np.isfinite(frequencies)) or np.any(frequencies <= 0)
            or np.any(np.diff(frequencies) <= 0)
            or any(np.any(~np.isfinite(values)) for values in response_arrays)
        ):
            raise ValueError("Анализ MMM содержит несовместимые или неконечные массивы.")

        self._root.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f") + "_" + uuid4().hex[:8]
        wav_path = self._root / f"MMM_{stamp}.wav"
        csv_path = self._root / f"MMM_{stamp}.csv"
        metadata_path = self._root / f"MMM_{stamp}.json"
        token = uuid4().hex
        wav_temp = self._root / f".MMM_{token}.tmp.wav"
        csv_temp = self._root / f".MMM_{token}.tmp.csv"
        metadata_temp = self._root / f".MMM_{token}.tmp.json"
        created: list[Path] = []
        stereo = np.column_stack((outgoing, incoming)).astype(np.float32, copy=False)
        table = np.column_stack((frequencies, *response_arrays))
        payload = {
            "format_version": 1,
            "sample_rate_hz": sample_rate,
            "duration_seconds": duration,
            "segments_averaged": int(analysis.segments_averaged),
            "normalization_band_hz": list(analysis.normalization_band_hz),
            "reference_level_db": float(analysis.normalization_reference_level_db),
            "input_peak": float(captured_audio.input_peak),
            "output_peak": float(captured_audio.output_peak),
            "input_rms": float(captured_audio.input_rms),
            "callback_warnings": list(captured_audio.callback_warnings),
            "metadata": dict(metadata or {}),
        }
        try:
            wavfile.write(str(wav_temp), sample_rate, stereo)
            np.savetxt(
                csv_temp, table, delimiter=",",
                header="Frequency_Hz,Raw_transfer_dB,Calibrated_transfer_dB,Normalized_response_dB",
                comments="", fmt="%.8g",
            )
            metadata_temp.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False),
                encoding="utf-8",
            )
            for temporary, final in (
                (wav_temp, wav_path), (csv_temp, csv_path), (metadata_temp, metadata_path),
            ):
                temporary.replace(final)
                created.append(final)
        except Exception:
            for path in created:
                path.unlink(missing_ok=True)
            raise
        finally:
            for path in (wav_temp, csv_temp, metadata_temp):
                path.unlink(missing_ok=True)
        return wav_path, csv_path
