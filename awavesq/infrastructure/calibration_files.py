"""Filesystem parser for microphone calibration files."""
from __future__ import annotations
from pathlib import Path
import numpy as np
from awavesq.domain.calibration import CalibrationCurve

def load_calibration(path: str | Path) -> CalibrationCurve:
    """Load a two-column frequency/correction file (REW-style TXT/CSV/FRD)."""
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
        if len(values) >= 2 and values[0] > 0:
            rows.append((values[0], values[1]))
    if len(rows) < 3:
        raise ValueError("В файле найдено меньше трёх корректных точек частота/дБ.")
    data = np.asarray(rows, dtype=float)
    data = data[np.argsort(data[:, 0])]
    # Remove duplicate frequency entries, keeping the last value.
    _unique_freqs, reverse_indices = np.unique(data[::-1, 0], return_index=True)
    selected = data[::-1][reverse_indices]
    selected = selected[np.argsort(selected[:, 0])]
    if len(selected) < 3 or not np.all(np.isfinite(selected)):
        raise ValueError("Калибровочный файл содержит некорректные данные.")
    if selected[0, 0] <= 0 or selected[-1, 0] <= selected[0, 0]:
        raise ValueError("Некорректный диапазон частот в калибровочном файле.")
    if np.max(np.abs(selected[:, 1])) > 30:
        raise ValueError("Поправка превышает ±30 дБ; проверьте формат файла.")
    return CalibrationCurve(
        frequencies_hz=selected[:, 0], correction_db=selected[:, 1],
        source=str(file_path),
    )
