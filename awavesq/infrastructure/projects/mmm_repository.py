"""Filesystem repository for MMM capture and analysis artifacts."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Mapping
import numpy as np
from scipy.io import wavfile

from ...core.mmm_analysis import MmmAnalysisResult
from ...core.mmm_ports import MmmCapturedAudio


class CsvWavMmmRepository:
    """Persist the paired capture as stereo WAV and the response as CSV."""

    def __init__(self, output_directory: str | Path | None = None) -> None:
        self._root = (
            Path(output_directory)
            if output_directory is not None
            else Path.home() / "AppData" / "Local" / "AwaveSQ" / "Measurements" / "MMM"
        )

    def save_mmm(
        self,
        captured_audio: MmmCapturedAudio[np.ndarray],
        analysis: MmmAnalysisResult,
        metadata: Mapping[str, object] | None = None,
    ) -> tuple[Path, Path]:
        self._root.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        wav_path = self._root / f"MMM_{stamp}.wav"
        csv_path = self._root / f"MMM_{stamp}.csv"

        stereo = np.column_stack((
            captured_audio.output_reference_samples,
            captured_audio.input_samples,
        )).astype(np.float32, copy=False)
        wavfile.write(str(wav_path), captured_audio.sample_rate_hz, stereo)

        table = np.column_stack((
            analysis.frequencies_hz,
            analysis.raw_response_db,
            analysis.calibrated_response_db,
            analysis.normalized_response_db,
        ))
        np.savetxt(
            csv_path,
            table,
            delimiter=",",
            header="Frequency_Hz,Raw_transfer_dB,Calibrated_transfer_dB,Normalized_response_dB",
            comments="",
            fmt="%.8g",
        )
        return wav_path, csv_path
