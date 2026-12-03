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
