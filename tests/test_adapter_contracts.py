"""Structural contract checks for concrete infrastructure adapters."""
from awavesq.application.ports import (
    CalibrationPort, ExportPort, MeasurementPort, ProjectPort,
)
from awavesq.infrastructure.audio.measurement_adapter import AudioMeasurementAdapter
from awavesq.infrastructure.calibration_adapter import CalibrationFileAdapter
from awavesq.infrastructure.export_adapter import FileExportAdapter
from awavesq.infrastructure.projects.project_adapter import ProjectRepositoryAdapter
from inspect import signature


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



def test_adapter_method_signatures_match_their_ports():
    pairs = (
        (MeasurementPort, AudioMeasurementAdapter),
        (ProjectPort, ProjectRepositoryAdapter),
        (CalibrationPort, CalibrationFileAdapter),
        (ExportPort, FileExportAdapter),
    )
    for protocol, adapter_type in pairs:
        for name in _protocol_methods(protocol):
            port_parameters = list(signature(getattr(protocol, name)).parameters.values())[1:]
            adapter_parameters = list(signature(getattr(adapter_type, name)).parameters.values())[1:]
            port_shape = [(p.name, p.kind, p.default) for p in port_parameters]
            adapter_shape = [(p.name, p.kind, p.default) for p in adapter_parameters]
            assert adapter_shape == port_shape, (
                f"{adapter_type.__name__}.{name} signature {adapter_shape} "
                f"does not match {protocol.__name__}: {port_shape}"
            )
