import numpy as np

from awavesq.curves import (
    interpolate_response,
    load_frequency_response,
    normalize_response,
)


def test_load_rew_style_response_with_optional_phase(tmp_path):
    path = tmp_path / "response.txt"
    path.write_text("* REW export\n20  -4.0  12.0\n100 0.0 30.0\n1000 2.0 90.0\n", encoding="utf-8")
    frequencies, response = load_frequency_response(path)
    np.testing.assert_allclose(frequencies, [20, 100, 1000])
    np.testing.assert_allclose(response, [-4, 0, 2])


def test_normalize_response_uses_median_reference_band():
    f = np.array([400, 500, 700, 1000, 1200], dtype=float)
    db = np.array([3, 2, 4, 6, 8], dtype=float)
    result = normalize_response(f, db)
    assert np.median(result[1:4]) == 0


def test_interpolate_response_is_log_frequency():
    f = np.array([100, 1000], dtype=float)
    db = np.array([0, 20], dtype=float)
    result = interpolate_response(f, db, np.array([100, np.sqrt(100000), 1000]))
    np.testing.assert_allclose(result, [0, 10, 20])



def test_load_decimal_comma_semicolon_frequency_response(tmp_path):
    path = tmp_path / "response_decimal_comma.txt"
    path.write_text(
        "20,0; -4,0\n100,0; 0,0\n1000,0; 2,0\n",
        encoding="utf-8",
    )
    frequencies, response = load_frequency_response(path)
    np.testing.assert_allclose(frequencies, [20, 100, 1000])
    np.testing.assert_allclose(response, [-4, 0, 2])
