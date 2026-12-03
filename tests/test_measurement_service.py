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

def test_measurement_service_delegates_sweep_persistence():
    from awavesq.application.measurement_service import MeasurementService
    marker = object()
    class FakePort:
        def save_sweep_analysis(self, *args, **kwargs):
            assert args == ("folder", "wide_r")
            assert kwargs == {"step_name": "Right wideband"}
            return marker
    service = MeasurementService(FakePort())
    assert service.save_sweep_analysis("folder", "wide_r", step_name="Right wideband") is marker
