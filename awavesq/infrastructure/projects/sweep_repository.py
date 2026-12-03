"""Project-file adapter for reloading completed Sweep analyses."""
import json
from pathlib import Path

import numpy as np

from awavesq.domain.sweep import SweepAnalysis, TimingMarkers


def load_sweep_analysis(directory: str | Path) -> SweepAnalysis:
    """Reload a completed Sweep analysis from its project folder."""
    folder = Path(directory)
    metadata = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
    with np.load(folder / "sweep_analysis.npz") as archive:
        frequencies = np.asarray(archive["frequencies_hz"], dtype=float)
        magnitude = np.asarray(archive["magnitude_db"], dtype=float)
        phase = np.asarray(archive["phase_rad"], dtype=float)
        group_delay = (
            np.asarray(archive["group_delay_ms"], dtype=float)
            if "group_delay_ms" in archive else np.zeros_like(phase)
        )
        impulse = np.asarray(archive["impulse_response"], dtype=float)
        times = np.asarray(archive["impulse_time_seconds"], dtype=float)
    markers = TimingMarkers(
        first_sample=int(metadata["marker_first_sample"]),
        second_sample=int(metadata["marker_second_sample"]),
        expected_separation_samples=int(metadata["marker_expected_separation_samples"]),
        observed_separation_samples=int(metadata["marker_observed_separation_samples"]),
        drift_ppm=float(metadata["clock_drift_ppm"]),
        correlation_first=float(metadata.get("marker_correlation_first", 0.0)),
        correlation_second=float(metadata.get("marker_correlation_second", 0.0)),
    )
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
    sample_rate: int, stimulus, wav_path: str | Path, analysis,
) -> dict:
    """Persist all derived Sweep artifacts and return the UI result payload."""
    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=True)
    frequency_csv = folder / "frequency_response.csv"
    impulse_csv = folder / "impulse_response.csv"
    np.savetxt(
        frequency_csv,
        np.column_stack((
            analysis.frequencies_hz, analysis.magnitude_db,
            analysis.phase_rad, analysis.group_delay_ms,
        )),
        delimiter=",",
        header="frequency_hz,magnitude_db,phase_rad,group_delay_ms",
        comments="",
    )
    np.savetxt(
        impulse_csv,
        np.column_stack((analysis.impulse_time_seconds, analysis.impulse_response)),
        delimiter=",", header="time_seconds,amplitude", comments="",
    )
    np.savez_compressed(
        folder / "sweep_analysis.npz",
        frequencies_hz=analysis.frequencies_hz,
        magnitude_db=analysis.magnitude_db,
        phase_rad=analysis.phase_rad,
        group_delay_ms=analysis.group_delay_ms,
        impulse_response=analysis.impulse_response,
        impulse_time_seconds=analysis.impulse_time_seconds,
    )
    metadata = {
        "speaker_id": str(speaker_id),
        "step_name": str(step_name),
        "sample_rate": int(sample_rate),
        "sweep_channel": stimulus.sweep_channel,
        "reference_channel": stimulus.reference_channel,
        "arrival_delay_ms": analysis.arrival_delay_ms,
        "clock_drift_ppm": analysis.clock_drift_ppm,
        "marker_first_sample": analysis.timing_markers.first_sample,
        "marker_second_sample": analysis.timing_markers.second_sample,
        "marker_expected_separation_samples": analysis.timing_markers.expected_separation_samples,
        "marker_observed_separation_samples": analysis.timing_markers.observed_separation_samples,
        "marker_correlation_first": analysis.timing_markers.correlation_first,
        "marker_correlation_second": analysis.timing_markers.correlation_second,
        "wav_file": str(wav_path),
        "frequency_response_file": str(frequency_csv),
        "impulse_response_file": str(impulse_csv),
    }
    metadata_path = folder / "metadata.json"
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "metadata": metadata,
        "analysis": analysis,
        "folder": str(folder),
        "metadata_file": str(metadata_path),
    }
