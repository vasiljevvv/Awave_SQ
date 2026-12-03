"""Structural contract checks for concrete infrastructure adapters."""
from awavesq.application.ports import (
    CalibrationPort, ExportPort, MeasurementPort, ProjectPort,
)
from awavesq.infrastructure.audio.measurement_adapter import AudioMeasurementAdapter
from awavesq.infrastructure.calibration_adapter import CalibrationFileAdapter
from awavesq.infrastructure.export_adapter import FileExportAdapter
from awavesq.infrastructure.projects.project_adapter import ProjectRepositoryAdapter


def _protocol_methods(protocol):
    return {
        name for name, value in vars(protocol).items()
        if callable(value) and not name.startswith("_")
    }


def test_concrete_adapters_implement_all_declared_port_methods():
    pairs = (
        (MeasurementPort, AudioMeasurementAdapter),
        (ProjectPort, ProjectRepositoryAdapter),
        (CalibrationPort, CalibrationFileAdapter),
        (ExportPort, FileExportAdapter),
    )
    for protocol, adapter_type in pairs:
        missing = _protocol_methods(protocol) - set(dir(adapter_type))
        assert not missing, f"{adapter_type.__name__} misses {protocol.__name__}: {sorted(missing)}"
