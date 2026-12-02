"""Level matching helpers for calibrated per-speaker SPL measurements."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LevelMatch:
    speaker_id: str
    measured_spl_db: float
    target_spl_db: float
    trim_db: float


def calculate_level_match(speaker_id: str, measured_spl_db: float, target_spl_db: float) -> LevelMatch:
    measured = float(measured_spl_db)
    target = float(target_spl_db)
    if not -20.0 <= measured <= 140.0:
        raise ValueError("Измеренный SPL должен быть в диапазоне −20…140 dB SPL.")
    if not 40.0 <= target <= 120.0:
        raise ValueError("Целевой SPL должен быть в диапазоне 40…120 dB SPL.")
    return LevelMatch(str(speaker_id), measured, target, target - measured)


def pair_difference_db(left_spl_db: float, right_spl_db: float) -> float:
    return float(left_spl_db) - float(right_spl_db)
