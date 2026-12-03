"""Absolute-SPL alignment UI controller.

The numerical matching calculation is delegated to awavesq.level_matching;
this mixin only gathers user input, presents results and updates project state.
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QHBoxLayout, QLabel, QMessageBox, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from awavesq.application.dsp_service import dsp_calculations
from awavesq.domain.speaker_workflow import SpeakerWorkflowState


class LevelAlignmentControllerMixin:
    """Collect and apply absolute SPL alignment values for system channels."""

    def _level_alignment_speakers(self):
        return (
            ("wide_l", "Широкополосник L"),
            ("wide_r", "Широкополосник R"),
            ("mid_l", "Мидбас L"),
            ("mid_r", "Мидбас R"),
            ("sub", "Сабвуфер"),
        )

    def _refresh_level_spl_table(self):
        if not hasattr(self, "level_spl_table"):
            return
        self.level_spl_table.blockSignals(True)
        try:
            for row, (speaker_id, _label) in enumerate(self._level_alignment_speakers()):
                state = self.speaker_workflows.get(speaker_id)
                measured = getattr(state, "measured_spl_db", None) if state else None
                target = getattr(state, "level_alignment_target_spl_db", None) if state else None
                trim = getattr(state, "level_trim_db", None) if state else None
                self.level_spl_table.setItem(row, 1, QTableWidgetItem("" if measured is None else f"{float(measured):.1f}"))
                self.level_spl_table.setItem(row, 2, QTableWidgetItem("" if target is None else f"{float(target):.1f}"))
                self.level_spl_table.setItem(row, 3, QTableWidgetItem("" if measured is None or trim is None else f"{float(trim):+.1f}"))
        finally:
            self.level_spl_table.blockSignals(False)

    def level_alignment_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        title = QLabel("08. Общее выравнивание SPL")
        title.setStyleSheet("font-size:16pt;font-weight:650")
        layout.addWidget(title)
        intro = QLabel(
            "Измерьте все пять основных компонентов системы при строго одинаковых "
            "настройках: громкость головного устройства и DSP, уровень тестового сигнала, "
            "точка и положение микрофона, калибровка и полоса измерения. Используйте "
            "калиброванный SPL-метр или микрофон с абсолютной SPL-калибровкой. "
            "Нормированный MMM не определяет абсолютный SPL."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.level_spl_table = QTableWidget(5, 4)
        self.level_spl_table.setHorizontalHeaderLabels([
            "Компонент", "Измеренный SPL, dB", "Общая цель, dB", "Gain DSP, dB"
        ])
        for column, width in enumerate((180, 145, 125, 110)):
            self.level_spl_table.setColumnWidth(column, width)
        for row, (_speaker_id, label) in enumerate(self._level_alignment_speakers()):
            name_item = QTableWidgetItem(label)
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.level_spl_table.setItem(row, 0, name_item)
            self.level_spl_table.setItem(row, 1, QTableWidgetItem(""))
            for column in (2, 3):
                item = QTableWidgetItem("")
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.level_spl_table.setItem(row, column, item)
        self.level_spl_table.itemChanged.connect(self._invalidate_level_alignment)
        layout.addWidget(self.level_spl_table)
        self.level_same_gain_confirm = QCheckBox(
            "Подтверждаю: все пять измерений выполнены при одной громкости, "
            "одинаковом тестовом сигнале и в одной точке микрофона"
        )
        self.level_same_gain_confirm.stateChanged.connect(self._invalidate_level_alignment)
        layout.addWidget(self.level_same_gain_confirm)
        buttons = QHBoxLayout()
        self.level_alignment_calculate_button = QPushButton(
            "Определить самый тихий компонент и рассчитать Gain"
        )
        self.level_alignment_calculate_button.clicked.connect(self.calculate_level_alignment)
        self.level_alignment_apply_button = QPushButton("Сохранить общее выравнивание")
        self.level_alignment_apply_button.setProperty("role", "primary")
        self.level_alignment_apply_button.setEnabled(False)
        self.level_alignment_apply_button.clicked.connect(self.apply_level_alignment)
        buttons.addWidget(self.level_alignment_calculate_button)
        buttons.addWidget(self.level_alignment_apply_button)
        layout.addLayout(buttons)
        self.level_alignment_status = QLabel(
            "Введите SPL всех пяти компонентов. Самый тихий компонент задаст общий "
            "целевой уровень; остальные каналы будут только ослабляться."
        )
        self.level_alignment_status.setWordWrap(True)
        layout.addWidget(self.level_alignment_status)
        note = QLabel(
            "Расчёт не добавляет положительный Gain. Если разница превышает диапазон "
            "регулировки канала DSP (−24 dB), измерения и акустическую чувствительность "
            "нужно проверить. После переноса повторно измерьте SPL."
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch(1)
        self.pending_level_matches = None
        self._refresh_level_spl_table()
        self.addtab("08 Выравнивание уровня", w)

    def _invalidate_level_alignment(self, *_args):
        self.level_alignment_applied = False
        self.pending_level_matches = None
        if self.project_data:
            self.project_data["level_alignment_applied"] = False
        if hasattr(self, "level_alignment_apply_button"):
            self.level_alignment_apply_button.setEnabled(False)
        if hasattr(self, "level_alignment_status"):
            self.level_alignment_status.setText(
                "Данные SPL изменены. Повторите расчёт общего уровня и сохраните результат."
            )
        self._refresh_navigation()

    def calculate_level_alignment(self):
        if self.eq_solution is None:
            QMessageBox.information(self, "Нет AutoEQ", "Сначала выполните и проверьте AutoEQ текущего динамика.")
            return
        if not self.level_same_gain_confirm.isChecked():
            QMessageBox.warning(
                self, "Не подтверждены условия",
                "Подтвердите одинаковую громкость, тестовый сигнал и положение микрофона."
            )
            return
        try:
            measurements = {}
            for row, (speaker_id, label) in enumerate(self._level_alignment_speakers()):
                item = self.level_spl_table.item(row, 1)
                raw = item.text().strip().replace(",", ".") if item else ""
                if not raw:
                    raise ValueError(f"Не введён SPL для компонента «{label}».")
                measurements[speaker_id] = float(raw)
            result = dsp_calculations.calculate_common_level_matches(measurements)
            by_id = {item.speaker_id: item for item in result.matches}
            for speaker_id, label in self._level_alignment_speakers():
                match = by_id[speaker_id]
                if not -24.0 <= match.trim_db <= 0.0:
                    raise ValueError(
                        f"Для «{label}» требуется Gain {match.trim_db:+.1f} dB. "
                        "Допустимый диапазон общего выравнивания: −24…0 dB."
                    )
            self.level_spl_table.blockSignals(True)
            try:
                for row, (speaker_id, _label) in enumerate(self._level_alignment_speakers()):
                    match = by_id[speaker_id]
                    self.level_spl_table.item(row, 2).setText(f"{match.target_spl_db:.1f}")
                    self.level_spl_table.item(row, 3).setText(f"{match.trim_db:+.1f}")
            finally:
                self.level_spl_table.blockSignals(False)
            self.pending_level_matches = result
            self.level_alignment_apply_button.setEnabled(True)
            self.level_alignment_status.setText(
                f"Самый тихий компонент: {result.reference_speaker_id} "
                f"({result.target_spl_db:.1f} dB SPL). "
                "Все остальные компоненты рассчитаны на ослабление до этого уровня. "
                "Проверьте таблицу и сохраните результат."
            )
        except (ValueError, TypeError) as exc:
            self.pending_level_matches = None
            self.level_alignment_apply_button.setEnabled(False)
            QMessageBox.warning(self, "Некорректные SPL-данные", str(exc))

    def apply_level_alignment(self):
        result = getattr(self, "pending_level_matches", None)
        if result is None:
            return
        labels = {speaker_id: label for speaker_id, label in self._level_alignment_speakers()}
        for match in result.matches:
            if match.speaker_id not in self.speaker_workflows:
                driver_type = (
                    "wideband" if match.speaker_id.startswith("wide_") else
                    "midbass" if match.speaker_id.startswith("mid_") else "subwoofer"
                )
                known_models = {
                    "wide_l": "CDT ES-02A", "wide_r": "CDT ES-02A",
                    "mid_l": "Best Balance R6", "mid_r": "Best Balance R6",
                    "sub": "Recoil PW10D2",
                }
                self.speaker_workflows[match.speaker_id] = SpeakerWorkflowState(
                    speaker_id=match.speaker_id, display_name=labels[match.speaker_id],
                    driver_type=driver_type, model=known_models[match.speaker_id],
                )
            state = self.speaker_workflows[match.speaker_id]
            state.measured_spl_db = float(match.measured_spl_db)
            state.level_alignment_target_spl_db = float(match.target_spl_db)
            state.level_trim_db = float(match.trim_db)
            state.transfer_status["gain"] = "measured"
        self.level_alignment_applied = True
        self.sweep_sum_response = None
        self.sweep_sum_responses = {}
        self.refresh_frequency_plot()
        if self.project_data:
            self.project_data["level_alignment_applied"] = True
        self._persist_speaker_workflows()
        self.level_alignment_status.setText(
            f"Общий уровень {result.target_spl_db:.1f} dB SPL сохранён. "
            f"Опорный компонент: {labels[result.reference_speaker_id]}. "
            "Gain рассчитан отдельно для каждого из пяти каналов; перенесите значения "
            "в DSP и выполните повторную проверку SPL."
        )
        self.level_alignment_apply_button.setEnabled(False)
        self._refresh_navigation()
