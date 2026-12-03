"""The MMM stimulus generator must stay independent of audio hardware."""
import ast
from pathlib import Path
import numpy as np

from awavesq.core.mmm_stimulus import generate_periodic_pink_noise


def test_pink_noise_generator_is_deterministic_and_level_limited():
    first = generate_periodic_pink_noise(48000, level_dbfs=-18.0, seed=13)
    second = generate_periodic_pink_noise(48000, level_dbfs=-18.0, seed=13)
    assert first.dtype == np.float32
    assert first.shape == (65536,)
    np.testing.assert_array_equal(first, second)
    assert np.isfinite(first).all()
    assert abs(20.0 * np.log10(np.max(np.abs(first))) + 18.0) < 0.05


def test_core_stimulus_module_has_no_hardware_or_ui_imports():
    path = Path("awavesq/core/mmm_stimulus.py")
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module)
    assert "sounddevice" not in imports
    assert "PySide6" not in imports
    assert "pathlib" not in imports
