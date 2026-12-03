import ast
from pathlib import Path


def test_mmm_analysis_core_has_no_hardware_ui_or_persistence_imports():
    path = Path("awavesq/core/mmm_analysis.py")
    tree = ast.parse(path.read_text(encoding="utf-8"))
    forbidden = {
        "sounddevice", "PySide6", "PyQt5", "PyQt6", "matplotlib",
        "pathlib", "threading", "scipy.io", "awavesq.ui",
    }
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    assert not any(
        name == blocked or name.startswith(blocked + ".")
        for name in imported
        for blocked in forbidden
    )


def test_legacy_mmm_entrypoint_is_only_a_compatibility_wrapper_for_analysis():
    source = Path("awavesq/mmm.py").read_text(encoding="utf-8")
    start = source.index("def analyze_mmm_recording(")
    end = source.index("\ndef capture_mmm(", start)
    wrapper = source[start:end]
    assert "analyze_mmm_samples" in wrapper
    assert "np.fft" not in wrapper
    assert "sounddevice" not in wrapper
