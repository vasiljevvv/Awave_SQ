"""Architectural import-boundary regression tests."""
import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_CORE_IMPORTS = {"PySide6", "PyQt5", "PyQt6", "matplotlib", "main", "awavesq.ui"}


def _import_roots(source: str) -> set[str]:
    tree = ast.parse(source)
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
            if node.module.startswith("awavesq."):
                roots.add(".".join(node.module.split(".")[:2]))
    return roots


def test_core_domain_and_application_do_not_import_ui_frameworks():
    for layer in ("core", "domain", "application"):
        folder = ROOT / "awavesq" / layer
        for path in folder.rglob("*.py"):
            roots = _import_roots(path.read_text(encoding="utf-8"))
            forbidden = roots & FORBIDDEN_CORE_IMPORTS
            assert not forbidden, f"{path.relative_to(ROOT)} imports forbidden UI dependencies: {sorted(forbidden)}"


def test_main_is_only_a_ui_composition_root():
    source = (ROOT / "main.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported_awavesq_modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("awavesq."):
            imported_awavesq_modules.add(node.module)
    assert imported_awavesq_modules
    assert all(
        module.startswith("awavesq.ui") or module == "awavesq.infrastructure.bootstrap"
        for module in imported_awavesq_modules
    )
