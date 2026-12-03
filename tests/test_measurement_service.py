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
    result = service.capture_mmm(4, 7, 48000, 96000)
    assert result == {
        "args": (4, 7, 48000, 96000, 100, -3.0, None, None, None, (500.0, 1000.0)),
        "kwargs": {},
    }

def test_measurement_service_delegates_sweep_persistence():
    from awavesq.application.measurement_service import MeasurementService
    marker = object()
    class FakePort:
        def save_sweep_analysis(self, *args, **kwargs):
            assert args == (
                "folder", "wide_r", "Right wideband", 48000,
                stimulus, "capture.wav", analysis,
            )
            assert kwargs == {}
            return marker
    service = MeasurementService(FakePort())
    stimulus, analysis = object(), object()
    assert service.save_sweep_analysis(
        "folder", "wide_r", "Right wideband", 48000,
        stimulus, "capture.wav", analysis,
    ) is marker
