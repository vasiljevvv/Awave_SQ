"""Infrastructure adapter implementing the project persistence port."""
from awavesq.infrastructure.projects.repository import (
    add_measurement, create_project, get_current_project, import_measurement_file, load_project,
    safe_folder_name, storage_directory,
    update_project_manifest_fields, append_validation_history, append_sweep_measurement,
)
from awavesq.infrastructure.paths import user_data_dir


class ProjectRepositoryAdapter:
    def add_measurement(self, project_dir, entry):
        return add_measurement(project_dir, entry)

    def create_project(self, name, parent_dir):
        return create_project(name, parent_dir)

    def get_current_project(self):
        return get_current_project()

    def load_project(self, project_dir):
        return load_project(project_dir)

    def safe_folder_name(self, name):
        return safe_folder_name(name)

    def update_project_manifest_fields(self, project_dir, updates):
        return update_project_manifest_fields(project_dir, updates)

    def append_validation_history(self, project_dir, speaker_id, item, limit=50):
        return append_validation_history(project_dir, speaker_id, item, limit)

    def append_sweep_measurement(self, project_dir, speaker_id, metadata, completed_steps, step_index):
        return append_sweep_measurement(
            project_dir, speaker_id, metadata, completed_steps, step_index
        )

    def import_measurement_file(self, project_dir, source_file, driver):
        return import_measurement_file(project_dir, source_file, driver)

    def storage_directory(self, project_dir, area, *segments):
        return storage_directory(project_dir, area, *segments)

    def user_data_dir(self):
        return user_data_dir()
