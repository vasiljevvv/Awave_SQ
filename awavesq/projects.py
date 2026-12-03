"""Backward-compatible public API for project persistence."""
from awavesq.infrastructure.projects.repository import (
    CURRENT_PROJECT_FILE, PROJECT_MANIFEST, add_measurement, create_project,
    get_current_project, load_project, project_manifest_path, safe_folder_name,
    set_current_project, write_project_manifest,
)

__all__ = [
    "CURRENT_PROJECT_FILE", "PROJECT_MANIFEST", "add_measurement",
    "create_project", "get_current_project", "load_project",
    "project_manifest_path", "safe_folder_name", "set_current_project",
    "write_project_manifest",
]
