"""Import-boundary and compatibility tests for the pure Sweep core."""

import ast
from pathlib import Path

import numpy as np

from awavesq import sweep as adapter
from awavesq.core import sweep as core

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = {
    "sounddevice", "pyaudio", "PySide6", "PyQt5", "PyQt6",
    "matplotlib", "scipy.io", "wave", "json", "pathlib",
}


def test_sweep_core_has_no_ui_audio_device_or_file_io_imports():
    source = (ROOT / "awavesq" / "core" / "sweep.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    violations = sorted(
        name for name in imported
        if any(name == forbidden or name.startswith(forbidden + ".") for forbidden in FORBIDDEN)
    )
    assert not violations, "Forbidden imports in core Sweep: " + ", ".join(violations)


def test_legacy_sweep_adapter_reexports_core_api():
    names = (
        "SweepStimulus", "TimingMarkers", "SweepAnalysis", "PhaseAlignment",
        "SweepSumResponse", "build_sweep_stimulus", "detect_timing_markers",
        "correct_clock_drift", "deconvolve_sweep", "analyze_sweep_recording",
        "phase_at_frequency", "calculate_phase_alignment",
        "coherent_sum_responses", "coherent_sum_crossover_pair",
    )
    for name in names:
        assert getattr(adapter, name) is getattr(core, name)


def test_core_sweep_stimulus_keeps_stereo_reference_marker_layout():
    stimulus = core.build_sweep_stimulus(
        48000, sweep_duration_seconds=0.5,
        start_frequency_hz=40, end_frequency_hz=18000,
        sweep_channel=0,
    )
    assert stimulus.audio.shape[1] == 2
    assert np.any(stimulus.audio[:, 0] != 0)
    assert np.any(stimulus.audio[:, 1] != 0)
    assert stimulus.reference_channel == 1
