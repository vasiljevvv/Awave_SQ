"""Deterministic periodic pink-noise stimulus generation for MMM."""
from __future__ import annotations

import numpy as np


def generate_periodic_pink_noise(
    sample_rate: int,
    duration_seconds: float = 65536 / 48000,
    level_dbfs: float = -3.0,
    seed: int = 20261202,
) -> np.ndarray:
    """Create the established 65536-sample periodic pink-noise stimulus."""
    if sample_rate < 8000:
        raise ValueError("Частота дискретизации должна быть не ниже 8 кГц.")
    if not -30.0 <= level_dbfs <= -0.1:
        raise ValueError("Пиковый уровень шума должен быть от -30 до -0,1 dBFS.")
    count = 65536
    rng = np.random.default_rng(seed)
    spectrum = np.fft.rfft(rng.standard_normal(count))
    frequencies = np.fft.rfftfreq(count, 1.0 / sample_rate)
    weights = np.zeros_like(frequencies)
    weights[1:] = 1.0 / np.sqrt(frequencies[1:])
    spectrum *= weights
    noise = np.fft.irfft(spectrum, n=count)
    noise -= np.mean(noise)
    peak = float(np.max(np.abs(noise)))
    if peak <= 0 or not np.isfinite(peak):
        raise RuntimeError("Не удалось сформировать тестовый сигнал.")
    noise *= (10.0 ** (level_dbfs / 20.0)) / peak
    return np.asarray(noise, dtype=np.float32)
