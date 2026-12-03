import ast
from pathlib import Path


def _imports(path):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
    return found


def test_legacy_mmm_facade_does_not_import_hardware_or_file_io_modules():
    imported = _imports("awavesq/mmm.py")
    forbidden = {"sounddevice", "scipy.io", "wave", "os"}
    assert not any(
        name == blocked or name.startswith(blocked + ".")
        for name in imported
        for blocked in forbidden
    )


def test_audio_capture_adapter_is_outside_the_numerical_core():
    imported = _imports("awavesq/infrastructure/audio/sounddevice_mmm.py")
    assert "sounddevice" in imported
    core_imported = _imports("awavesq/core/mmm_analysis.py")
    assert "sounddevice" not in core_imported
    assert "pathlib" not in core_imported


def test_mmm_persistence_adapter_is_outside_the_numerical_core():
    imported = _imports("awavesq/infrastructure/projects/mmm_repository.py")
    assert "scipy.io" in imported
    core_imported = _imports("awavesq/core/mmm_analysis.py")
    assert "scipy.io" not in core_imported
    assert "pathlib" not in core_imported
