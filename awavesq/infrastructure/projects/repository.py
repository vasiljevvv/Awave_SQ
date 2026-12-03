"""Filesystem repository for AwaveSQ projects and manifests."""
from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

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
        root, _manifest_path, _manifest = _read_valid_project_manifest(project_dir)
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


def _read_valid_project_manifest(
    project_dir: str | Path,
) -> tuple[Path, Path, dict[str, Any]]:
    """Read and validate a project manifest at every repository boundary."""
    project = Path(project_dir).expanduser().resolve()
    if not project.is_dir():
        raise FileNotFoundError(f"Папка проекта не найдена: {project}")
    path = project_manifest_path(project)
    if not path.is_file():
        raise FileNotFoundError(f"Файл проекта не найден: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"Манифест проекта повреждён: {path}") from exc
    if not isinstance(data, dict):
        raise ValueError("Манифест проекта должен содержать JSON-объект.")
    if data.get("application") != "AwaveSQ" or data.get("project_format_version") != 1:
        raise ValueError("Формат проекта AwaveSQ не поддерживается.")
    return project, path, data


def load_project(project_dir: str | Path) -> dict[str, Any]:
    project, _manifest_path, data = _read_valid_project_manifest(project_dir)
    data["project_dir"] = str(project)
    set_current_project(project)
    return data


def write_project_manifest(project_dir: str | Path, manifest: dict[str, Any]) -> Path:
    project = Path(project_dir).expanduser().resolve()
    if not project.is_dir():
        raise FileNotFoundError(f"Папка проекта не найдена: {project}")
    if not isinstance(manifest, dict):
        raise TypeError("Манифест проекта должен быть словарём.")
    payload = dict(manifest)
    payload.pop("project_dir", None)
    if payload.get("application") != "AwaveSQ" or payload.get("project_format_version") != 1:
        raise ValueError("Нельзя записать манифест неподдерживаемого формата.")
    path = project_manifest_path(project)
    temp = path.with_name(f"{path.name}.{uuid4().hex}.tmp")
    try:
        serialized = json.dumps(
            payload, ensure_ascii=False, indent=2, allow_nan=False
        )
        temp.write_text(serialized, encoding="utf-8")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    return path


def add_measurement(project_dir: str | Path, entry: dict[str, Any]) -> Path:
    if not isinstance(entry, dict):
        raise TypeError("Запись измерения должна быть словарём.")
    project, _path, data = _read_valid_project_manifest(project_dir)
    measurements = data.setdefault("measurements", [])
    if not isinstance(measurements, list):
        raise ValueError("Повреждён список measurements проекта.")
    measurements.append(dict(entry))
    return write_project_manifest(project, data)


 
def update_project_manifest_fields(
    project_dir: str | Path, updates: dict[str, Any]
) -> dict[str, Any]:
    """Atomically update selected top-level manifest fields."""
    if not isinstance(updates, dict):
        raise TypeError("Изменения манифеста должны быть словарём.")
    project, _path, data = _read_valid_project_manifest(project_dir)
    protected = {
        "application", "project_format_version", "project_name",
        "folder_name", "created_at", "project_dir",
    }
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
    if not isinstance(speaker_id, str) or not speaker_id.strip():
        raise ValueError("Не указан идентификатор динамика.")
    if not isinstance(item, dict):
        raise TypeError("Запись контроля должна быть словарём.")
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("Лимит истории должен быть положительным целым числом.")
    if item.get("speaker_id", speaker_id) != speaker_id:
        raise ValueError("Идентификатор динамика в записи контроля не совпадает.")
    project, _path, data = _read_valid_project_manifest(project_dir)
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
    if not isinstance(speaker_id, str) or not speaker_id.strip():
        raise ValueError("Не указан идентификатор динамика.")
    if not isinstance(metadata, dict):
        raise TypeError("Метаданные Sweep должны быть словарём.")
    if metadata.get("speaker_id", speaker_id) != speaker_id:
        raise ValueError("Идентификатор динамика в метаданных Sweep не совпадает.")
    if isinstance(step_index, bool) or not isinstance(step_index, int) or step_index < 0:
        raise ValueError("Индекс этапа Sweep должен быть неотрицательным целым числом.")
    if not isinstance(completed_steps, (list, tuple, set)):
        raise TypeError("Список выполненных этапов Sweep имеет неверный тип.")
    if any(isinstance(value, bool) or not isinstance(value, int) or value < 0 for value in completed_steps):
        raise ValueError("Индексы выполненных этапов должны быть неотрицательными целыми числами.")
    completed = sorted(set(completed_steps))
    if step_index not in completed:
        raise ValueError("Текущий этап Sweep должен присутствовать среди выполненных.")
    project, _path, data = _read_valid_project_manifest(project_dir)
    by_speaker = data.setdefault("sweep_measurements", {})
    if not isinstance(by_speaker, dict):
        raise ValueError("Повреждён раздел sweep_measurements проекта.")
    records = by_speaker.setdefault(speaker_id, [])
    if not isinstance(records, list):
        raise ValueError(f"Повреждены измерения Sweep динамика {speaker_id}.")
    records.append(dict(metadata))
    data["sweep_completed_steps"] = completed
    data["sweep_step_index"] = int(step_index)
    write_project_manifest(project, data)
    data["project_dir"] = str(project)
    return data


def import_measurement_file(project_dir: str | Path, source_file: str | Path, driver: str) -> Path:
    """Copy an imported response file into the project and register it atomically."""
    project, _path, _manifest = _read_valid_project_manifest(project_dir)
    source = Path(source_file).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    destination_dir = storage_directory(project, "Measurements/REW")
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
    project, _manifest_path, _manifest = _read_valid_project_manifest(project_dir)
    root = user_data_dir()
    path = root / CURRENT_PROJECT_FILE
    temp = path.with_name(f"{path.name}.{uuid4().hex}.tmp")
    try:
        temp.write_text(
            json.dumps({"project_dir": str(project)}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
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
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
        return None
