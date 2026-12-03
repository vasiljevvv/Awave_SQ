"""Validated and crash-safe persistence for completed Sweep analyses."""
from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import numpy as np

from awavesq.domain.sweep import SweepAnalysis, SweepStimulus, TimingMarkers


def load_sweep_analysis(directory: str | Path) -> SweepAnalysis:
    """Reload a completed Sweep analysis, including legacy fixed-name archives."""
    folder = Path(directory)
    metadata = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
    if not isinstance(metadata, dict):
        raise ValueError("Манифест Sweep должен содержать JSON-объект.")
    version = metadata.get("format_version", 0)
    if version not in (0, 1):
        raise ValueError(f"Версия формата Sweep не поддерживается: {version}.")
    archive_name = metadata.get("analysis_file", "sweep_analysis.npz")
    if not isinstance(archive_name, str) or Path(archive_name).name != archive_name:
        raise ValueError("Имя файла анализа Sweep содержит недопустимый путь.")
    archive_path = (folder / archive_name).resolve()
    if not archive_path.is_relative_to(folder.resolve()):
        raise ValueError("Файл анализа Sweep выходит за пределы папки измерения.")
    with np.load(archive_path, allow_pickle=False) as archive:
        frequencies = np.asarray(archive["frequencies_hz"], dtype=float)
        magnitude = np.asarray(archive["magnitude_db"], dtype=float)
        phase = np.asarray(archive["phase_rad"], dtype=float)
        group_delay = (
            np.asarray(archive["group_delay_ms"], dtype=float)
            if "group_delay_ms" in archive else np.zeros_like(phase)
        )
        impulse = np.asarray(archive["impulse_response"], dtype=float)
        times = np.asarray(archive["impulse_time_seconds"], dtype=float)
    marker_keys = (
        "marker_first_sample", "marker_second_sample",
        "marker_expected_separation_samples", "marker_observed_separation_samples",
    )
    if all(key in metadata for key in marker_keys):
        markers = TimingMarkers(
            first_sample=int(metadata["marker_first_sample"]),
            second_sample=int(metadata["marker_second_sample"]),
            expected_separation_samples=int(metadata["marker_expected_separation_samples"]),
            observed_separation_samples=int(metadata["marker_observed_separation_samples"]),
            drift_ppm=float(metadata["clock_drift_ppm"]),
            correlation_first=float(metadata.get("marker_correlation_first", 0.0)),
            correlation_second=float(metadata.get("marker_correlation_second", 0.0)),
        )
    else:
        markers = None
    return SweepAnalysis(
        frequencies_hz=frequencies,
        magnitude_db=magnitude,
        phase_rad=phase,
        group_delay_ms=group_delay,
        impulse_response=impulse,
        impulse_time_seconds=times,
        arrival_delay_ms=float(metadata["arrival_delay_ms"]),
        clock_drift_ppm=float(metadata["clock_drift_ppm"]),
        timing_markers=markers,
    )


def save_sweep_analysis(
    directory: str | Path, speaker_id: str, step_name: str,
    sample_rate: int, stimulus: SweepStimulus, wav_path: str | Path,
    analysis: SweepAnalysis,
) -> dict:
    """Persist versioned analysis artifacts and atomically publish metadata last."""
    if not speaker_id or not step_name:
        raise ValueError("Для сохранения Sweep нужны идентификатор динамика и этап.")
    if int(sample_rate) <= 0 or int(sample_rate) != stimulus.sample_rate:
        raise ValueError("Частота сохранения не совпадает с частотой стимула Sweep.")
    if analysis.timing_markers is None:
        raise ValueError("Нельзя сохранить Sweep без обнаруженных временных маркеров.")
    wav_file = Path(wav_path).expanduser().resolve()
    if not wav_file.is_file():
        raise FileNotFoundError(f"Файл исходной записи Sweep не найден: {wav_file}")
    folder = Path(directory).expanduser().resolve()
    if not wav_file.is_relative_to(folder):
        raise ValueError("Исходная WAV-запись должна находиться внутри папки Sweep-измерения.")
    folder.mkdir(parents=True, exist_ok=True)

    token = uuid4().hex
    frequency_name = f"frequency_response_{token}.csv"
    impulse_name = f"impulse_response_{token}.csv"
    analysis_name = f"sweep_analysis_{token}.npz"
    frequency_path = folder / frequency_name
    impulse_path = folder / impulse_name
    analysis_path = folder / analysis_name
    frequency_temp = folder / f".frequency_response_{token}.tmp.csv"
    impulse_temp = folder / f".impulse_response_{token}.tmp.csv"
    analysis_temp = folder / f".sweep_analysis_{token}.tmp.npz"
    metadata_temp = folder / f".metadata_{token}.tmp.json"
    metadata_path = folder / "metadata.json"
    created: list[Path] = []

    metadata = {
        "format_version": 1,
        "speaker_id": str(speaker_id),
        "step_name": str(step_name),
        "sample_rate": int(sample_rate),
        "sweep_channel": int(stimulus.sweep_channel),
        "reference_channel": int(stimulus.reference_channel),
        "arrival_delay_ms": float(analysis.arrival_delay_ms),
        "clock_drift_ppm": float(analysis.clock_drift_ppm),
        "marker_first_sample": int(analysis.timing_markers.first_sample),
        "marker_second_sample": int(analysis.timing_markers.second_sample),
        "marker_expected_separation_samples": int(analysis.timing_markers.expected_separation_samples),
        "marker_observed_separation_samples": int(analysis.timing_markers.observed_separation_samples),
        "marker_correlation_first": float(analysis.timing_markers.correlation_first),
        "marker_correlation_second": float(analysis.timing_markers.correlation_second),
        "wav_file": str(wav_file),
        "analysis_file": analysis_name,
        "frequency_response_file": str(frequency_path),
        "impulse_response_file": str(impulse_path),
    }
    try:
        np.savetxt(
            frequency_temp,
            np.column_stack((
                analysis.frequencies_hz, analysis.magnitude_db,
                analysis.phase_rad, analysis.group_delay_ms,
            )),
            delimiter=",",
            header="frequency_hz,magnitude_db,phase_rad,group_delay_ms",
            comments="",
        )
        np.savetxt(
            impulse_temp,
            np.column_stack((analysis.impulse_time_seconds, analysis.impulse_response)),
            delimiter=",", header="time_seconds,amplitude", comments="",
        )
        np.savez_compressed(
            analysis_temp,
            frequencies_hz=analysis.frequencies_hz,
            magnitude_db=analysis.magnitude_db,
            phase_rad=analysis.phase_rad,
            group_delay_ms=analysis.group_delay_ms,
            impulse_response=analysis.impulse_response,
            impulse_time_seconds=analysis.impulse_time_seconds,
        )
        metadata_temp.write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )
        for temporary, final in (
            (frequency_temp, frequency_path),
            (impulse_temp, impulse_path),
            (analysis_temp, analysis_path),
        ):
            temporary.replace(final)
            created.append(final)
        metadata_temp.replace(metadata_path)
    except Exception:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    finally:
        for path in (frequency_temp, impulse_temp, analysis_temp, metadata_temp):
            path.unlink(missing_ok=True)
    return {
        "metadata": metadata,
        "analysis": analysis,
        "folder": str(folder),
        "metadata_file": str(metadata_path),
    }
