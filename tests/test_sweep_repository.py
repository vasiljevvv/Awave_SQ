"""Persistence regression tests for completed Sweep analyses."""
from pathlib import Path

import numpy as np
import pytest

from awavesq.core.sweep import build_sweep_stimulus
from awavesq.domain.sweep import SweepAnalysis, TimingMarkers
from awavesq.infrastructure.projects.sweep_repository import (
    load_sweep_analysis, save_sweep_analysis,
)


def _analysis():
    frequencies = np.geomspace(20.0, 20000.0, 64)
    markers = TimingMarkers(10, 10010, 10000, 10000, 0.0, 0.95, 0.94)
    return SweepAnalysis(
        frequencies_hz=frequencies,
        magnitude_db=np.linspace(-2.0, 1.0, frequencies.size),
        phase_rad=np.linspace(-1.0, 1.0, frequencies.size),
        group_delay_ms=np.zeros_like(frequencies),
        impulse_response=np.array([0.0, 1.0, 0.25]),
        impulse_time_seconds=np.array([0.0, 1 / 48000, 2 / 48000]),
        arrival_delay_ms=1.5,
        clock_drift_ppm=0.0,
        timing_markers=markers,
    )


def test_sweep_repository_saves_versioned_artifacts_and_reloads(tmp_path):
    stimulus = build_sweep_stimulus(
        48000, sweep_duration_seconds=0.25, start_frequency_hz=40,
        end_frequency_hz=18000, marker_duration_seconds=0.02,
        guard_seconds=0.05, tail_seconds=0.1,
    )
    wav_path = tmp_path / "sweep_input.wav"
    wav_path.write_bytes(b"synthetic capture")
    payload = save_sweep_analysis(
        tmp_path, "wide_r", "Right wideband", 48000,
        stimulus, wav_path, _analysis(),
    )
    assert Path(payload["metadata_file"]).is_file()
    metadata = payload["metadata"]
    assert Path(metadata["analysis_file"]).name == metadata["analysis_file"]
    assert Path(metadata["frequency_response_file"]).is_file()
    assert Path(metadata["impulse_response_file"]).is_file()

    loaded = load_sweep_analysis(tmp_path)
    np.testing.assert_allclose(loaded.frequencies_hz, _analysis().frequencies_hz)
    np.testing.assert_allclose(loaded.magnitude_db, _analysis().magnitude_db)
    np.testing.assert_allclose(loaded.impulse_response, _analysis().impulse_response)
    assert loaded.timing_markers.correlation_first == pytest.approx(0.95)


def test_sweep_repository_rejects_missing_raw_capture_and_markers(tmp_path):
    stimulus = build_sweep_stimulus(
        48000, sweep_duration_seconds=0.25, start_frequency_hz=40,
        end_frequency_hz=18000, marker_duration_seconds=0.02,
        guard_seconds=0.05, tail_seconds=0.1,
    )
    with pytest.raises(FileNotFoundError):
        save_sweep_analysis(
            tmp_path, "wide_r", "Right wideband", 48000,
            stimulus, tmp_path / "missing.wav", _analysis(),
        )



def test_sweep_repository_rejects_archive_path_traversal(tmp_path):
    import json

    (tmp_path / "metadata.json").write_text(json.dumps({
        "format_version": 1,
        "analysis_file": "../outside.npz",
    }), encoding="utf-8")
    with pytest.raises(ValueError, match="выходит за пределы"):
        load_sweep_analysis(tmp_path)


def test_sweep_repository_requires_raw_capture_inside_measurement_folder(tmp_path):
    folder = tmp_path / "measurement"
    folder.mkdir()
    outside = tmp_path / "outside.wav"
    outside.write_bytes(b"synthetic capture")
    stimulus = build_sweep_stimulus(
        48000, sweep_duration_seconds=0.25, start_frequency_hz=40,
        end_frequency_hz=18000, marker_duration_seconds=0.02,
        guard_seconds=0.05, tail_seconds=0.1,
    )
    with pytest.raises(ValueError, match="внутри папки"):
        save_sweep_analysis(
            folder, "wide_r", "Right wideband", 48000,
            stimulus, outside, _analysis(),
        )
