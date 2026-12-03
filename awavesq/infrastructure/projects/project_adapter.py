"""Infrastructure adapter implementing the project persistence port."""
from awavesq.infrastructure.projects.repository import (
    add_measurement, create_project, get_current_project, import_measurement_file, load_project,
    safe_folder_name, write_project_manifest,
    update_project_manifest_fields, append_validation_history, append_sweep_measurement,
)
from awavesq.infrastructure.paths import user_data_dir


class ProjectRepositoryAdapter:
    def add_measurement(self, *args, **kwargs):
        return add_measurement(*args, **kwargs)

    def create_project(self, *args, **kwargs):
        return create_project(*args, **kwargs)

    def get_current_project(self, *args, **kwargs):
        return get_current_project(*args, **kwargs)

    def load_project(self, *args, **kwargs):
        return load_project(*args, **kwargs)

    def safe_folder_name(self, *args, **kwargs):
        return safe_folder_name(*args, **kwargs)

    def write_project_manifest(self, *args, **kwargs):
        return write_project_manifest(*args, **kwargs)

    def update_project_manifest_fields(self, *args, **kwargs):
        return update_project_manifest_fields(*args, **kwargs)

    def append_validation_history(self, *args, **kwargs):
        return append_validation_history(*args, **kwargs)

    def append_sweep_measurement(self, *args, **kwargs):
        return append_sweep_measurement(*args, **kwargs)

    def import_measurement_file(self, *args, **kwargs):
        return import_measurement_file(*args, **kwargs)

    def user_data_dir(self):
        return user_data_dir()
