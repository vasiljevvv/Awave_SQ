"""Composition helpers for concrete application services."""
from awavesq.application.measurement_service import MeasurementService
from awavesq.infrastructure.audio.measurement_adapter import AudioMeasurementAdapter
from awavesq.application.project_service import ProjectService
from awavesq.infrastructure.projects.project_adapter import ProjectRepositoryAdapter


def build_measurement_service() -> MeasurementService:
    return MeasurementService(AudioMeasurementAdapter())


def build_project_service() -> ProjectService:
    return ProjectService(ProjectRepositoryAdapter())
