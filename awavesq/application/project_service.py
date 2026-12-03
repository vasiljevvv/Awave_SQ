"""UI-independent application service for project lifecycle use cases."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from awavesq.application.ports import ProjectPort


class ProjectService:
    def __init__(self, port: ProjectPort):
        self._port = port

    def add_measurement(self, project_dir: str | Path, entry: dict[str, Any]) -> Path:
        return self._port.add_measurement(project_dir, entry)

    def create_project(self, name: str, parent_dir: str | Path) -> dict[str, Any]:
        return self._port.create_project(name, parent_dir)

    def get_current_project(self) -> dict[str, Any] | None:
        return self._port.get_current_project()

    def load_project(self, project_dir: str | Path) -> dict[str, Any]:
        return self._port.load_project(project_dir)

    def update_project_manifest_fields(
        self, project_dir: str | Path, updates: dict[str, Any]
    ) -> dict[str, Any]:
        return self._port.update_project_manifest_fields(project_dir, updates)

    def append_validation_history(
        self, project_dir: str | Path, speaker_id: str,
        item: dict[str, Any], limit: int = 50,
    ) -> dict[str, Any]:
        return self._port.append_validation_history(project_dir, speaker_id, item, limit)

    def append_sweep_measurement(
        self, project_dir: str | Path, speaker_id: str, metadata: dict[str, Any],
        completed_steps: list[int], step_index: int,
    ) -> dict[str, Any]:
        return self._port.append_sweep_measurement(
            project_dir, speaker_id, metadata, completed_steps, step_index
        )

    def import_measurement_file(
        self, project_dir: str | Path, source_file: str | Path, driver: str
    ) -> Path:
        return self._port.import_measurement_file(project_dir, source_file, driver)

    def storage_directory(
        self, project_dir: str | Path | None, area: str, *segments: str
    ) -> Path:
        return self._port.storage_directory(project_dir, area, *segments)
