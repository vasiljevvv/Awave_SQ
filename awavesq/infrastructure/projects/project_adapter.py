"""Infrastructure adapter implementing the project persistence port."""
from pathlib import Path
from typing import Any

from awavesq.infrastructure.projects.repository import (
    add_measurement, create_project, get_current_project, import_measurement_file,
    load_project, storage_directory, update_project_manifest_fields,
    append_validation_history, append_sweep_measurement,
)


class ProjectRepositoryAdapter:
    def add_measurement(self, project_dir: str | Path, entry: dict[str, Any]) -> Path:
        return add_measurement(project_dir, entry)

    def create_project(self, name: str, parent_dir: str | Path) -> dict[str, Any]:
        return create_project(name, parent_dir)

    def get_current_project(self) -> dict[str, Any] | None:
        return get_current_project()

    def load_project(self, project_dir: str | Path) -> dict[str, Any]:
        return load_project(project_dir)

    def update_project_manifest_fields(
        self, project_dir: str | Path, updates: dict[str, Any]
    ) -> dict[str, Any]:
        return update_project_manifest_fields(project_dir, updates)

    def append_validation_history(
        self, project_dir: str | Path, speaker_id: str,
        item: dict[str, Any], limit: int = 50,
    ) -> dict[str, Any]:
        return append_validation_history(project_dir, speaker_id, item, limit)

    def append_sweep_measurement(
        self, project_dir: str | Path, speaker_id: str, metadata: dict[str, Any],
        completed_steps: list[int], step_index: int,
    ) -> dict[str, Any]:
        return append_sweep_measurement(
            project_dir, speaker_id, metadata, completed_steps, step_index
        )

    def import_measurement_file(
        self, project_dir: str | Path, source_file: str | Path, driver: str
    ) -> Path:
        return import_measurement_file(project_dir, source_file, driver)

    def storage_directory(
        self, project_dir: str | Path | None, area: str, *segments: str
    ) -> Path:
        return storage_directory(project_dir, area, *segments)
