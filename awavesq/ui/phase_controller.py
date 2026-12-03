"""Phase alignment and sweep workflow UI controller."""
import json
from datetime import datetime
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)

from awavesq.application.dsp_service import dsp_calculationsfrom awavesq.application.dsp_service import dsp_calculations
from awavesq.ui.workers import SweepWorker


class PhaseControllerMixin:
    """Owns sweep measurement UI, phase analysis and crossover-sum review."""

    def phase_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        title = QLabel("09. Сведение полос: Sweep и временная опора")
        title.setStyleSheet("font-size:18pt;font-weight:650")
        layout.addWidget(title)
        intro = QLabel(
            "Измерение выполняется строго по одному динамику за этап. Правый CDT ES-02A "
            "остаётся постоянной акустической временной опорой на канале R. "
            "Для каждого следующего динамика свиптон подаётся только на канал L."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        self.sweep_steps = [
            {"name": "Широкополосник — правый CDT ES-02A", "speaker_id": "wide_r", "channel": "R"},
            {"name": "Широкополосник — левый CDT ES-02A", "speaker_id": "wide_l", "channel": "L"},
            {"name": "Мидбас — левый Best Balance R6", "speaker_id": "mid_l", "channel": "L"},
            {"name": "Мидбас — правый Best Balance R6", "speaker_id": "mid_r", "channel": "L"},
            {"name": "Тыловой динамик — левый (модель не задана)", "speaker_id": "rear_l", "channel": "L"},
            {"name": "Тыловой динамик — правый (модель не задана)", "speaker_id": "rear_r", "channel": "L"},
            {"name": "Сабвуфер — Recoil PW10D2", "speaker_id": "sub", "channel": "L"},
        ]
        self.sweep_step_index = 0
        self.sweep_completed_steps = set()
        self.sweep_results = {}
        self.sweep_analysis_by_speaker = {}
        self.sweep_sum_response = None
        self.sweep_sum_responses = {}

        progress = QGroupBox("Порядок измерений")
        progress_layout = QVBoxLayout(progress)
        self.sweep_progress = QLabel()
        self.sweep_progress.setWordWrap(True)
        progress_layout.addWidget(self.sweep_progress)
        self.sweep_stage = QLabel()
        self.sweep_stage.setWordWrap(True)
        self.sweep_stage.setStyleSheet(
            "padding:12px;border:1px solid #3b718d;border-radius:7px;"
            "background:#172b38;color:#dceef8;font-size:11pt;font-weight:600"
        )
        progress_layout.addWidget(self.sweep_stage)
        self.sweep_upcoming = QLabel()
        self.sweep_upcoming.setWordWrap(True)
        progress_layout.addWidget(self.sweep_upcoming)
        layout.addWidget(progress)

        phase_group = QGroupBox("Фазовое согласование на частотах раздела")
        phase_layout = QVBoxLayout(phase_group)
        self.sweep_phase_table = QTableWidget(0, 6)
        self.sweep_phase_table.setHorizontalHeaderLabels([
            "Пара динамиков", "Fc, Hz", "Δφ, °", "Δarrival, ms",
            "Рекомендуемая задержка", "Остаток, °",
        ])
        self.sweep_phase_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.sweep_phase_table.setMaximumHeight(230)
        phase_layout.addWidget(self.sweep_phase_table)
        self.sweep_phase_status = QLabel(
            "Фазовые рекомендации появятся после измерения соответствующих динамиков."
        )
        self.sweep_phase_status.setWordWrap(True)
        phase_layout.addWidget(self.sweep_phase_status)
        refresh_phase = QPushButton("Пересчитать фазовые рекомендации")
        refresh_phase.clicked.connect(self.refresh_sweep_phase_table)
        phase_layout.addWidget(refresh_phase)
        self.sweep_sum_button = QPushButton("Рассчитать когерентную сумму измеренных полос")
        self.sweep_sum_button.clicked.connect(self.calculate_sweep_sum)
        phase_layout.addWidget(self.sweep_sum_button)
        self.sweep_sum_status = QLabel(
            "Суммирование доступно после Sweep всех пяти основных компонентов при одной точке микрофона."
        )
        self.sweep_sum_status.setWordWrap(True)
        phase_layout.addWidget(self.sweep_sum_status)

        optimizer_group = QGroupBox("Подбор Phase Rotation и полярности — расчётные кандидаты")
        optimizer_layout = QVBoxLayout(optimizer_group)
        optimizer_intro = QLabel(
            "Оптимизатор анализирует только выбранную пару по комплексным Sweep-данным. "
            "Phase Rotation перебирается от 0° до 360° с шагом 6°, полярность — отдельно. "
            "Результат является рекомендацией: DSP не изменяется автоматически."
        )
        optimizer_intro.setWordWrap(True)
        optimizer_layout.addWidget(optimizer_intro)
        optimizer_form = QFormLayout()
        self.phase_pair_combo = QComboBox()
        self.phase_pair_combo.addItem("CDT L + Midbass L — около 400 Hz", ("wide_l", "mid_l", "wide_l", "hpf_frequency_hz", 400.0))
        self.phase_pair_combo.addItem("CDT R + Midbass R — около 400 Hz", ("wide_r", "mid_r", "wide_r", "hpf_frequency_hz", 400.0))
        self.phase_pair_combo.addItem("Midbass L + Sub — около 70 Hz", ("mid_l", "sub", "mid_l", "hpf_frequency_hz", 70.0))
        self.phase_pair_combo.addItem("Midbass R + Sub — около 70 Hz", ("mid_r", "sub", "mid_r", "hpf_frequency_hz", 70.0))
        optimizer_form.addRow("Пара:", self.phase_pair_combo)
        optimizer_layout.addLayout(optimizer_form)
        self.phase_optimizer_button = QPushButton("Рассчитать кандидатов")
        self.phase_optimizer_button.clicked.connect(self.run_phase_optimizer)
        optimizer_layout.addWidget(self.phase_optimizer_button)
        self.phase_optimizer_table = QTableWidget(0, 6)
        self.phase_optimizer_table.setHorizontalHeaderLabels([
            "№", "Rotation", "Polarity", "Средняя когерентность",
            "P10 когерентности", "Точек",
        ])
        self.phase_optimizer_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.phase_optimizer_table.setMaximumHeight(220)
        optimizer_layout.addWidget(self.phase_optimizer_table)
        self.phase_optimizer_status = QLabel(
            "Кандидаты не рассчитаны. Требуются два качественных Sweep-измерения одной пары."
        )
        self.phase_optimizer_status.setWordWrap(True)
        optimizer_layout.addWidget(self.phase_optimizer_status)
        phase_layout.addWidget(optimizer_group)
        layout.addWidget(phase_group)

        route = QGroupBox("Маршрутизация аудиоканалов")
        route_layout = QFormLayout(route)
        self.sweep_output = QComboBox()
        self.sweep_reference = QLabel()
        self.sweep_measurement = QLabel()
        route_layout.addRow("Выходное устройство", self.sweep_output)
        route_layout.addRow("Канал временной опоры", self.sweep_reference)
        route_layout.addRow("Канал свиптона", self.sweep_measurement)
        layout.addWidget(route)

        rules = QGroupBox("Проверка DSP перед каждым этапом")
        rules_layout = QVBoxLayout(rules)
        self.sweep_route_confirm = QCheckBox(
            "Матрица DSP настроена по схеме, указанной для текущего этапа"
        )
        self.sweep_mute_confirm = QCheckBox(
            "Включён только выбранный измеряемый динамик и правый CDT на канале R; остальные выходы в Mute"
        )
        self.sweep_previous_mute_confirm = QCheckBox()
        self.sweep_gate_confirm = QCheckBox(
            "Noise Gate, автоотключение и другие алгоритмы, способные прерывать сигнал, выключены"
        )
        self.sweep_volume_confirm = QCheckBox(
            "Мастер-громкость, DSP Gain и уровень воспроизведения неизменны на всех семи этапах"
        )
        self.sweep_position_confirm = QCheckBox(
            "Микрофон закреплён в одной точке и с одной ориентацией на всех этапах Sweep"
        )
        for control in (
            self.sweep_route_confirm, self.sweep_mute_confirm,
            self.sweep_previous_mute_confirm, self.sweep_gate_confirm,
            self.sweep_volume_confirm, self.sweep_position_confirm
        ):
            rules_layout.addWidget(control)
        layout.addWidget(rules)

        note = QLabel(
            "Важно: правый CDT ES-02A на R не отключается после первого измерения. "
            "На всех последующих этапах он продолжает воспроизводить временные маркеры. "
            "Ранее измеренные динамики, подключённые к L, необходимо отключать в DSP "
            "перед переходом к следующему измерению."
        )
        note.setWordWrap(True)
        note.setStyleSheet("padding:10px;border:1px solid #304c60;border-radius:7px;background:#172630;color:#c8d8e5")
        layout.addWidget(note)

        buttons = QHBoxLayout()
        self.sweep_confirm_button = QPushButton("Подтвердить подготовку текущего этапа")
        self.sweep_confirm_button.setProperty("role", "primary")
        self.sweep_confirm_button.clicked.connect(self.check_sweep_readiness)
        buttons.addWidget(self.sweep_confirm_button)
        self.sweep_start_button = QPushButton("Начать Sweep")
        self.sweep_start_button.setEnabled(False)
        self.sweep_start_button.clicked.connect(self.start_sweep_measurement)
        buttons.addWidget(self.sweep_start_button)
        self.sweep_cancel_button = QPushButton("Остановить")
        self.sweep_cancel_button.setProperty("role", "danger")
        self.sweep_cancel_button.setEnabled(False)
        self.sweep_cancel_button.clicked.connect(self.cancel_sweep_measurement)
        buttons.addWidget(self.sweep_cancel_button)
        self.sweep_repeat_button = QPushButton("Повторить этап")
        self.sweep_repeat_button.setEnabled(False)
        self.sweep_repeat_button.clicked.connect(self.repeat_sweep_measurement)
        buttons.addWidget(self.sweep_repeat_button)
        self.sweep_next_button = QPushButton("Следующий этап")
        self.sweep_next_button.setEnabled(False)
        self.sweep_next_button.clicked.connect(self.next_sweep_step)
        buttons.addWidget(self.sweep_next_button)
        layout.addLayout(buttons)

        self.sweep_status = QLabel(
            "Sweep-движок подключён. Выполните проверку маршрутизации и Mute перед запуском."
        )
        self.sweep_status.setWordWrap(True)
        self.sweep_status.setStyleSheet("padding:10px;border:1px solid #8a713d;border-radius:7px;background:#2b2418;color:#f0d7a8")
        layout.addWidget(self.sweep_status)
        layout.addStretch()
        self.update_sweep_route_preview()
        self.addtab("09 Сведение", w)

    def update_sweep_route_preview(self, index=None):
        if not hasattr(self, "sweep_steps"):
            return
        step = self.sweep_steps[self.sweep_step_index]
        total = len(self.sweep_steps)
        done = len(self.sweep_completed_steps)
        progress_lines = []
        for i, item in enumerate(self.sweep_steps):
            marker = "✓" if i in self.sweep_completed_steps else ("▶" if i == self.sweep_step_index else "○")
            progress_lines.append(f"{marker} {i + 1}. {item['name']}")
        self.sweep_progress.setText("\n".join(progress_lines))
        self.sweep_stage.setText(
            f"Текущий этап: {self.sweep_step_index + 1} из {total} — {step['name']}"
        )
        upcoming = self.sweep_steps[self.sweep_step_index + 1]["name"] if self.sweep_step_index + 1 < total else "Последний этап"
        self.sweep_upcoming.setText(f"Следующий этап: {upcoming}. Завершено: {done} из {total}.")
        if step["channel"] == "R":
            self.sweep_reference.setText("R — правый CDT ES-02A: свиптон + временные маркеры")
            self.sweep_measurement.setText("R — правый CDT ES-02A; все остальные выходы DSP в Mute")
        else:
            self.sweep_reference.setText("R — правый CDT ES-02A: постоянная временная опора / маркеры")
            self.sweep_measurement.setText(f"L — свиптон только на: {step['name']}")
        previous_left = [
            item["name"] for i, item in enumerate(self.sweep_steps[:self.sweep_step_index])
            if item["channel"] == "L"
        ]
        if previous_left:
            names = ", ".join(previous_left)
            self.sweep_previous_mute_confirm.setText(
                f"Подтверждаю: ранее измеренные динамики на L отключены (Mute): {names}"
            )
            self.sweep_previous_mute_confirm.setVisible(True)
            self.sweep_previous_mute_confirm.setChecked(False)
        else:
            self.sweep_previous_mute_confirm.setText(
                "Ранее измеренных динамиков на L ещё нет; все невыбранные выходы DSP должны быть в Mute"
            )
            self.sweep_previous_mute_confirm.setVisible(True)
            self.sweep_previous_mute_confirm.setChecked(False)
        for control in (
            self.sweep_route_confirm, self.sweep_mute_confirm, self.sweep_gate_confirm,
            self.sweep_volume_confirm, self.sweep_position_confirm,
        ):
            control.setChecked(False)
        self.sweep_start_button.setEnabled(False)
        self.sweep_repeat_button.setEnabled(self.sweep_step_index in self.sweep_completed_steps)
        self.sweep_next_button.setEnabled(
            self.sweep_step_index in self.sweep_completed_steps
            and self.sweep_step_index < len(self.sweep_steps) - 1
        )
        self.sweep_status.setText(
            f"Подготовка этапа {self.sweep_step_index + 1}/{total}. "
            "После подтверждения будет выполнена двухканальная запись Sweep с двумя "
            "акустическими маркерами для оценки clock drift."
        )

    def check_sweep_readiness(self):
        output_index = self.sweep_output.currentData()
        output = next((d for d in self.output_devices if d.index == output_index), None)
        input_device = self.selected_device()
        problems = []
        if output is None:
            problems.append("не выбрано выходное устройство")
        elif output.channels < 2:
            problems.append("выходное устройство не предоставляет два независимых канала L/R")
        if input_device is None:
            problems.append("не выбран USB-микрофон")
        if not self.sweep_route_confirm.isChecked():
            problems.append("не подтверждена маршрутизация L/R в DSP")
        if not self.sweep_mute_confirm.isChecked():
            problems.append("не подтверждено, что активны только нужные динамики")
        if not self.sweep_previous_mute_confirm.isChecked():
            problems.append("не подтверждено отключение ранее измеренных динамиков на L")
        if not self.sweep_gate_confirm.isChecked():
            problems.append("не подтверждено отключение Noise Gate и автоотключения сигнала")
        if not self.sweep_volume_confirm.isChecked():
            problems.append("не подтверждена неизменность мастер-громкости и DSP Gain")
        if not self.sweep_position_confirm.isChecked():
            problems.append("не подтверждено неизменное положение микрофона")
        if problems:
            self.sweep_status.setText("Подготовка не подтверждена:\n• " + "\n• ".join(problems))
            self.sweep_status.setStyleSheet("padding:10px;border:1px solid #bd5b5b;border-radius:7px;background:#301d22;color:#f2c6cb")
            self.statusBar().showMessage("Сведение: проверьте все условия текущего этапа.")
            return
        step = self.sweep_steps[self.sweep_step_index]
        if step["channel"] == "R":
            route_text = "Свиптон и маркеры: R; активен только правый CDT ES-02A."
        else:
            route_text = (
                f"Свиптон: L → {step['name']}; временные маркеры: R → правый CDT ES-02A. "
                "Ранее измеренные динамики на L подтверждены в Mute."
            )
        self.sweep_status.setText(
            f"Подготовка этапа {self.sweep_step_index + 1}/{len(self.sweep_steps)} подтверждена.\n"
            f"{route_text}\n"
            "Готово к записи: Sweep будет записан с микрофона, оба маркера будут "
            "использованы для коррекции clock drift."
        )
        self.sweep_start_button.setEnabled(True)
        self.sweep_status.setStyleSheet("padding:10px;border:1px solid #4b9b70;border-radius:7px;background:#172a22;color:#c5ead4")
        self.statusBar().showMessage("Схема текущего этапа сведения проверена.")
    def refresh_sweep_phase_table(self):
        if not hasattr(self, "sweep_phase_table"):
            return
        analyses = getattr(self, "sweep_analysis_by_speaker", {})
        pairs = (
            ("CDT L ↔ CDT R", "wide_r", "wide_l", 400.0, "wide_l", "hpf_frequency_hz"),
            ("Мидбас L ↔ CDT L", "wide_l", "mid_l", 400.0, "mid_l", "lpf_frequency_hz"),
            ("Мидбас R ↔ CDT R", "wide_r", "mid_r", 400.0, "mid_r", "lpf_frequency_hz"),
            ("Сабвуфер ↔ мидбас L", "mid_l", "sub", 70.0, "sub", "lpf_frequency_hz"),
            ("Сабвуфер ↔ мидбас R", "mid_r", "sub", 70.0, "sub", "lpf_frequency_hz"),
        )
        rows = []
        errors = []
        for label, reference_id, measured_id, default_fc, boundary_id, boundary_key in pairs:
            reference = analyses.get(reference_id)
            measured = analyses.get(measured_id)
            if reference is None or measured is None:
                continue
            frequency = default_fc
            state = self.speaker_workflows.get(boundary_id)
            crossover = getattr(state, "acoustic_crossover", None) if state else None
            if crossover and crossover.get(boundary_key):
                frequency = float(crossover[boundary_key])
            try:
                reference_phase = dsp_calculations.phase_at_frequency(reference, frequency)
                measured_phase = dsp_calculations.phase_at_frequency(measured, frequency)
                arrival_difference = (
                    measured.arrival_delay_ms - reference.arrival_delay_ms
                )
                alignment = dsp_calculations.calculate_phase_alignment(
                    reference_phase, measured_phase, frequency,
                    arrival_difference_ms=arrival_difference,
                )
                delay = alignment.delay_to_add_to_reference_ms
                if delay >= 0:
                    recommendation = f"Добавить reference +{delay:.3f} ms"
                else:
                    recommendation = f"Добавить measured +{abs(delay):.3f} ms"
                rows.append((
                    label, f"{frequency:.1f}",
                    f"{alignment.phase_difference_deg:+.1f}",
                    f"{arrival_difference:+.3f}",
                    recommendation,
                    f"{alignment.residual_phase_deg:+.2f}",
                ))
            except Exception as exc:
                errors.append(f"{label}: {exc}")
        self.sweep_phase_table.setRowCount(len(rows))
        for row_index, values in enumerate(rows):
            for column, value in enumerate(values):
                self.sweep_phase_table.setItem(
                    row_index, column, QTableWidgetItem(str(value))
                )
        if rows:
            self.sweep_phase_status.setText(
                f"Рассчитано {len(rows)} пар. Задержка выбрана по фазе на Fc с "
                "развёрткой неоднозначности 2π по измеренной разнице времени прихода. "
                "Положительное значение задерживает reference; отрицательное — measured. "
                "Это относительные рекомендации, а не автоматическая запись в DSP."
            )
        else:
            self.sweep_phase_status.setText(
                "Пока недостаточно парных Sweep-измерений для фазового сравнения."
            )
        if errors:
            self.sweep_phase_status.setText(
                self.sweep_phase_status.text() + " Ошибки: " + "; ".join(errors)
            )

    def run_phase_optimizer(self):
        """Rank phase/polarity candidates from the selected pair's complex Sweep data."""
        if not hasattr(self, "phase_pair_combo"):
            return
        pair = self.phase_pair_combo.currentData()
        if not pair or len(pair) != 5:
            return
        first_id, second_id, boundary_id, boundary_key, default_fc = pair
        analyses = dict(getattr(self, "sweep_analysis_by_speaker", {}))
        if first_id not in analyses or second_id not in analyses:
            self.phase_optimizer_status.setText(
                f"Недостаточно данных: необходимы Sweep {first_id} и {second_id}."
            )
            self.phase_optimizer_table.setRowCount(0)
            return
        frequency = float(default_fc)
        state = self.speaker_workflows.get(boundary_id)
        crossover = getattr(state, "acoustic_crossover", None) if state else None
        if crossover and crossover.get(boundary_key):
            frequency = float(crossover[boundary_key])
        try:
            result = dsp_calculations.rank_phase_candidates(
                analyses[first_id], analyses[second_id], frequency,
                octave_width=1.0, points=512,
                minimum_marker_correlation=0.60,
                maximum_clock_drift_ppm=100.0,
            )
            self.phase_optimizer_result = result
            self.phase_optimizer_context = (first_id, second_id, frequency)
            self.phase_optimizer_table.setRowCount(8)
            for row, candidate in enumerate(result.candidates[:8]):
                values = (
                    str(row + 1), f"{candidate.rotation_deg}°",
                    "0°" if candidate.polarity == 1 else "180°",
                    f"{candidate.mean_coherence:.4f}",
                    f"{candidate.p10_coherence:.4f}",
                    str(candidate.valid_points),
                )
                for col, value in enumerate(values):
                    self.phase_optimizer_table.setItem(row, col, QTableWidgetItem(value))
            self.phase_optimizer_status.setText(
                f"Пара: {first_id} + {second_id}; Fc={frequency:.1f} Hz. "
                f"{result.quality_message} Лучший кандидат — только математическая рекомендация. "
                "Перед применением проверьте эквивалентные комбинации Rotation/Polarity: "
                "в текущей модели постоянный сдвиг 180° математически эквивалентен инверсии полярности. "
                "После ручного изменения DSP выполните новый Sweep и сравните результат."
            )
        except Exception as exc:
            self.phase_optimizer_result = None
            self.phase_optimizer_context = None
            self.phase_optimizer_table.setRowCount(0)
            self.phase_optimizer_status.setText(f"Подбор остановлен: {exc}")

    def _clear_phase_optimizer_results(self, reason="Измерения или настройки изменились."):
        self.phase_optimizer_result = None
        self.phase_optimizer_context = None
        if hasattr(self, "phase_optimizer_table"):
            self.phase_optimizer_table.setRowCount(0)
        if hasattr(self, "phase_optimizer_status"):
            self.phase_optimizer_status.setText(
                f"{reason} Повторите Sweep и пересчитайте фазовые кандидаты."
            )

    def calculate_sweep_sum(self):
        """Calculate separate local sums for the four actual crossover pairs.

        Summing every driver over the full spectrum would be physically
        misleading: unrelated bands and left/right channels are not one
        coherent source. Each result is therefore limited to one octave
        centered on its own acoustic crossover.
        """
        analyses = dict(getattr(self, "sweep_analysis_by_speaker", {}))
        pairs = (
            ("CDT L + Midbass L", "wide_l", "mid_l", "wide_l", "hpf_frequency_hz", 400.0),
            ("CDT R + Midbass R", "wide_r", "mid_r", "wide_r", "hpf_frequency_hz", 400.0),
            ("Midbass L + Sub", "mid_l", "sub", "mid_l", "hpf_frequency_hz", 70.0),
            ("Midbass R + Sub", "mid_r", "sub", "mid_r", "hpf_frequency_hz", 70.0),
        )
        missing = sorted({
            speaker_id for _label, first, second, *_rest in pairs
            for speaker_id in (first, second) if speaker_id not in analyses
        })
        if missing:
            QMessageBox.information(
                self, "Недостаточно Sweep-измерений",
                "Для попарного суммирования не хватает измерений: " + ", ".join(missing),
            )
            return
        results = {}
        export_dir = Path(self.project_data["project_dir"]) / "Exports" / "Sweep_Summation"
        try:
            export_dir.mkdir(parents=True, exist_ok=True)
            for label, first_id, second_id, boundary_id, boundary_key, default_fc in pairs:
                frequency = default_fc
                state = self.speaker_workflows.get(boundary_id)
                crossover = getattr(state, "acoustic_crossover", None) if state else None
                if crossover and crossover.get(boundary_key):
                    frequency = float(crossover[boundary_key])
                if not np.isfinite(frequency) or frequency <= 0:
                    raise ValueError(f"{label}: некорректная частота раздела.")
                # Sweep responses already contain the DSP state active during
                # measurement. Do not apply current settings a second time:
                # until a per-measurement DSP snapshot exists, summation uses
                # the measured complex responses without extra phase/gain offsets.
                result = dsp_calculations.coherent_sum_crossover_pair(
                    analyses, first_id, second_id, frequency,
                    octave_width=1.0, points=512,
                )
                pair_key = label
                results[pair_key] = result
                safe_name = pair_key.lower().replace(" + ", "_").replace(" ", "_")
                np.savetxt(
                    export_dir / f"{safe_name}.csv",
                    np.column_stack((
                        result.frequencies_hz, result.magnitude_db, result.phase_rad,
                    )),
                    delimiter=",", header="frequency_hz,magnitude_db,phase_rad", comments="",
                )
                np.savez_compressed(
                    export_dir / f"{safe_name}.npz",
                    frequencies_hz=result.frequencies_hz,
                    magnitude_db=result.magnitude_db,
                    phase_rad=result.phase_rad,
                )
            self.sweep_sum_responses = results
            self.sweep_sum_response = None
            self.refresh_frequency_plot()
            bands = "; ".join(
                f"{name}: {item.frequencies_hz[0]:.1f}–{item.frequencies_hz[-1]:.1f} Hz"
                for name, item in results.items()
            )
            self.sweep_sum_status.setText(
                "Рассчитаны четыре независимые когерентные суммы соседних полос. "
                "Каждая ограничена одной октавой вокруг своего акустического раздела. "
                "Левый и правый каналы между собой не складываются. "
                f"Результаты CSV/NPZ сохранены: {export_dir}. Диапазоны: {bands}. "
                "Расчёт корректен только при одинаковой точке микрофона, уровне, DSP-состоянии "
                "и общей временной опоре для каждой пары."
            )
        except Exception as exc:
            self.sweep_sum_responses = {}
            self.sweep_sum_response = None
            self.refresh_frequency_plot()
            QMessageBox.warning(self, "Ошибка когерентного суммирования", str(exc))

    def start_sweep_measurement(self, repeat=False):
        if self.sweep_worker is not None:
            return
        if not self.project_data:
            QMessageBox.warning(self, "Нет проекта", "Сначала создайте или откройте проект.")
            return
        if not all((
            self.sweep_route_confirm.isChecked(),
            self.sweep_mute_confirm.isChecked(),
            self.sweep_previous_mute_confirm.isChecked(),
            self.sweep_gate_confirm.isChecked(),
            self.sweep_volume_confirm.isChecked(),
            self.sweep_position_confirm.isChecked(),
        )):
            QMessageBox.warning(self, "Подготовка не подтверждена", "Повторно проверьте маршрутизацию и Mute.")
            return
        output_index = self.sweep_output.currentData()
        output = next((device for device in self.output_devices if device.index == output_index), None)
        input_device = self.selected_device()
        if output is None or input_device is None:
            QMessageBox.warning(self, "Аудиоустройства", "Выберите USB-микрофон и стереовыход.")
            return
        step = self.sweep_steps[self.sweep_step_index]
        try:
            sample_rate = int(self.rate.currentText())
            stimulus = dsp_calculations.build_sweep_stimulus(
                sample_rate=sample_rate,
                sweep_duration_seconds=5.0,
                start_frequency_hz=20.0,
                end_frequency_hz=min(20000.0, sample_rate * 0.45),
                sweep_level_dbfs=-12.0,
                marker_level_dbfs=-18.0,
                sweep_channel=1 if step["channel"] == "R" else 0,
            )
            timestamp = datetime.now().astimezone().strftime("%Y%m%d_%H%M%S_%f")
            output_dir = (
                Path(self.project_data["project_dir"]) / "Measurements" / "Sweep"
                / step["speaker_id"] / timestamp
            )
            self.sweep_worker = SweepWorker(
                input_device, output.index, sample_rate, stimulus,
                output_dir, step["speaker_id"], step["name"],
            )
            self.sweep_worker.result_ready.connect(self.on_sweep_result)
            self.sweep_worker.failed.connect(self.on_sweep_failed)
            self.sweep_worker.finished.connect(self.on_sweep_worker_finished)
            self.sweep_start_button.setEnabled(False)
            self.sweep_confirm_button.setEnabled(False)
            self.sweep_cancel_button.setEnabled(True)
            self.sweep_repeat_button.setEnabled(False)
            self.sweep_next_button.setEnabled(False)
            mode = "Повтор" if repeat else "Измерение"
            self.sweep_status.setText(
                f"{mode}: {step['name']}. Запись Sweep и двух временных маркеров…"
            )
            self.sweep_worker.start()
        except Exception as exc:
            QMessageBox.critical(self, "Не удалось запустить Sweep", str(exc))

    def repeat_sweep_measurement(self):
        if self.sweep_step_index in self.sweep_completed_steps:
            self.start_sweep_measurement(repeat=True)

    def next_sweep_step(self):
        if self.sweep_step_index not in self.sweep_completed_steps:
            return
        if self.sweep_step_index >= len(self.sweep_steps) - 1:
            self.sweep_status.setText("Все семь этапов Sweep выполнены. Доступен повтор последнего этапа.")
            self.sweep_next_button.setEnabled(False)
            return
        self.sweep_step_index += 1
        self.update_sweep_route_preview()

    def cancel_sweep_measurement(self):
        if self.sweep_worker is not None:
            self.sweep_worker.cancel()
            self.sweep_status.setText("Остановка Sweep запрошена; ожидается завершение аудиобуфера.")

    def on_sweep_result(self, payload):
        self._clear_phase_optimizer_results("Получено новое Sweep-измерение.")
        metadata = dict(payload["metadata"])
        step_index = self.sweep_step_index
        speaker_id = metadata["speaker_id"]
        self.sweep_completed_steps.add(step_index)
        self.sweep_results.setdefault(step_index, []).append(metadata)
        try:
            import json
            project_dir = Path(self.project_data["project_dir"])
            manifest_path = project_dir / "awavesq-project.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            by_speaker = manifest.setdefault("sweep_measurements", {})
            by_speaker.setdefault(speaker_id, []).append(metadata)
            manifest["sweep_completed_steps"] = sorted(self.sweep_completed_steps)
            manifest["sweep_step_index"] = int(self.sweep_step_index)
            write_project_manifest(project_dir, manifest)
            self.project_data.update(manifest)
            self.project_data["project_dir"] = str(project_dir)
        except Exception as exc:
            self.statusBar().showMessage(f"Sweep записан, но журнал проекта не обновлён: {exc}")
        analysis = payload["analysis"]
        self.sweep_analysis_by_speaker[speaker_id] = analysis
        self.sweep_sum_response = None
        self.sweep_sum_responses = {}
        self.refresh_sweep_phase_table()
        self.refresh_frequency_plot()
        self.sweep_status.setText(
            f"✓ {metadata['step_name']} сохранён. Приход: {analysis.arrival_delay_ms:.3f} ms; "
            f"clock drift: {analysis.clock_drift_ppm:+.0f} ppm. "
            f"Файлы: {payload['folder']}. Повторите этап или перейдите дальше."
        )
        self.sweep_status.setStyleSheet(
            "padding:10px;border:1px solid #4b9b70;border-radius:7px;background:#172a22;color:#c5ead4"
        )
        self.sweep_repeat_button.setEnabled(True)
        self.sweep_next_button.setEnabled(step_index < len(self.sweep_steps) - 1)
        self.sweep_start_button.setEnabled(False)
        self.sweep_progress.setText("\n".join(
            ("✓" if i in self.sweep_completed_steps else ("▶" if i == self.sweep_step_index else "○"))
            + f" {i + 1}. {item['name']}"
            for i, item in enumerate(self.sweep_steps)
        ))
        self._refresh_navigation()

    def on_sweep_failed(self, message):
        self.sweep_status.setText("Sweep не принят: " + str(message) + ". Этап не отмечен выполненным.")
        self.sweep_status.setStyleSheet(
            "padding:10px;border:1px solid #bd5b5b;border-radius:7px;background:#301d22;color:#f2c6cb"
        )
        self.sweep_start_button.setEnabled(True)
        self.sweep_repeat_button.setEnabled(self.sweep_step_index in self.sweep_completed_steps)

    def on_sweep_worker_finished(self):
        self.sweep_cancel_button.setEnabled(False)
        self.sweep_confirm_button.setEnabled(True)
        worker = self.sweep_worker
        self.sweep_worker = None
        if worker is not None:
            worker.deleteLater()

    def closeEvent(self, event):
        if self.mmm_worker is not None and self.mmm_worker.isRunning():
            self.mmm_worker.cancel_event.set()
            if not self.mmm_worker.wait(4000):
                QMessageBox.warning(
                    self, "Измерение ещё выполняется",
                    "Не удалось сразу остановить аудиопоток. Повторите закрытие через несколько секунд.",
                )
                event.ignore()
                return
        event.accept()
