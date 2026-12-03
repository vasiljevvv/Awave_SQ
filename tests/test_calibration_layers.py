"""Regression tests for the layered microphone-calibration implementation."""
import numpy as np
from awavesq.application.calibration_service import CalibrationService
from awavesq.calibration import CalibrationCurve, apply_calibration_to_spectrum
from awavesq.core.calibration import calibration_correction_at
from awavesq.domain.calibration import CalibrationCurve as DomainCalibrationCurve

def test_domain_calibration_is_data_only_and_legacy_facade_preserves_method():
    assert CalibrationCurve is not DomainCalibrationCurve
    assert issubclass(CalibrationCurve, DomainCalibrationCurve)
    assert not hasattr(DomainCalibrationCurve, "correction_at")
    assert hasattr(CalibrationCurve, "correction_at")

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



def test_domain_calibration_arrays_are_validated_and_immutable():
    import pytest

    with pytest.raises(ValueError, match="строго возрастающими"):
        DomainCalibrationCurve(
            np.array([20.0, 100.0, 100.0]),
            np.array([0.0, 1.0, 2.0]),
            "memory",
        )
    curve = DomainCalibrationCurve(
        np.array([20.0, 100.0, 1000.0]),
        np.array([-1.0, 0.0, 2.0]),
        "memory",
    )
    assert not curve.frequencies_hz.flags.writeable
    assert not curve.correction_db.flags.writeable


def test_legacy_calibration_curve_method_delegates_to_core():
    curve = CalibrationCurve(
        np.array([20.0, 100.0, 1000.0]),
        np.array([-1.0, 0.0, 2.0]),
        "memory",
    )
    np.testing.assert_allclose(
        curve.correction_at(np.array([10.0, 100.0, 1000.0, 2000.0])),
        [0.0, 0.0, 2.0, 0.0],
    )
