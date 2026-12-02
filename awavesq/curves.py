"""Frequency-response text import for REW-style FRD/TXT/CSV files."""
from __future__ import annotations

from pathlib import Path
import re

import numpy as np


def load_frequency_response(path: str | Path) -> tuple[np.ndarray, np.ndarray]:
    """Load frequency and magnitude-dB columns, ignoring optional phase columns."""
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(file_path)
    rows: list[tuple[float, float]] = []
    for line in file_path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "*", "//")):
            continue
        if ";" in stripped:
            parts = stripped.split(";")
        elif "\t" in stripped:
            parts = stripped.split("\t")
        else:
            whitespace_parts = stripped.split()
            parts = whitespace_parts if len(whitespace_parts) > 1 else (
                stripped.split(",") if "," in stripped else whitespace_parts
            )
        values: list[float] = []
        for part in parts:
            try:
                values.append(float(part.strip().strip(",").replace(",", ".")))
            except ValueError:
                continue
        if len(values) >= 2 and values[0] > 0 and np.isfinite(values[0]) and np.isfinite(values[1]):
            rows.append((values[0], values[1]))
    if len(rows) < 3:
        raise ValueError("В файле найдено меньше трёх точек частота/уровень.")
    data = np.asarray(rows, dtype=float)
    data = data[np.argsort(data[:, 0])]
    # Average duplicate frequencies rather than arbitrarily selecting one row.
    frequencies, inverse = np.unique(data[:, 0], return_inverse=True)
    levels = np.bincount(inverse, weights=data[:, 1]) / np.bincount(inverse)
    if frequencies.size < 3:
        raise ValueError("После удаления повторов осталось меньше трёх частотных точек.")
    return frequencies, levels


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
