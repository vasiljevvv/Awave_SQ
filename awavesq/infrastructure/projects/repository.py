"""Filesystem repository for AwaveSQ projects and manifests."""
from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from awavesq.infrastructure.paths import user_data_dir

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




def storage_directory(
    project_dir: str | Path | None, area: str, *segments: str
) -> Path:
    """Resolve and create a project storage directory without exposing layout to UI."""
    allowed_areas = {
        "Measurements/MMM", "Measurements/REW", "Measurements/Sweep",
        "Exports", "Diagnostics", "Targets", "Calibration", "Reports",
    }
    if area not in allowed_areas:
        raise ValueError(f"Недопустимый раздел хранилища проекта: {area}")
    if project_dir is None:
        if area != "Diagnostics":
            raise ValueError("Без проекта доступна только папка диагностики.")
        root = user_data_dir().resolve()
    else:
        root = Path(project_dir).expanduser().resolve()
        if not project_manifest_path(root).is_file():
            raise FileNotFoundError("Не найден манифест проекта AwaveSQ.")
    safe_segments = [safe_folder_name(segment) for segment in segments]
    base = root.joinpath(*area.split("/"))
    target = base.joinpath(*safe_segments).resolve()
    if not target.is_relative_to(root):
        raise ValueError("Путь хранилища выходит за пределы корневой папки.")
    target.mkdir(parents=True, exist_ok=True)
    return target

def project_manifest_path(project_dir: str | Path) -> Path:
    return Path(project_dir) / PROJECT_MANIFEST


def create_project(name: str, parent_dir: str | Path) -> dict[str, Any]:
    """Create a new project directory tree and its manifest."""
    display_name = str(name).strip()
    folder_name = safe_folder_name(display_name)
    parent = Path(parent_dir).expanduser()
    parent.mkdir(parents=True, exist_ok=True)
    if not parent.is_dir():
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
        manifest["project_dir"] = str(project_dir.resolve())
        return manifest
    except Exception:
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


 
def update_project_manifest_fields(
    project_dir: str | Path, updates: dict[str, Any]
) -> dict[str, Any]:
    """Atomically update selected top-level manifest fields."""
    project = Path(project_dir).expanduser().resolve()
    path = project_manifest_path(project)
    if not path.is_file():
        raise FileNotFoundError(f"Файл проекта не найден: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("application") != "AwaveSQ" or data.get("project_format_version") != 1:
        raise ValueError("Формат проекта AwaveSQ не поддерживается.")
    protected = {"application", "project_format_version", "project_name", "folder_name", "created_at"}
    invalid = protected.intersection(updates)
    if invalid:
        raise ValueError(f"Нельзя изменять системные поля проекта: {sorted(invalid)}")
    data.update(dict(updates))
    write_project_manifest(project, data)
    data["project_dir"] = str(project)
    return data


def append_validation_history(
    project_dir: str | Path, speaker_id: str, item: dict[str, Any], limit: int = 50
) -> dict[str, Any]:
    """Append one validation record and retain only the newest records per speaker."""
    if not speaker_id:
        raise ValueError("Не указан идентификатор динамика.")
    if not isinstance(item, dict):
        raise TypeError("Запись контроля должна быть словарём.")
    if limit < 1:
        raise ValueError("Лимит истории должен быть положительным.")
    project = Path(project_dir).expanduser().resolve()
    path = project_manifest_path(project)
    if not path.is_file():
        raise FileNotFoundError(f"Файл проекта не найден: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("application") != "AwaveSQ" or data.get("project_format_version") != 1:
        raise ValueError("Формат проекта AwaveSQ не поддерживается.")
    history = data.setdefault("validation_history", {})
    if not isinstance(history, dict):
        raise ValueError("Повреждён раздел validation_history проекта.")
    records = history.setdefault(speaker_id, [])
    if not isinstance(records, list):
        raise ValueError(f"Повреждена история контроля динамика {speaker_id}.")
    records.append(dict(item))
    history[speaker_id] = records[-limit:]
    write_project_manifest(project, data)
    data["project_dir"] = str(project)
    return data


def append_sweep_measurement(
    project_dir: str | Path, speaker_id: str, metadata: dict[str, Any],
    completed_steps: list[int], step_index: int,
) -> dict[str, Any]:
    """Persist Sweep metadata and workflow progress in one manifest transaction."""
    if not speaker_id:
        raise ValueError("Не указан идентификатор динамика.")
    if not isinstance(metadata, dict):
        raise TypeError("Метаданные Sweep должны быть словарём.")
    project = Path(project_dir).expanduser().resolve()
    path = project_manifest_path(project)
    if not path.is_file():
        raise FileNotFoundError(f"Файл проекта не найден: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("application") != "AwaveSQ" or data.get("project_format_version") != 1:
        raise ValueError("Формат проекта AwaveSQ не поддерживается.")
    by_speaker = data.setdefault("sweep_measurements", {})
    if not isinstance(by_speaker, dict):
        raise ValueError("Повреждён раздел sweep_measurements проекта.")
    records = by_speaker.setdefault(speaker_id, [])
    if not isinstance(records, list):
        raise ValueError(f"Повреждены измерения Sweep динамика {speaker_id}.")
    records.append(dict(metadata))
    data["sweep_completed_steps"] = sorted({int(value) for value in completed_steps})
    data["sweep_step_index"] = int(step_index)
    write_project_manifest(project, data)
    data["project_dir"] = str(project)
    return data


def import_measurement_file(project_dir: str | Path, source_file: str | Path, driver: str) -> Path:
    """Copy an imported response file into the project and register it atomically."""
    project = Path(project_dir)
    source = Path(source_file).expanduser()
    if not source.is_file():
        raise FileNotFoundError(source)
    destination_dir = project / "Measurements" / "REW"
    destination_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    driver_token = safe_folder_name(driver).replace(" ", "_")
    destination = destination_dir / f"{stamp}_{driver_token}_{source.name}"
    suffix = 1
    while destination.exists():
        destination = destination_dir / f"{stamp}_{driver_token}_{suffix}_{source.name}"
        suffix += 1
    shutil.copy2(source, destination)
    try:
        add_measurement(project, {
            "mode": "REW import",
            "created_at": datetime.now().astimezone().isoformat(),
            "driver": driver,
            "source_file": str(source),
            "project_file": str(destination),
        })
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    return destination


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
