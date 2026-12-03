from pathlib import Path
import ast


def test_mmm_contract_module_has_no_ui_audio_or_numeric_stack_imports():
    source = Path("awavesq/core/mmm_contracts.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported_roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported_roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported_roots.add(node.module.split(".")[0])

    forbidden = {
        "numpy", "scipy", "sounddevice", "PySide6", "PyQt5", "PyQt6",
        "matplotlib", "awavesq",
    }
    assert imported_roots.isdisjoint(forbidden)
