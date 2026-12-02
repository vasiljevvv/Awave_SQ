"""Project folders and manifests for AwaveSQ."""
from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from .paths import user_data_dir


PROJECT_MANIFEST = "awavesq-project.json"
CURRENT_PROJECT_FILE = "current_project.json"


def safe_folder_name(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(name)).strip(" .")
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned or cleaned in {".", ".."}:
        raise ValueError("Укажите корректное название проекта.")
    if cleaned.split(".")[0].upper() in {
        "CON", "PRN", "AUX", "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }:
        cleaned = "_" + cleaned
    return cleaned[:80]


def project_manifest_path(project_dir: str | Path) -> Path:
    return Path(project_dir) / PROJECT_MANIFEST


def create_project(name: str, parent_dir: str | Path) -> dict[str, Any]:
    """Create a new project directory tree and its manifest."""
    display_name = str(name).strip()
    folder_name = safe_folder_name(display_name)
    parent = Path(parent_dir).expanduser()
    if not parent.exists() or not parent.is_dir():
        raise ValueError("Выбранная папка хранения не существует или недоступна.")
    project_dir = parent / folder_name
    if project_dir.exists():
        raise FileExistsError(f"Папка уже существует: {project_dir}")
    created = False
    try:
        project_dir.mkdir(parents=False, exist_ok=False)
        created = True
        for relative in (
            "Measurements/MMM", "Measurements/REW", "Measurements/Sweep",
            "Exports", "Targets", "Calibration", "Diagnostics", "Reports",
        ):
            (project_dir / relative).mkdir(parents=True, exist_ok=True)
        manifest: dict[str, Any] = {
            "application": "AwaveSQ",
            "project_format_version": 1,
            "project_name": display_name,
            "folder_name": folder_name,
            "created_at": datetime.now().astimezone().isoformat(),
            "measurements": [],
        }
        write_project_manifest(project_dir, manifest)
        set_current_project(project_dir)
        return manifest
    except Exception:
        # Do not leave a half-created project that makes the next retry fail
        # with FileExistsError. Only remove the directory created by this call.
        if created and project_dir.exists():
            shutil.rmtree(project_dir, ignore_errors=True)
        raise


def load_project(project_dir: str | Path) -> dict[str, Any]:
    project_dir = Path(project_dir).expanduser().resolve()
    manifest_path = project_manifest_path(project_dir)
    if not manifest_path.is_file():
        raise ValueError("В выбранной папке нет файла проекта AwaveSQ.")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    if data.get("application") != "AwaveSQ" or data.get("project_format_version") != 1:
        raise ValueError("Формат проекта AwaveSQ не поддерживается.")
    data["project_dir"] = str(project_dir)
    set_current_project(project_dir)
    return data


def write_project_manifest(project_dir: str | Path, manifest: dict[str, Any]) -> Path:
    project_dir = Path(project_dir)
    path = project_manifest_path(project_dir)
    payload = dict(manifest)
    payload.pop("project_dir", None)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)
    return path


def add_measurement(project_dir: str | Path, entry: dict[str, Any]) -> Path:
    project_dir = Path(project_dir)
    manifest_path = project_manifest_path(project_dir)
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    data.setdefault("measurements", []).append(dict(entry))
    return write_project_manifest(project_dir, data)


def set_current_project(project_dir: str | Path) -> Path:
    root = user_data_dir()
    path = root / CURRENT_PROJECT_FILE
    payload = {"project_dir": str(Path(project_dir).resolve())}
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)
    return path


def get_current_project() -> dict[str, Any] | None:
    path = user_data_dir() / CURRENT_PROJECT_FILE
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        project_dir = Path(data["project_dir"]).expanduser()
        if not project_manifest_path(project_dir).is_file():
            return None
        return load_project(project_dir)
    except (OSError, ValueError, KeyError, json.JSONDecodeError):
        return None
