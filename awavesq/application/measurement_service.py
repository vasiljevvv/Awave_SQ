"""UI-independent application service for measurement workflows."""
from __future__ import annotations

import threading
from pathlib import Path

import numpy as np

from awavesq.application.ports import MeasurementPort
from awavesq.domain.audio import CaptureReport, InputDevice, OutputDevice
from awavesq.domain.calibration import CalibrationCurve
from awavesq.domain.mmm import MmmResult
from awavesq.domain.sweep import SweepAnalysis, SweepStimulus


class MeasurementService:
    """Use-case boundary over injected audio and measurement adapters."""

    def __init__(self, port: MeasurementPort):
        self._port = port

    def capture_input_test(self, device_index: int, sample_rate: int, channels: int,
                           duration_seconds: float, output_path: str | Path) -> CaptureReport:
        return self._port.capture_input_test(
            device_index, sample_rate, channels, duration_seconds, output_path
        )

    def list_input_devices(self) -> list[InputDevice]:
        return self._port.list_input_devices()

    def capture_mmm(
        self, input_device: int, output_device: int, sample_rate: int,
        record_samples: int, averages_count: int = 100, level_dbfs: float = -3.0,
        calibration: CalibrationCurve | None = None,
        output_directory: str | Path | None = None,
        cancel_event: threading.Event | None = None,
        normalization_band_hz: tuple[float, float] = (500.0, 1000.0),
    ) -> tuple[MmmResult, Path, Path]:
        return self._port.capture_mmm(
            input_device, output_device, sample_rate, record_samples,
            averages_count, level_dbfs, calibration, output_directory,
            cancel_event, normalization_band_hz,
        )

    def list_output_devices(self) -> list[OutputDevice]:
        return self._port.list_output_devices()

    def reference_band_for_speaker(self, speaker_id: str | None) -> tuple[float, float]:
        return self._port.reference_band_for_speaker(speaker_id)

    def capture_sweep(
        self, input_device: int, output_device: int, stimulus: SweepStimulus, *,
        cancel_event: threading.Event | None = None,
        output_directory: str | Path | None = None,
    ) -> tuple[np.ndarray, Path | None]:
        return self._port.capture_sweep(
            input_device, output_device, stimulus,
            cancel_event=cancel_event, output_directory=output_directory,
        )

    def analyze_sweep_recording(
        self, recording: np.ndarray, stimulus: SweepStimulus, *,
        max_drift_ppm: float = 5000.0,
    ) -> SweepAnalysis:
        return self._port.analyze_sweep_recording(
            recording, stimulus, max_drift_ppm=max_drift_ppm
        )

    def load_sweep_analysis(self, directory: str | Path) -> SweepAnalysis:
        return self._port.load_sweep_analysis(directory)

    def load_frequency_response(self, path: str | Path) -> tuple[np.ndarray, np.ndarray]:
        return self._port.load_frequency_response(path)

    def save_sweep_analysis(
        self, directory: str | Path, speaker_id: str, step_name: str,
        sample_rate: int, stimulus: SweepStimulus, wav_path: str | Path,
        analysis: SweepAnalysis,
    ) -> dict[str, Any]:
        return self._port.save_sweep_analysis(
            directory, speaker_id, step_name, sample_rate, stimulus, wav_path, analysis
        )
