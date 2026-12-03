"""Architectural import-boundary tests for the AwaveSQ calculation package."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "awavesq"
FORBIDDEN_ROOT_IMPORTS = {
    "PySide6", "PyQt5", "PyQt6", "matplotlib.backends", "main", "awavesq.ui",
}

def _import_roots(source: str) -> set[str]:
    tree = ast.parse(source)
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module)
    return roots

def test_domain_and_calculation_modules_do_not_import_ui_toolkits():
    """Qt widgets and plotting backends must stay outside awavesq root modules."""
    violations = []
    for path in sorted(PACKAGE.glob("*.py")):
        imports = _import_roots(path.read_text(encoding="utf-8"))
        for imported in imports:
            if any(imported == forbidden or imported.startswith(forbidden + ".") for forbidden in FORBIDDEN_ROOT_IMPORTS):
                violations.append(f"{path.relative_to(ROOT)} imports {imported}")
    assert not violations, "UI dependency leaked into calculation package:\n" + "\n".join(violations)

def test_ui_adapters_are_in_the_explicit_ui_package():
    """The Qt-specific widgets/workers must live under awavesq/ui."""
    assert (PACKAGE / "ui" / "car_map.py").is_file()
    assert (PACKAGE / "ui" / "dsp_copy_assistant.py").is_file()
    assert not (PACKAGE / "car_map.py").exists()
    assert not (PACKAGE / "dsp_copy_assistant.py").exists()