"""Rule-based workflow assistant for safe, confidence-aware tuning automation.

The assistant never performs hardware actions. It evaluates a serializable project
snapshot and returns the next safe action, blockers, and warnings for the UI.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True)
class TuningAdvice:
    stage_id: str
    title: str
    message: str
    action_label: str
    page_index: int | None
    status: str
    blockers: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    confidence: float = 1.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _truth(snapshot: Mapping[str, Any], key: str) -> bool:
    return bool(snapshot.get(key, False))


def evaluate_tuning_workflow(snapshot: Mapping[str, Any]) -> TuningAdvice:
    """Return the next actionable step from a project/workflow snapshot.

    Expected keys are deliberately explicit. Missing data are treated as
    incomplete, never as successful. The function is pure and deterministic.
    """
    if not isinstance(snapshot, Mapping):
        raise TypeError("Снимок состояния должен быть отображением.")

    if not _truth(snapshot, "project_exists"):
        return TuningAdvice(
            "project", "Создать проект",
            "Для начала измерительной сессии нужен отдельный проект.",
            "Создать или открыть проект", 0, "blocked",
            ("Проект не выбран.",), confidence=1.0,
        )

    if not _truth(snapshot, "speaker_selected"):
        return TuningAdvice(
            "speaker", "Выбрать динамик",
            "Выберите компонент на схеме автомобиля. Это привяжет измерение к нужному каналу и истории.",
            "Открыть схему динамиков", 1, "blocked",
            ("Не выбран динамик.",),
        )

    if not _truth(snapshot, "microphone_selected"):
        return TuningAdvice(
            "microphone", "Проверить микрофон",
            "Выберите USB-микрофон и проверьте его доступность.",
            "Открыть настройки микрофона", 2, "blocked",
            ("Микрофон не выбран или недоступен.",),
        )

    if not _truth(snapshot, "calibration_valid"):
        return TuningAdvice(
            "calibration", "Подтвердить калибровку",
            "Калибровочный файл не подтверждён. Автоматически считать микрофон линейным нельзя.",
            "Проверить калибровку", 2, "blocked",
            ("Нет подтверждённой калибровки для выбранного микрофона и ориентации.",),
        )

    if not _truth(snapshot, "measurement_ready"):
        return TuningAdvice(
            "mmm", "Выполнить MMM",
            "Сначала измерьте выбранный динамик. Перед запуском проверьте Mute остальных полос и одинаковую мастер-громкость для всех компонентов.",
            "Запустить MMM", 3, "ready",
            ("Нет пригодного исходного MMM или импортированного REW-измерения.",),
        )

    quality = snapshot.get("measurement_quality") or {}
    if not isinstance(quality, Mapping):
        quality = {}
    quality_blockers: list[str] = []
    quality_warnings: list[str] = []
    if quality.get("clipped") is True:
        quality_blockers.append("Обнаружено клиппирование входной записи.")
    if quality.get("routing_valid") is False:
        quality_blockers.append("Маршрутизация измерения не подтверждена.")
    if quality.get("calibration_coverage_valid") is False:
        quality_blockers.append("Калибровка не покрывает рабочий диапазон динамика.")
    if quality.get("snr_db") is not None:
        try:
            snr = float(quality["snr_db"])
            if snr < float(snapshot.get("minimum_snr_db", 20.0)):
                quality_blockers.append(
                    f"Недостаточное отношение сигнал/шум: {snr:.1f} dB."
                )
        except (TypeError, ValueError):
            quality_blockers.append("Метрика SNR содержит некорректное значение.")
    if quality.get("repeatability_p95_db") is not None:
        try:
            repeatability = float(quality["repeatability_p95_db"])
            if repeatability > float(snapshot.get("maximum_repeatability_p95_db", 1.0)):
                quality_blockers.append(
                    f"Повторные MMM нестабильны: P95 {repeatability:.2f} dB."
                )
        except (TypeError, ValueError):
            quality_blockers.append("Метрика повторяемости содержит некорректное значение.")
    if quality.get("absolute_spl_available") is False:
        quality_warnings.append(
            "MMM нормирован: абсолютный SPL по этой записи определить нельзя."
        )
    if quality_blockers:
        return TuningAdvice(
            "measurement_quality", "Повторить измерение",
            "Качество исходных данных недостаточно для безопасного расчёта фильтров.",
            "Исправить условия и повторить MMM", 3, "blocked",
            tuple(quality_blockers), tuple(quality_warnings), confidence=0.98,
        )

    if not _truth(snapshot, "target_and_crossover_ready"):
        return TuningAdvice(
            "target_crossover", "Настроить цель и кроссовер",
            "Подберите акустические границы полос и подтвердите уровень целевой кривой до запуска AutoEQ.",
            "Перейти к цели и кроссоверу", 4, "ready",
            ("Целевая кривая или акустический кроссовер ещё не подтверждены.",),
            tuple(quality_warnings),
        )

    if not _truth(snapshot, "autoeq_ready"):
        return TuningAdvice(
            "autoeq", "Рассчитать AutoEQ",
            "Исходные данные и границы полос готовы. Рассчитайте полный набор PEQ и проверьте запас цифрового уровня.",
            "Рассчитать AutoEQ", 5, "ready", (),
            tuple(quality_warnings),
        )

    if not _truth(snapshot, "post_eq_validation_passed"):
        return TuningAdvice(
            "validation", "Проверить результат AutoEQ",
            "После переноса полного набора фильтров в DSP выполните независимое контрольное MMM. Прогноз AutoEQ не заменяет физическую проверку.",
            "Выполнить контрольное MMM", 6, "ready", (),
            tuple(quality_warnings),
        )

    if not _truth(snapshot, "validation_repeatable"):
        return TuningAdvice(
            "validation_repeatability", "Проверить повторяемость",
            "Результат контрольного MMM нельзя принять без повторного измерения с достаточной повторяемостью.",
            "Повторить контрольное MMM", 6, "ready",
            ("Повторяемость контрольных измерений не подтверждена.",),
            tuple(quality_warnings),
        )

    if not _truth(snapshot, "level_alignment_ready"):
        return TuningAdvice(
            "level_alignment", "Согласовать уровни",
            "Сравните абсолютные SPL всех основных компонентов при неизменной мастер-громкости. Общую цель задаёт самый тихий компонент; остальные только ослабляются.",
            "Перейти к согласованию уровней", 7, "ready", (),
            tuple(quality_warnings),
        )

    if not _truth(snapshot, "sweep_integration_ready"):
        return TuningAdvice(
            "sweep", "Свести полосы",
            "Выполните стационарные Sweep-измерения с одной акустической временной опорой. После изменения задержки, полярности или кроссовера нужен повторный Sweep.",
            "Открыть фазовое согласование", 8, "ready", (),
            tuple(quality_warnings),
        )

    return TuningAdvice(
        "complete", "Основная настройка завершена",
        "Все обязательные этапы отмечены. После любых изменений DSP повторите соответствующие измерения и проверку.",
        "Открыть отчёт проекта", None, "complete", (),
        tuple(quality_warnings), confidence=0.95,
    )
