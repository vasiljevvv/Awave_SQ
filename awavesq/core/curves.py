"""Deterministic frequency-response normalization and interpolation."""
from __future__ import annotations

import numpy as np


def normalize_response(
    frequencies_hz: np.ndarray,
    response_db: np.ndarray,
    reference_band_hz: tuple[float, float] = (500.0, 1000.0),
) -> np.ndarray:
    """Normalize a response to the median level in a reference frequency band."""
    frequencies = np.asarray(frequencies_hz, dtype=float)
    response = np.asarray(response_db, dtype=float)
    if frequencies.shape != response.shape:
        raise ValueError("Частотная ось и АЧХ должны иметь одинаковый размер.")
    mask = (
        (frequencies >= reference_band_hz[0])
        & (frequencies <= reference_band_hz[1])
        & np.isfinite(response)
    )
    if np.count_nonzero(mask) < 3:
        raise ValueError("Для нормировки требуется минимум три точки в полосе 500–1000 Hz.")
    return response - float(np.median(response[mask]))


def interpolate_response(
    source_frequencies_hz: np.ndarray,
    source_response_db: np.ndarray,
    target_frequencies_hz: np.ndarray,
) -> np.ndarray:
    """Interpolate magnitude response on a logarithmic frequency axis."""
    source_f = np.asarray(source_frequencies_hz, dtype=float)
    source_db = np.asarray(source_response_db, dtype=float)
    target_f = np.asarray(target_frequencies_hz, dtype=float)
    if source_f.shape != source_db.shape or source_f.size < 2:
        raise ValueError("Некорректный исходный частотный массив.")
    if np.any(source_f <= 0) or np.any(np.diff(source_f) <= 0):
        raise ValueError("Исходные частоты должны быть положительными и возрастающими.")
    result = np.interp(
        np.log(np.maximum(target_f, source_f[0])),
        np.log(source_f),
        source_db,
        left=source_db[0],
        right=source_db[-1],
    )
    return result
