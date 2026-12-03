from pathlib import Path
import ast


def test_mmm_core_contracts_and_ports_have_no_ui_audio_or_numeric_stack_imports():
    paths = (
        Path("awavesq/core/mmm_contracts.py"),
        Path("awavesq/core/mmm_ports.py"),
    )
    forbidden = {
        "numpy", "scipy", "sounddevice", "PySide6", "PyQt5", "PyQt6",
        "matplotlib", "awavesq.ui",
    }
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imported_roots = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported_roots.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_roots.add(node.module)
        assert not any(
            imported == blocked or imported.startswith(blocked + ".")
            for imported in imported_roots
            for blocked in forbidden
        ), f"{path} imports a forbidden UI, hardware, or numeric-stack dependency"
