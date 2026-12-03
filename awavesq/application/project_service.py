"""UI-independent application service for project lifecycle use cases."""
from __future__ import annotations
from awavesq.application.ports import ProjectPort

class ProjectService:
    def __init__(self, port: ProjectPort):
        self._port = port

    def add_measurement(self, project_dir, entry):
        return self._port.add_measurement(project_dir, entry)

    def create_project(self, name, parent_dir):
        return self._port.create_project(name, parent_dir)

    def get_current_project(self):
        return self._port.get_current_project()

    def load_project(self, project_dir):
        return self._port.load_project(project_dir)

    def safe_folder_name(self, name):
        return self._port.safe_folder_name(name)

    def update_project_manifest_fields(self, project_dir, updates):
        return self._port.update_project_manifest_fields(project_dir, updates)

    def append_validation_history(self, project_dir, speaker_id, item, limit=50):
        return self._port.append_validation_history(project_dir, speaker_id, item, limit)

    def append_sweep_measurement(self, project_dir, speaker_id, metadata, completed_steps, step_index):
        return self._port.append_sweep_measurement(
            project_dir, speaker_id, metadata, completed_steps, step_index
        )

    def import_measurement_file(self, project_dir, source_file, driver):
        return self._port.import_measurement_file(project_dir, source_file, driver)

    def storage_directory(self, project_dir, area, *segments):
        return self._port.storage_directory(project_dir, area, *segments)

    def user_data_dir(self):
        return self._port.user_data_dir()
