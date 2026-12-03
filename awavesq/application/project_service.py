"""UI-independent application service for project lifecycle use cases."""
from __future__ import annotations
from awavesq.application.ports import ProjectPort

class ProjectService:
    def __init__(self, port: ProjectPort):
        self._port = port

    def add_measurement(self, *args, **kwargs):
        return self._port.add_measurement(*args, **kwargs)

    def create_project(self, *args, **kwargs):
        return self._port.create_project(*args, **kwargs)

    def get_current_project(self, *args, **kwargs):
        return self._port.get_current_project(*args, **kwargs)

    def load_project(self, *args, **kwargs):
        return self._port.load_project(*args, **kwargs)

    def safe_folder_name(self, *args, **kwargs):
        return self._port.safe_folder_name(*args, **kwargs)

    def write_project_manifest(self, *args, **kwargs):
        return self._port.write_project_manifest(*args, **kwargs)

    def update_project_manifest_fields(self, *args, **kwargs):
        return self._port.update_project_manifest_fields(*args, **kwargs)

    def append_validation_history(self, *args, **kwargs):
        return self._port.append_validation_history(*args, **kwargs)

    def append_sweep_measurement(self, *args, **kwargs):
        return self._port.append_sweep_measurement(*args, **kwargs)

    def import_measurement_file(self, *args, **kwargs):
        return self._port.import_measurement_file(*args, **kwargs)

    def user_data_dir(self):
        return self._port.user_data_dir()
