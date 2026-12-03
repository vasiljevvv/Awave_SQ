"""Composition helpers for concrete application services."""
from awavesq.application.calibration_service import CalibrationService
from awavesq.application.export_service import ExportService
from awavesq.application.measurement_service import MeasurementService
from awavesq.application.project_service import ProjectService
from awavesq.infrastructure.audio.measurement_adapter import AudioMeasurementAdapter
from awavesq.infrastructure.calibration_adapter import CalibrationFileAdapter
from awavesq.infrastructure.export_adapter import FileExportAdapter
from awavesq.infrastructure.projects.project_adapter import ProjectRepositoryAdapter

def build_calibration_service() -> CalibrationService:
    return CalibrationService(CalibrationFileAdapter())

def build_export_service() -> ExportService:
    return ExportService(FileExportAdapter())

def build_measurement_service() -> MeasurementService:
    return MeasurementService(AudioMeasurementAdapter())

def build_project_service() -> ProjectService:
    return ProjectService(ProjectRepositoryAdapter())
