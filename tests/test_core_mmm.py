"""Tests proving the MMM calculation layer is independent of audio I/O."""
import ast
from pathlib import Path

import numpy as np

from awavesq.core.mmm import (
    analyze_mmm_recording,
    generate_periodic_pink_noise,
    reference_band_for_speaker,
)

ROOT = Path(__file__).resolve().parents[1]


def test_core_mmm_has_no_audio_device_or_ui_imports():
    source = (ROOT / "awavesq" / "core" / "mmm.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    forbidden = ("sounddevice", "pyaudio", "PySide", "PyQt", "matplotlib", "scipy.io")
    assert not [
        name for name in imported
        if any(name == prefix or name.startswith(prefix + ".") for prefix in forbidden)
    ]


def test_core_mmm_public_calculations_are_available_without_capture_adapter():
    noise = generate_periodic_pink_noise(48000, level_dbfs=-18.0)
    assert noise.shape == (65536,)
    assert abs(20.0 * np.log10(np.max(np.abs(noise))) + 18.0) < 0.05
    assert reference_band_for_speaker("mid_l") == (150.0, 300.0)

    rng = np.random.default_rng(20261203)
    reference = rng.normal(0.0, 0.1, 48000 * 2)
    measured = reference * 0.5
    frequencies, response, normalized, segments = analyze_mmm_recording(
        measured, reference, 48000, segment_length=4096, hop_length=2048
    )
    band = (frequencies >= 500.0) & (frequencies <= 1000.0)
    assert segments >= 2
    assert abs(float(np.median(response[band])) + 6.0206) < 0.15
    assert abs(float(np.median(normalized[band]))) < 1e-9
