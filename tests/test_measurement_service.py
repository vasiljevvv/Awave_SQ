"""Tests for the application measurement-service boundary."""
def test_measurement_service_is_framework_independent():
    import awavesq.application.measurement_service as service_module
    assert "PySide6" not in service_module.__dict__
    assert "matplotlib" not in service_module.__dict__


def test_measurement_service_delegates_to_injected_port():
    from awavesq.application.measurement_service import MeasurementService

    class FakePort:
        def capture_mmm(self, *args, **kwargs):
            return {"args": args, "kwargs": kwargs}

    service = MeasurementService(FakePort())
    result = service.capture_mmm(4, 7, sample_rate=48000)
    assert result == {"args": (4, 7), "kwargs": {"sample_rate": 48000}}
