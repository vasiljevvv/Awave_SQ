"""Regression tests for the layered microphone-calibration implementation."""
import numpy as np
from awavesq.application.calibration_service import CalibrationService
from awavesq.calibration import CalibrationCurve, apply_calibration_to_spectrum
from awavesq.core.calibration import calibration_correction_at
from awavesq.domain.calibration import CalibrationCurve as DomainCalibrationCurve

def test_legacy_calibration_curve_is_domain_model():
    assert CalibrationCurve is DomainCalibrationCurve

def test_core_calibration_interpolates_in_log_frequency_without_extrapolation():
    curve = CalibrationCurve(np.array([20.0, 100.0, 1000.0]), np.array([-1.0, 0.0, 2.0]), "memory")
    result = calibration_correction_at(curve, np.array([10.0, 100.0, 550.0, 2000.0]))
    np.testing.assert_allclose(result, [0.0, 0.0, 2.0 * np.log(5.5) / np.log(10.0), 0.0])

def test_calibration_service_uses_injected_port():
    marker = object()
    class FakePort:
        def load_calibration(self, path):
            assert path == "mic.txt"
            return marker
    assert CalibrationService(FakePort()).load_calibration("mic.txt") is marker

def test_legacy_apply_function_uses_core_calculation():
    curve = CalibrationCurve(np.array([20.0, 100.0, 1000.0]), np.array([-1.0, 0.0, 2.0]), "memory")
    actual = apply_calibration_to_spectrum(np.array([100.0, 1000.0]), np.array([80.0, 85.0]), curve)
    np.testing.assert_allclose(actual, [80.0, 87.0])
