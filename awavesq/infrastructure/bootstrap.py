"""Composition helpers for concrete application services."""
from awavesq.application.measurement_service import MeasurementService
from awavesq.infrastructure.audio.measurement_adapter import AudioMeasurementAdapter


def build_measurement_service() -> MeasurementService:
    return MeasurementService(AudioMeasurementAdapter())
