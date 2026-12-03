"""Application service boundary for project lifecycle and manifest persistence."""
from awavesq.projects import (
    add_measurement, create_project, get_current_project, load_project,
    safe_folder_name, write_project_manifest,
)


class ProjectService:
    @staticmethod
    def add_measurement(*args, **kwargs):
        return add_measurement(*args, **kwargs)

    @staticmethod
    def create_project(*args, **kwargs):
        return create_project(*args, **kwargs)

    @staticmethod
    def get_current_project(*args, **kwargs):
        return get_current_project(*args, **kwargs)

    @staticmethod
    def load_project(*args, **kwargs):
        return load_project(*args, **kwargs)

    @staticmethod
    def safe_folder_name(*args, **kwargs):
        return safe_folder_name(*args, **kwargs)

    @staticmethod
    def write_project_manifest(*args, **kwargs):
        return write_project_manifest(*args, **kwargs)


project_service = ProjectService()
