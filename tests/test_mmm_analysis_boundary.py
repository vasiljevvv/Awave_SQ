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


def test_legacy_mmm_analysis_entrypoint_is_a_compatibility_wrapper():
    source = Path("awavesq/mmm.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    function = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "analyze_mmm_recording"
    )
    wrapper = ast.get_source_segment(source, function)
    assert "analyze_mmm_samples" in wrapper
    assert "np.fft" not in wrapper
    assert "sounddevice" not in wrapper

    imports_capture = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "awavesq.infrastructure.audio.mmm_capture"
        and any(alias.name == "capture_mmm" for alias in node.names)
        for node in tree.body
    )
    assert imports_capture
