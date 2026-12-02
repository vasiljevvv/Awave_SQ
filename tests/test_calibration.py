import numpy as np

from awavesq.calibration import load_calibration, apply_calibration_to_spectrum


def test_load_and_apply_calibration(tmp_path):
    file_path = tmp_path / "mic.txt"
    file_path.write_text("# Frequency Hz  Correction dB\n20 -1.0\n100 0.0\n1000 2.0\n", encoding="utf-8")
    curve = load_calibration(file_path)
    result = apply_calibration_to_spectrum(
        np.array([10.0, 100.0, 550.0, 2000.0]),
        np.zeros(4),
        curve,
    )
    assert np.allclose(result, [0.0, 0.0, 2.0 * np.log(5.5) / np.log(10.0), 0.0])


def test_reject_invalid_calibration(tmp_path):
    file_path = tmp_path / "bad.txt"
    file_path.write_text("not a calibration file", encoding="utf-8")
    try:
        load_calibration(file_path)
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid calibration should be rejected")



def test_load_decimal_comma_semicolon_calibration_file(tmp_path):
    file_path = tmp_path / "mic_decimal_comma.txt"
    file_path.write_text(
        "20,0; -1,5\n100,0; 0,0\n1000,0; 2,0\n",
        encoding="utf-8",
    )
    curve = load_calibration(file_path)
    np.testing.assert_allclose(curve.frequencies_hz, [20, 100, 1000])
    np.testing.assert_allclose(curve.correction_db, [-1.5, 0.0, 2.0])
