"""Tests for the framework-independent application calculation facade."""
import numpy as np

from awavesq.application.dsp_service import DspCalculationService


def test_application_service_forwards_peq_arguments(monkeypatch):
    import awavesq.application.dsp_service as service_module

    expected = object()
    seen = {}

    def fake_optimizer(*args, **kwargs):
        seen["args"] = args
        seen["kwargs"] = kwargs
        return expected

    monkeypatch.setattr(service_module, "optimize_peq", fake_optimizer)
    frequencies = np.array([100.0, 200.0, 400.0])
    result = DspCalculationService.optimize_peq(
        frequencies, np.zeros(3), np.ones(3), 48000, max_filters=8
    )
    assert result is expected
    assert seen["args"][0] is frequencies
    assert seen["args"][3] == 48000
    assert seen["kwargs"] == {"max_filters": 8}


def test_application_service_is_not_a_ui_dependency():
    import awavesq.application.dsp_service as service_module
    assert "PySide6" not in service_module.__dict__
    assert "matplotlib" not in service_module.__dict__
