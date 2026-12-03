"""Architectural import-boundary regression tests."""
import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_CORE_IMPORTS = {"PySide6", "PyQt5", "PyQt6", "matplotlib", "main", "awavesq.ui"}
FORBIDDEN_UI_MODULES = {
    "awavesq.infrastructure",
    "awavesq.core",
    "awavesq.audio",
    "awavesq.projects",
    "awavesq.mmm",
    "awavesq.sweep",
    "awavesq.calibration",
    "awavesq.rew_export",
    "awavesq.dsp_transfer",
    "awavesq.paths",
    "awavesq.speaker_workflow",
}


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


def _awavesq_imports(source: str) -> set[str]:
    tree = ast.parse(source)
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names if alias.name.startswith("awavesq."))
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module.startswith("awavesq."):
                modules.add(node.module)
                if node.module == "awavesq":
                    modules.update(f"awavesq.{alias.name}" for alias in node.names)
    return modules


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


def test_ui_does_not_import_infrastructure_or_legacy_facades():
    folder = ROOT / "awavesq" / "ui"
    for path in folder.rglob("*.py"):
        imports = _awavesq_imports(path.read_text(encoding="utf-8"))
        forbidden = {
            module for module in imports
            if module in FORBIDDEN_UI_MODULES
            or module.startswith("awavesq.infrastructure.")
        }
        assert not forbidden, (
            f"{path.relative_to(ROOT)} bypasses application/domain boundaries: "
            f"{sorted(forbidden)}"
        )



def test_ui_does_not_read_or_write_project_manifests_directly():
    folder = ROOT / "awavesq" / "ui"
    forbidden_tokens = (
        "awavesq-project.json",
        "write_project_manifest(",
        "json.loads(manifest_path.read_text",
    )
    for path in folder.rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        for token in forbidden_tokens:
            assert token not in source, (
                f"{path.relative_to(ROOT)} performs project-manifest persistence directly: {token}"
            )



def test_layer_dependencies_point_inward_only():
    allowed = {
        "domain": ("awavesq.domain",),
        "core": ("awavesq.core", "awavesq.domain"),
        "application": ("awavesq.application", "awavesq.core", "awavesq.domain"),
        "infrastructure": (
            "awavesq.infrastructure", "awavesq.application",
            "awavesq.core", "awavesq.domain",
        ),
    }
    for layer, prefixes in allowed.items():
        folder = ROOT / "awavesq" / layer
        for path in folder.rglob("*.py"):
            imports = _awavesq_imports(path.read_text(encoding="utf-8"))
            forbidden = {
                module for module in imports
                if not any(module == prefix or module.startswith(prefix + ".") for prefix in prefixes)
            }
            assert not forbidden, (
                f"{path.relative_to(ROOT)} violates {layer} dependency direction: "
                f"{sorted(forbidden)}"
            )


def test_infrastructure_does_not_depend_on_ui_or_application_entrypoint():
    folder = ROOT / "awavesq" / "infrastructure"
    for path in folder.rglob("*.py"):
        roots = _import_roots(path.read_text(encoding="utf-8"))
        assert "main" not in roots, f"{path.relative_to(ROOT)} imports the application entrypoint"
        imports = _awavesq_imports(path.read_text(encoding="utf-8"))
        forbidden = {
            module for module in imports
            if module == "awavesq.ui" or module.startswith("awavesq.ui.")
        }
        assert not forbidden, (
            f"{path.relative_to(ROOT)} imports UI modules: {sorted(forbidden)}"
        )



def test_numerical_workflow_controllers_do_not_import_numeric_libraries():
    controllers = (
        "eq_controller.py",
        "validation_controller.py",
        "phase_controller.py",
        "measurement_controller.py",
    )
    for filename in controllers:
        path = ROOT / "awavesq" / "ui" / filename
        roots = _import_roots(path.read_text(encoding="utf-8"))
        forbidden = {"numpy", "scipy"} & roots
        assert not forbidden, (
            f"{path.relative_to(ROOT)} contains numerical-library dependencies: {sorted(forbidden)}"
        )



def test_ui_does_not_perform_file_persistence_directly():
    folder = ROOT / "awavesq" / "ui"
    forbidden_tokens = (
        "open(",
        ".read_text(",
        ".write_text(",
        ".read_bytes(",
        ".write_bytes(",
        "json.load(",
        "json.dump(",
        "np.savetxt(",
        "np.savez",
        "np.save(",
        "np.load(",
        "shutil.copy",
        "shutil.move",
        "write_project_manifest(",
    )
    for path in folder.rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        for token in forbidden_tokens:
            assert token not in source, (
                f"{path.relative_to(ROOT)} performs direct file I/O: {token}"
            )
