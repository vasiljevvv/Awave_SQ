"""MMM capture orchestration across audio, core analysis and persistence."""
from __future__ import annotations
import threading
from pathlib import Path
import numpy as np
from awavesq.domain.calibration import CalibrationCurve
from awavesq.domain.mmm import MmmResult
from awavesq.core.mmm_analysis import analyze_mmm_samples
from awavesq.core.mmm_contracts import MmmAnalysisConfig, MmmCaptureRequest
from awavesq.infrastructure.audio.sounddevice_mmm import SoundDeviceMmmCaptureAdapter
from awavesq.infrastructure.projects.mmm_repository import CsvWavMmmRepository

def capture_mmm(
    input_device: int, output_device: int, sample_rate: int, record_samples: int,
    averages_count: int = 100, level_dbfs: float = -3.0,
    calibration: CalibrationCurve | None = None,
    output_directory: str | Path | None = None,
    cancel_event: threading.Event | None = None,
    normalization_band_hz: tuple[float, float] = (500.0, 1000.0),
) -> tuple[MmmResult, Path, Path]:
    """Capture, analyze and persist one MMM session."""
    calibration_points = ()
    if calibration is not None:
        calibration_points = tuple(
            (float(frequency), float(correction))
            for frequency, correction in zip(calibration.frequencies_hz, calibration.correction_db)
        )
    analysis_config = MmmAnalysisConfig(
        sample_rate_hz=sample_rate, segment_length_samples=65536,
        hop_length_samples=4096, reference_band_hz=tuple(map(float, normalization_band_hz)),
        calibration_points=calibration_points,
    )
    request = MmmCaptureRequest(
        input_device_id=str(input_device), output_device_id=str(output_device),
        record_samples=record_samples, averages_count=averages_count,
        stimulus_peak_dbfs=level_dbfs, analysis_config=analysis_config,
    )
    captured = SoundDeviceMmmCaptureAdapter(cancel_event).capture(request)
    analysis = analyze_mmm_samples(captured.input_samples, captured.output_reference_samples, analysis_config)
    if analysis.segments_averaged != averages_count:
        raise RuntimeError(
            f"Ожидалось {averages_count} усреднений, фактически получено {analysis.segments_averaged}."
        )
    result = MmmResult(
        frequencies_hz=np.asarray(analysis.frequencies_hz, dtype=float),
        raw_response_db=np.asarray(analysis.raw_response_db, dtype=float),
        calibrated_response_db=np.asarray(analysis.calibrated_response_db, dtype=float),
        normalized_response_db=np.asarray(analysis.normalized_response_db, dtype=float),
        input_recording=np.asarray(captured.input_samples, dtype=np.float32),
        output_reference=np.asarray(captured.output_reference_samples, dtype=np.float32),
        sample_rate=sample_rate, duration_seconds=captured.duration_seconds,
        segments_averaged=analysis.segments_averaged, output_peak=captured.output_peak,
        input_peak=captured.input_peak, input_rms=captured.input_rms,
        callback_warnings=captured.callback_warnings,
        normalization_band_hz=tuple(map(float, normalization_band_hz)),
    )
    wav_path, csv_path = CsvWavMmmRepository(output_directory).save_mmm(
        captured, analysis, metadata={"normalization_band_hz": normalization_band_hz}
    )
    return result, wav_path, csv_path
