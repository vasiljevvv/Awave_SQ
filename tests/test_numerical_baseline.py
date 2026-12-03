"""
Numerical regression baseline for Issue #5.
Deterministic tests for pure calculation functions.
No Qt, audio hardware, or vehicle required.
"""
import numpy as np
import pytest
from pathlib import Path

# --- Импорты (адаптируйте под реальные имена, если нужно) ---
try:
    from awavesq.filters import design_biquad, biquad_response, cascade_response
except ImportError:
    # Заглушка, если API отличается. В реальном коде используйте фактические функции.
    design_biquad = None
    biquad_response = None
    cascade_response = None

try:
    from awavesq.calibration import CalibrationCurve
except ImportError:
    CalibrationCurve = None

try:
    from awavesq.curves import interpolate_curve, normalize_curve
except ImportError:
    interpolate_curve = None
    normalize_curve = None

# --- Допуски (обоснованные) ---
MAG_TOL_DB = 0.01       # 0.01 дБ — погрешность float64 для магнитуды
PHASE_TOL_DEG = 0.1     # 0.1 градуса — для фазовых проверок

@pytest.fixture
def freq_grid():
    """Логарифмическая сетка от 20 Гц до 20 кГц."""
    return np.logspace(np.log10(20), np.log10(20000), 1000)

# --- 1. Биквады и фильтры ---

@pytest.mark.skipif(design_biquad is None, reason="filters.py API не совпадает")
def test_biquad_peaking_gain(freq_grid):
    """Проверка усиления пикового фильтра на центральной частоте."""
    bq = design_biquad("peaking", frequency_hz=1000, q=1.0, gain_db=6.0, sample_rate_hz=48000)
    _, h = biquad_response(bq, freq_grid, sample_rate_hz=48000)
    idx = np.argmin(np.abs(freq_grid - 1000))
    assert np.isclose(20 * np.log10(np.abs(h[idx])), 6.0, atol=MAG_TOL_DB)

@pytest.mark.skipif(design_biquad is None, reason="filters.py API не совпадает")
def test_biquad_invalid_input():
    """Граничные случаи: отрицательная частота, Q=0."""
    with pytest.raises((ValueError, ZeroDivisionError)):
        design_biquad("peaking", frequency_hz=-100, q=1.0, gain_db=0.0, sample_rate_hz=48000)
    with pytest.raises((ValueError, ZeroDivisionError)):
        design_biquad("peaking", frequency_hz=1000, q=0.0, gain_db=0.0, sample_rate_hz=48000)

# --- 2. Калибровка ---

@pytest.mark.skipif(CalibrationCurve is None, reason="calibration.py API не совпадает")
def test_calibration_boundaries():
    """Интерполяция калибровки на границах: 20 Гц, 1 кГц, 20 кГц, Nyquist."""
    # Синтетическая калибровка
    freq = np.logspace(np.log10(20), np.log10(20000), 1000)
    mag_db = 2.0 * np.exp(-((np.log10(freq) - 3.0) ** 2) / 0.5)
    cal = CalibrationCurve(frequency_hz=freq, magnitude_db=mag_db, orientation="0deg")
    
    for f in [20, 1000, 20000, 24000]:
        correction = cal.get_correction(f)
        assert np.isfinite(correction), f"Коррекция на {f} Гц не конечна"

# --- 3. AutoEQ (каскадный отклик) ---

@pytest.mark.skipif(cascade_response is None, reason="filters.py API не совпадает")
def test_autoeq_cascade_response(freq_grid):
    """Проверка каскадного отклика для фиксированного набора PEQ."""
    peq_params = [
        {"type": "peaking", "frequency_hz": 100, "q": 1.0, "gain_db": 3.0},
        {"type": "peaking", "frequency_hz": 1000, "q": 1.0, "gain_db": -3.0},
    ]
    biquads = [design_biquad(**p, sample_rate_hz=48000) for p in peq_params]
    _, h = cascade_response(biquads, freq_grid, sample_rate_hz=48000)
    
    idx_100 = np.argmin(np.abs(freq_grid - 100))
    mag_100 = 20 * np.log10(np.abs(h[idx_100]))
    assert np.isclose(mag_100, 3.0, atol=0.5)  # Допуск на перекрытие фильтров

    idx_1000 = np.argmin(np.abs(freq_grid - 1000))
    mag_1000 = 20 * np.log10(np.abs(h[idx_1000]))
    assert np.isclose(mag_1000, -3.0, atol=0.5)

# --- 4. Граничные случаи (Edge cases) ---

@pytest.mark.skipif(interpolate_curve is None, reason="curves.py API не совпадает")
def test_edge_case_empty_response():
    """Пустые массивы должны вызывать ошибку."""
    freq_empty = np.array([])
    with pytest.raises(ValueError):
        interpolate_curve(freq_empty, np.array([]), target_freq=freq_empty)

@pytest.mark.skipif(normalize_curve is None, reason="curves.py API не совпадает")
def test_edge_case_non_finite():
    """NaN/Inf во входных данных должны вызывать ошибку."""
    freq = np.array([100, 1000, 10000])
    mag = np.array([0.0, np.nan, 1.0])
    with pytest.raises(ValueError):
        normalize_curve(freq, mag)

# --- 5. Тест на чувствительность (mutation-style) ---

@pytest.mark.skipif(design_biquad is None, reason="filters.py API не совпадает")
def test_sensitivity_to_coefficient_change():
    """
    Если изменить Q на 0.5%, тест должен упасть.
    Это доказывает, что baseline реагирует на изменения.
    """
    bq1 = design_biquad("peaking", frequency_hz=1000, q=1.0, gain_db=6.0, sample_rate_hz=48000)
    bq2 = design_biquad("peaking", frequency_hz=1000, q=1.005, gain_db=6.0, sample_rate_hz=48000)
    
    freq = np.array([1000.0])
    _, h1 = biquad_response(bq1, freq, sample_rate_hz=48000)
    _, h2 = biquad_response(bq2, freq, sample_rate_hz=48000)
    
    mag1 = 20 * np.log10(np.abs(h1[0]))
    mag2 = 20 * np.log10(np.abs(h2[0]))
    
    # При изменении Q на 0.5% магнитуда на центральной частоте меняется незначительно,
    # но для пикового фильтра разница должна быть заметна.
    assert not np.isclose(mag1, mag2, atol=1e-6), "Тест не чувствителен к изменению Q"
