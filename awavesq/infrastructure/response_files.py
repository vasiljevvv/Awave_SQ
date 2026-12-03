"""File adapter for importing measured frequency-response text files."""
from pathlib import Path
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
