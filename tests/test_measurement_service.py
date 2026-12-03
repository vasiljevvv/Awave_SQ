"""Tests for the application measurement-service boundary."""
def test_measurement_service_is_framework_independent():
    import awavesq.application.measurement_service as service_module
    assert "PySide6" not in service_module.__dict__
    assert "matplotlib" not in service_module.__dict__
