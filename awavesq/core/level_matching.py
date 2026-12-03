"""Absolute SPL matching across loudspeaker channels.

All readings must be taken with the same stimulus, master volume, microphone
position and measurement bandwidth. The quietest measured channel defines the
common attainable target; louder channels are attenuated to it, never boosted.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Mapping


@dataclass(frozen=True)
class LevelMatch:
    speaker_id: str
    measured_spl_db: float
    target_spl_db: float
    trim_db: float


@dataclass(frozen=True)
class LevelMatchSet:
    target_spl_db: float
    reference_speaker_id: str
    matches: tuple[LevelMatch, ...]


def _validate_measured_spl(value: float, speaker_id: str) -> float:
    measured = float(value)
    if not isfinite(measured) or not -20.0 <= measured <= 140.0:
        raise ValueError(
            f"Измеренный SPL для «{speaker_id}» должен быть конечным значением "
            "в диапазоне −20…140 dB SPL."
        )
    return measured


def calculate_level_match(
    speaker_id: str, measured_spl_db: float, target_spl_db: float
) -> LevelMatch:
    measured = _validate_measured_spl(measured_spl_db, str(speaker_id))
    target = float(target_spl_db)
    if not isfinite(target) or not 40.0 <= target <= 120.0:
        raise ValueError("Целевой SPL должен быть конечным значением в диапазоне 40…120 dB.")
    return LevelMatch(str(speaker_id), measured, target, target - measured)


def calculate_common_level_matches(
    measurements: Mapping[str, float],
    *,
    target_spl_db: float | None = None,
) -> LevelMatchSet:
    """Match measured speakers to the quietest channel at the same system gain.

    An optional target may be lower than the quietest reading, but may not be
    higher: this workflow is an attenuation-only alignment and cannot promise
    unavailable acoustic output from a weak driver.
    """
    if not isinstance(measurements, Mapping) or len(measurements) < 2:
        raise ValueError("Для общего выравнивания нужны SPL-измерения минимум двух динамиков.")
    cleaned = {
        str(speaker_id): _validate_measured_spl(value, str(speaker_id))
        for speaker_id, value in measurements.items()
    }
    reference_speaker_id = min(cleaned, key=cleaned.get)
    quietest_spl = cleaned[reference_speaker_id]
    target = quietest_spl if target_spl_db is None else float(target_spl_db)
    if not isfinite(target) or not 40.0 <= target <= 120.0:
        raise ValueError("Общий целевой SPL должен находиться в диапазоне 40…120 dB.")
    if target > quietest_spl + 1e-9:
        raise ValueError(
            f"Цель {target:.1f} dB выше самого тихого динамика "
            f"«{reference_speaker_id}» ({quietest_spl:.1f} dB). "
            "Для общего выравнивания без усиления выберите цель не выше тихого динамика."
        )
    matches = tuple(
        LevelMatch(speaker_id, measured, target, target - measured)
        for speaker_id, measured in sorted(cleaned.items())
    )
    return LevelMatchSet(target, reference_speaker_id, matches)


def pair_difference_db(left_spl_db: float, right_spl_db: float) -> float:
    left = _validate_measured_spl(left_spl_db, "L")
    right = _validate_measured_spl(right_spl_db, "R")
    return left - right
