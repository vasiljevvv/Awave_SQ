"""Equalization and crossover UI controller.

All numerical work is delegated to the independent DSP/calculation modules.
This mixin handles form state, workflow gates, user feedback and rendering.
"""
from datetime import datetime
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QGroupBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QMessageBox, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from awavesq.autoeq import effective_eq_band
from awavesq.curves import interpolate_response, load_frequency_response
from awavesq.dsp_copy_assistant import DspPasteWorker
from awavesq.dsp_transfer import (
    build_dsp_transfer_package, export_dsp_transfer_package, format_peq_tsv,
)
from awavesq.filters import (
    CrossoverSolution, acoustic_crossover_target,
    synthesize_acoustic_bandpass, synthesize_acoustic_crossover,
)
from awavesq.application.dsp_service import dsp_calculations
from awavesq.target_profiles import (
    fit_target_level_coverage, recommend_target_level as calculate_target_level,
    resolve_target_profile, target_profile_from_payload, target_profile_payload,
)


class EqControllerMixin:
    """Owns EQ, target curve, acoustic crossover and DSP transfer UI."""

    def eq_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        title = QLabel("1. Измерение и целевая кривая")
        title.setStyleSheet("font-size:14pt;font-weight:600")
        layout.addWidget(title)
        layout.addWidget(QLabel(
            "Этап выполняется в строгом порядке: выберите и подтвердите целевую кривую, "
            "подберите её уровень, затем рассчитайте акустический кроссовер. После этого откроется отдельная страница AutoEQ."
        ))
        source_row = QHBoxLayout()
        self.target_scope_combo = QComboBox()
        self.target_scope_combo.addItem("Общая системная кривая", "global")
        self.target_scope_combo.addItem("Кривая типа текущего динамика", "driver")
        self.target_scope_combo.setToolTip(
            "Общая кривая используется всеми динамиками. Индивидуальная кривая типа динамика "
            "имеет приоритет; если она не задана, используется общая."
        )
        self.target_scope_combo.currentIndexChanged.connect(self._target_scope_changed)
        load_target = QPushButton("Загрузить кривую в профиль")
        load_target.clicked.connect(self.load_eq_target)
        flat_target = QPushButton("Очистить выбранный профиль")
        flat_target.clicked.connect(self.clear_eq_target)
        source_row.addWidget(self.target_scope_combo, 1)
        source_row.addWidget(load_target)
        source_row.addWidget(flat_target)
        layout.addLayout(source_row)
        self.eq_source_status = QLabel("Источник АЧХ: ещё не выбран. Можно использовать результат MMM.")
        self.eq_source_status.setWordWrap(True)
        layout.addWidget(self.eq_source_status)
        self.eq_target_status = QLabel("Цель: ровная характеристика 0 дБ.")
        layout.addWidget(self.eq_target_status)
        coverage_note = QLabel(
            "Порог 85% учитывает только достоверно измеренные участки. Внутренние разрывы "
            "свыше 1/6 октавы не интерполируются. Это проверка допустимого уровня Gain, "
            "а не гарантия, что заданное число PEQ полностью реализует цель."
        )
        coverage_note.setWordWrap(True)
        coverage_note.setStyleSheet("font-size:8pt;color:#9eafc0;padding:3px 0")
        layout.addWidget(coverage_note)

        form = QFormLayout()
        form.setContentsMargins(0, 2, 0, 2)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(5)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.count = QSpinBox()
        self.count.setRange(1, 31)
        self.count.setValue(31)
        self.low = QSpinBox()
        self.low.setRange(10, 20000)
        self.low.setValue(20)
        self.high = QSpinBox()
        self.high.setRange(100, 30000)
        self.high.setValue(20000)
        self.low.valueChanged.connect(lambda _v: self._invalidate_eq_stages("Диапазон AutoEQ изменён"))
        self.high.valueChanged.connect(lambda _v: self._invalidate_eq_stages("Диапазон AutoEQ изменён"))
        self.eq_boost = QDoubleSpinBox()
        self.eq_boost.setRange(0.5, 6.0)
        self.eq_boost.setValue(6.0)
        self.eq_boost.setSuffix(" dB")
        self.eq_boost.valueChanged.connect(lambda _v: self._invalidate_eq_stages("Ограничение буста изменено"))
        self.eq_cut = QDoubleSpinBox()
        self.eq_cut.setRange(0.5, 15.0)
        self.eq_cut.setValue(15.0)
        self.eq_cut.setSuffix(" dB")
        self.eq_cut.valueChanged.connect(lambda _v: self._invalidate_eq_stages("Ограничение среза изменено"))
        self.target_level_mode = QComboBox()
        self.target_level_mode.addItem("Автоматический уровень", "auto")
        self.target_level_mode.addItem("Ручной уровень", "manual")
        self.target_level_db = QDoubleSpinBox()
        self.target_level_db.setRange(-60.0, 12.0)
        self.target_level_db.setDecimals(1)
        self.target_level_db.setSingleStep(0.1)
        self.target_level_db.setValue(0.0)
        self.target_level_db.setSuffix(" dB")
        self.target_level_db.setEnabled(False)
        self.target_level_db.valueChanged.connect(self._manual_target_level_changed)
        self.target_level_mode.currentIndexChanged.connect(self._target_level_mode_changed)
        form.addRow("Режим установки уровня", self.target_level_mode)
        form.addRow("Уровень цели, dB", self.target_level_db)
        self.level_fit_low = QSpinBox()
        self.level_fit_low.setRange(10, 20000)
        self.level_fit_low.setValue(500)
        self.level_fit_low.setSuffix(" Hz")
        self.level_fit_high = QSpinBox()
        self.level_fit_high.setRange(20, 20000)
        self.level_fit_high.setValue(18000)
        self.level_fit_high.setSuffix(" Hz")
        fit_window_row = QHBoxLayout()
        fit_window_row.addWidget(self.level_fit_low)
        fit_window_row.addWidget(QLabel("—"))
        fit_window_row.addWidget(self.level_fit_high)
        form.addRow("Окно подгонки уровня", fit_window_row)
        self.level_fit_low.valueChanged.connect(self._level_fit_window_changed)
        self.level_fit_high.valueChanged.connect(self._level_fit_window_changed)
        self.level_offset_spin = QDoubleSpinBox()
        self.level_offset_spin.setRange(-12.0, 12.0)
        self.level_offset_spin.setDecimals(1)
        self.level_offset_spin.setSingleStep(0.1)
        self.level_offset_spin.setSuffix(" dB")
        self.level_offset_spin.setValue(0.0)
        self.level_offset_spin.setToolTip(
            "Дополнительный относительный сдвиг целевого уровня для этого типа динамика. "
            "Не является измерением абсолютного SPL."
        )
        form.addRow("Относительная поправка полосы", self.level_offset_spin)
        self.level_offset_spin.valueChanged.connect(self._level_offset_changed)
        self.recommend_level_button = QPushButton("Рассчитать рекомендуемый уровень")
        self.recommend_level_button.setProperty("role", "primary")
        self.recommend_level_button.clicked.connect(self.recommend_target_level)
        self.recommend_level_button.setEnabled(False)
        self.confirm_level_button = QPushButton("Подтвердить уровень цели")
        self.confirm_level_button.setProperty("role", "primary")
        self.confirm_level_button.clicked.connect(self.confirm_target_level)
        self.confirm_level_button.setEnabled(False)
        form.addRow(self.recommend_level_button)
        form.addRow(self.confirm_level_button)
        self.target_level_status = QLabel("Сначала выполните или импортируйте измерение и выберите целевую кривую.")
        self.target_level_status.setWordWrap(True)
        form.addRow(self.target_level_status)
        form.addRow("Максимум PEQ", self.count)
        form.addRow("Нижняя частота, Hz", self.low)
        form.addRow("Верхняя частота, Hz", self.high)
        form.addRow("Максимальный буст", self.eq_boost)
        form.addRow("Максимальный срез", self.eq_cut)
        layout.addLayout(form)
        run = QPushButton("3. Выполнить AutoEQ")
        run.setProperty("role", "primary")
        run.clicked.connect(self.run_autoeq)
        run.setEnabled(False)
        self.autoeq_run_button = run
        layout.addWidget(run)
        self.eq_status = QLabel("Расчёт ещё не выполнялся.")
        self.eq_status.setWordWrap(True)
        layout.addWidget(self.eq_status)
        cross = QWidget()
        cl = QVBoxLayout(cross)
        cl.setContentsMargins(10, 8, 10, 8)
        cl.setSpacing(6)
        cross_title = QLabel("2. Акустический кроссовер")
        cross_title.setStyleSheet("font-size:14pt;font-weight:600")
        cl.addWidget(cross_title)
        cl.addWidget(QLabel(
            "Задайте нужные акустические границы полосы. AwaveSQ автоматически "
            "сравнит Linkwitz–Riley, Butterworth и Bessel, подберёт порядок и цифровую "
            "частоту по измеренной АЧХ. Ошибка оценивается только на одной октаве "
            "перехода; подтверждённый уровень целевой кривой не меняется. Стартовые профили: CDT ES-02A — "
            "HPF 400 Hz без LPF; мидбас — 70–400 Hz; сабвуфер — 20–70 Hz. "
            "Для тыла 300 Hz–5 kHz — только предварительная настройка rear fill."
        ))
        self.crossover_source_status = QLabel("Источник АЧХ: ещё не выбран.")
        self.crossover_source_status.setWordWrap(True)
        cl.addWidget(self.crossover_source_status)
        cf = QFormLayout()
        cf.setContentsMargins(0, 2, 0, 2)
        cf.setHorizontalSpacing(12)
        cf.setVerticalSpacing(5)
        cf.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.cross_hpf_enabled = QCheckBox("Включить HPF (ФВЧ)")
        self.cross_hpf_enabled.setChecked(True)
        self.cross_lpf_enabled = QCheckBox("Включить LPF (ФНЧ)")
        self.cross_lpf_enabled.setChecked(False)
        self.cross_family = QComboBox()
        self.cross_family.addItem("Linkwitz–Riley", "Linkwitz-Riley")
        self.cross_family.addItem("Butterworth", "Butterworth")
        self.cross_family.addItem("Bessel", "Bessel")
        self.cross_hpf_order = QComboBox()
        self.cross_lpf_order = QComboBox()
        for label, order in (("12 дБ/окт", 2), ("24 дБ/окт", 4), ("36 дБ/окт", 6), ("48 дБ/окт", 8)):
            self.cross_hpf_order.addItem(label, order)
            self.cross_lpf_order.addItem(label, order)
        self.cross_hpf_order.setCurrentIndex(1)
        self.cross_lpf_order.setCurrentIndex(1)
        # Family and acoustic slope are selected by the optimizer and shown
        # here as read-only results, not as user guesses.
        self.cross_family.setEnabled(False)
        self.cross_hpf_order.setEnabled(False)
        self.cross_lpf_order.setEnabled(False)
        self.cross_hpf_frequency = QSpinBox()
        self.cross_lpf_frequency = QSpinBox()
        for control in (self.cross_hpf_frequency, self.cross_lpf_frequency):
            control.setRange(20, 20000)
        self.cross_hpf_frequency.setValue(400)
        self.cross_lpf_frequency.setValue(20000)
        self.cross_hpf_enabled.toggled.connect(lambda _checked: self._invalidate_crossover_stage())
        self.cross_lpf_enabled.toggled.connect(lambda _checked: self._invalidate_crossover_stage())
        self.cross_hpf_enabled.toggled.connect(lambda _checked: self._save_current_crossover_settings())
        self.cross_lpf_enabled.toggled.connect(lambda _checked: self._save_current_crossover_settings())
        for control in (
            self.cross_family, self.cross_hpf_order, self.cross_lpf_order,
            self.cross_hpf_frequency, self.cross_lpf_frequency
        ):
            if isinstance(control, QComboBox):
                control.currentIndexChanged.connect(lambda _index: self._invalidate_crossover_stage())
                control.currentIndexChanged.connect(lambda _index: self._save_current_crossover_settings())
            else:
                control.valueChanged.connect(lambda _value: self._invalidate_crossover_stage())
                control.valueChanged.connect(lambda _value: self._save_current_crossover_settings())
        cf.addRow(self.cross_hpf_enabled)
        cf.addRow("Автоматически выбранное семейство", self.cross_family)
        cf.addRow("Автоматически выбранный порядок HPF", self.cross_hpf_order)
        cf.addRow("Целевая акустическая граница HPF, Hz", self.cross_hpf_frequency)
        cf.addRow(self.cross_lpf_enabled)
        cf.addRow("Автоматически выбранный порядок LPF", self.cross_lpf_order)
        cf.addRow("Целевая акустическая граница LPF, Hz", self.cross_lpf_frequency)
        cl.addLayout(cf)
        cross_run = QPushButton("Рассчитать акустический кроссовер")
        cross_run.setProperty("role", "primary")
        cross_run.clicked.connect(self.run_acoustic_crossover)
        cross_run.setEnabled(False)
        self.cross_run_button = cross_run
        cl.addWidget(cross_run)
        self.cross_status = QLabel("Расчёт кроссовера ещё не выполнялся.")
        self.cross_status.setWordWrap(True)
        cl.addWidget(self.cross_status)
        cl.addWidget(QLabel("Заданная акустическая цель"))
        self.cross_table = QTableWidget(1, 4)
        self.cross_table.setHorizontalHeaderLabels([
            "Фильтр", "Тип характеристики", "Порядок", "Частота среза, Hz"
        ])
        self.cross_table.verticalHeader().setVisible(False)
        self.cross_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        cl.addWidget(self.cross_table)
        cl.addWidget(QLabel("Фактически рассчитанные цифровые секции"))
        self.digital_cross_table = QTableWidget(0, 4)
        self.digital_cross_table.setHorizontalHeaderLabels([
            "Цифровой фильтр", "Реализация", "Fc, Hz", "Секций"
        ])
        self.digital_cross_table.verticalHeader().setVisible(False)
        self.digital_cross_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.digital_cross_table.setMaximumHeight(150)
        cl.addWidget(self.digital_cross_table)
        layout.insertWidget(layout.indexOf(run), cross)
        self.addtab("05 Цель и кроссовер", w)

        p = QWidget()
        pl = QVBoxLayout(p)
        shelf_group = QGroupBox("Дополнительная тональная коррекция — Shelf")
        shelf_layout = QVBoxLayout(shelf_group)
        self.shelf_enabled = QCheckBox("Подбирать Low Shelf и High Shelf перед PEQ")
        self.shelf_enabled.setChecked(False)
        self.shelf_enabled.setToolTip(
            "Дополнительный расчёт широкополосной коррекции. Значения являются кандидатами модели; "
            "они не переносятся в DSP и не входят в независимый экспорт до проверки параметров A10D."
        )
        shelf_layout.addWidget(self.shelf_enabled)
        shelf_form = QFormLayout()
        self.shelf_gain_limit = QDoubleSpinBox()
        self.shelf_gain_limit.setRange(0.5, 12.0)
        self.shelf_gain_limit.setDecimals(1)
        self.shelf_gain_limit.setSingleStep(0.5)
        self.shelf_gain_limit.setValue(6.0)
        self.shelf_gain_limit.setSuffix(" dB")
        self.shelf_slope_min = QDoubleSpinBox()
        self.shelf_slope_min.setRange(0.1, 2.0)
        self.shelf_slope_min.setDecimals(1)
        self.shelf_slope_min.setSingleStep(0.1)
        self.shelf_slope_min.setValue(0.3)
        self.shelf_slope_max = QDoubleSpinBox()
        self.shelf_slope_max.setRange(0.1, 2.0)
        self.shelf_slope_max.setDecimals(1)
        self.shelf_slope_max.setSingleStep(0.1)
        self.shelf_slope_max.setValue(1.0)
        shelf_form.addRow("Предел поиска Gain", self.shelf_gain_limit)
        shelf_form.addRow("Минимальный slope", self.shelf_slope_min)
        shelf_form.addRow("Максимальный slope", self.shelf_slope_max)
        shelf_layout.addLayout(shelf_form)
        self.shelf_candidate_table = QTableWidget(2, 4)
        self.shelf_candidate_table.setHorizontalHeaderLabels(["Блок", "Частота, Hz", "Gain, dB", "Slope"])
        self.shelf_candidate_table.setVerticalHeaderLabels(["Low Shelf", "High Shelf"])
        self.shelf_candidate_table.setMaximumHeight(115)
        self.shelf_candidate_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        shelf_layout.addWidget(self.shelf_candidate_table)
        shelf_note = QLabel(
            "Важно: это расчётные кандидаты. Пока не подтверждены частотные диапазоны, slope/Q и точная "
            "передаточная функция Shelf в Awave A10D, параметры не экспортируются и не переносятся автоматически."
        )
        shelf_note.setWordWrap(True)
        shelf_note.setStyleSheet("font-size:8pt;color:#d4b77a;padding:2px")
        shelf_layout.addWidget(shelf_note)
        pl.addWidget(shelf_group)
        self.shelf_enabled.toggled.connect(self._invalidate_autoeq_only)
        for control in (self.shelf_gain_limit, self.shelf_slope_min, self.shelf_slope_max):
            control.valueChanged.connect(self._invalidate_autoeq_only)
        self.peq = QTableWidget(31, 4)
        self.peq.setMaximumHeight(300)
        self.peq.setHorizontalHeaderLabels(["№", "Frequency (Hz)", "Gain (dB)", "Q"])
        for row in range(31):
            self.peq.setItem(row, 0, QTableWidgetItem(str(row + 1)))
            for col in range(1, 4):
                self.peq.setItem(row, col, QTableWidgetItem("0"))
        pl.addWidget(self.peq)

        transfer = QGroupBox("Автоматический перенос PEQ в штатное ПО Awave")
        transfer_layout = QVBoxLayout(transfer)
        transfer_layout.addWidget(QLabel(
            "AwaveSQ может вводить рассчитанные параметры непосредственно в открытый редактор DSP "
            "с помощью мыши и клавиатуры. Сначала выполните тест на одной полосе. "
            "Профиль смещений взят из стороннего профиля Awave и пока не подтверждён для DSP A10D."
        ))
        transfer_form = QFormLayout()
        self.dsp_process_title = QLineEdit("Awave")
        self.dsp_process_title.setToolTip("Часть заголовка окна штатного ПО Awave.")
        self.dsp_offset_freq_gain = QSpinBox()
        self.dsp_offset_freq_gain.setRange(-200, 300)
        self.dsp_offset_freq_gain.setValue(18)
        self.dsp_offset_gain_q = QSpinBox()
        self.dsp_offset_gain_q.setRange(-200, 400)
        self.dsp_offset_gain_q.setValue(117)
        self.dsp_offset_next_band = QSpinBox()
        self.dsp_offset_next_band.setRange(-100, 300)
        self.dsp_offset_next_band.setValue(37)
        self.dsp_start_delay = QSpinBox()
        self.dsp_start_delay.setRange(3, 30)
        self.dsp_start_delay.setValue(7)
        transfer_form.addRow("Заголовок окна DSP", self.dsp_process_title)
        transfer_form.addRow("Frequency → Gain, px вниз", self.dsp_offset_freq_gain)
        transfer_form.addRow("Gain → Q, px вниз", self.dsp_offset_gain_q)
        transfer_form.addRow("Следующая полоса, px вправо", self.dsp_offset_next_band)
        transfer_form.addRow("Время для наведения курсора, с", self.dsp_start_delay)
        transfer_layout.addLayout(transfer_form)
        self.dsp_test_only = QCheckBox("Тестовый режим — записать только первый фильтр")
        self.dsp_test_only.setChecked(True)
        transfer_layout.addWidget(self.dsp_test_only)
        transfer_buttons = QHBoxLayout()
        self.dsp_transfer_button = QPushButton("Перенести PEQ в Awave")
        self.dsp_transfer_button.setProperty("role", "primary")
        self.dsp_transfer_button.clicked.connect(self.start_dsp_transfer)
        self.dsp_cancel_button = QPushButton("Остановить (Esc)")
        self.dsp_cancel_button.setProperty("role", "danger")
        self.dsp_cancel_button.setEnabled(False)
        self.dsp_cancel_button.clicked.connect(self.cancel_dsp_transfer)
        transfer_buttons.addWidget(self.dsp_transfer_button)
        transfer_buttons.addWidget(self.dsp_cancel_button)
        transfer_layout.addLayout(transfer_buttons)
        self.dsp_transfer_status = QLabel(
            "Ожидается рассчитанный AutoEQ. В тестовом режиме сначала проверьте геометрию полей."
        )
        self.dsp_transfer_status.setWordWrap(True)
        transfer_layout.addWidget(self.dsp_transfer_status)
        pl.addWidget(transfer)

        independent_export = QGroupBox("Независимый экспорт параметров в штатное ПО Awave")
        export_layout = QVBoxLayout(independent_export)
        export_layout.addWidget(QLabel(
            "Этот пакет не зависит от декодирования UserPreset.aec. Он сохраняет параметры "
            "по каждому каналу отдельно: HPF/LPF, 31 PEQ, Gain, preamp, Delay, polarity, Phase Rotation и routing. "
            "TSV можно вставить целой таблицей, если штатный редактор поддерживает пакетную вставку; "
            "иначе используйте последовательный перенос PEQ выше."
        ))
        export_form = QFormLayout()
        self.dsp_input_channel_edit = QLineEdit()
        self.dsp_input_channel_edit.setPlaceholderText("Укажите фактический вход DSP")
        self.dsp_output_channel_edit = QLineEdit()
        self.dsp_output_channel_edit.setPlaceholderText("Укажите фактический выход DSP")
        self.dsp_delay_ms = QDoubleSpinBox()
        self.dsp_delay_ms.setRange(0.0, 15.0)
        self.dsp_delay_ms.setDecimals(3)
        self.dsp_delay_ms.setSingleStep(0.025)
        self.dsp_delay_ms.setSuffix(" ms")
        self.dsp_polarity_check = QCheckBox("Инвертировать полярность канала")
        self.dsp_phase_rotation = QSpinBox()
        self.dsp_phase_rotation.setRange(0, 360)
        self.dsp_phase_rotation.setSingleStep(6)
        self.dsp_phase_rotation.setSuffix("°")
        export_form.addRow("DSP input", self.dsp_input_channel_edit)
        export_form.addRow("DSP output", self.dsp_output_channel_edit)
        export_form.addRow("Delay", self.dsp_delay_ms)
        export_form.addRow("Polarity", self.dsp_polarity_check)
        export_form.addRow("Phase Rotation", self.dsp_phase_rotation)
        export_layout.addLayout(export_form)
        self.dsp_save_channel_button = QPushButton("Сохранить параметры текущего канала")
        self.dsp_save_channel_button.clicked.connect(self.save_dsp_channel_settings)
        export_layout.addWidget(self.dsp_save_channel_button)
        export_buttons = QHBoxLayout()
        self.dsp_export_package_button = QPushButton("Экспортировать все каналы")
        self.dsp_export_package_button.setProperty("role", "primary")
        self.dsp_export_package_button.clicked.connect(self.export_dsp_transfer)
        self.dsp_copy_peq_tsv_button = QPushButton("Копировать PEQ TSV — 31 полоса")
        self.dsp_copy_peq_tsv_button.clicked.connect(self.copy_current_peq_tsv)
        export_buttons.addWidget(self.dsp_export_package_button)
        export_buttons.addWidget(self.dsp_copy_peq_tsv_button)
        export_layout.addLayout(export_buttons)
        self.dsp_package_status = QLabel(
            "Маршрутизацию, задержку и фазовые параметры нужно указать по фактической конфигурации DSP. "
            "Неизвестные каналы автоматически не назначаются."
        )
        self.dsp_package_status.setWordWrap(True)
        export_layout.addWidget(self.dsp_package_status)
        pl.addWidget(independent_export)

        self.addtab("06 AutoEQ и PEQ", p)


    def save_dsp_channel_settings(self):
        if not self.selected_speaker_id:
            QMessageBox.warning(self, "Динамик не выбран", "Выберите динамик на схеме автомобиля.")
            return
        state = self.speaker_workflows.get(self.selected_speaker_id)
        if state is None:
            QMessageBox.warning(self, "Нет состояния динамика", "Сначала создайте состояние выбранного динамика.")
            return
        state.dsp_input_channel = self.dsp_input_channel_edit.text().strip()
        state.dsp_output_channel = self.dsp_output_channel_edit.text().strip()
        state.geometric_delay_ms = float(self.dsp_delay_ms.value())
        state.polarity_inverted = self.dsp_polarity_check.isChecked()
        normalized_rotation = int(round(self.dsp_phase_rotation.value() / 6.0) * 6)
        self.dsp_phase_rotation.setValue(normalized_rotation)
        state.set_phase_rotation(normalized_rotation)
        self.sweep_sum_response = None
        self.sweep_sum_responses = {}
        self.refresh_frequency_plot()
        state.transfer_status = {
            "routing": "configured" if state.dsp_input_channel and state.dsp_output_channel else "missing",
            "delay": "entered" if state.geometric_delay_ms > 0 else "not_set",
            "polarity": "user_confirmed",
            "phase_rotation": "user_confirmed",
            "crossover": "calculated" if state.digital_crossover else "not_calculated",
            "peq": "calculated" if state.peq else "not_calculated",
            "gain": "measured" if state.measured_spl_db is not None else "not_measured",
        }
        self._persist_speaker_workflows()
        self.dsp_package_status.setText(
            f"Параметры канала «{state.display_name}» сохранены. "
            f"Routing: {state.dsp_input_channel or 'не задан'} → "
            f"{state.dsp_output_channel or 'не задан'}; Delay {state.geometric_delay_ms:.3f} ms."
        )

    def export_dsp_transfer(self):
        if not self.project_data:
            QMessageBox.warning(self, "Нет проекта", "Сначала создайте или откройте проект.")
            return
        self.save_dsp_channel_settings()
        try:
            package = build_dsp_transfer_package(self.speaker_workflows)
            export_dir = Path(self.project_data["project_dir"]) / "Exports" / "Awave_DSP_Transfer"
            files = export_dsp_transfer_package(package, export_dir)
            self.dsp_package_status.setText(
                f"Экспортировано каналов: {package['channel_count']}. "
                f"JSON, CSV, TSV, XLSX, HTML и PDF сохранены в {export_dir}."
            )
            self.statusBar().showMessage("Пакет параметров для штатного ПО Awave сохранён.")
            QMessageBox.information(
                self, "Экспорт завершён",
                "Созданы файлы независимого пакета переноса:\n"
                + "\n".join(str(path) for path in files.values())
            )
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка экспорта DSP", str(exc))

    def copy_current_peq_tsv(self):
        filters = []
        if self.eq_solution is not None:
            filters = [
                {"frequency_hz": item.frequency_hz, "gain_db": item.gain_db, "q": item.q}
                for item in self.eq_solution.filters
            ]
        elif self.selected_speaker_id in self.speaker_workflows:
            filters = self.speaker_workflows[self.selected_speaker_id].peq
        try:
            text = format_peq_tsv(filters, 31)
            QApplication.clipboard().setText(text)
            self.dsp_package_status.setText(
                "Таблица PEQ из 31 строки скопирована в буфер обмена. "
                "Если штатный редактор не принимает вставку таблицей, используйте последовательный перенос."
            )
        except Exception as exc:
            QMessageBox.warning(self, "Не удалось скопировать PEQ", str(exc))

    def start_dsp_transfer(self):
        if self.eq_solution is None or not getattr(self.eq_solution, "filters", None):
            QMessageBox.warning(self, "Нет PEQ", "Сначала успешно рассчитайте AutoEQ для выбранного динамика.")
            return
        if not self.selected_speaker_id:
            QMessageBox.warning(self, "Динамик не выбран", "Сначала выберите динамик на схеме автомобиля.")
            return
        test_only = self.dsp_test_only.isChecked()
        scope = "только первый фильтр (тестовый режим)" if test_only else "все 31 полосы PEQ"
        answer = QMessageBox.warning(
            self,
            "Подтверждение автоматического переноса",
            "AwaveSQ будет управлять мышью и клавиатурой и изменять настройки в открытом DSP-редакторе.\n\n"
            f"Будет перенесено: {scope}.\n"
            "В полном режиме неиспользуемым полосам будет задан Gain = 0 dB.\n\n"
            "После подтверждения Awave выйдет на передний план. Наведите курсор на поле Frequency "
            "первой полосы PEQ до окончания обратного отсчёта. Не трогайте мышь и клавиатуру во время ввода. "
            "Для аварийной остановки нажмите Esc.\n\n"
            "Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        self.dsp_transfer_button.setEnabled(False)
        self.dsp_cancel_button.setEnabled(True)
        self.dsp_transfer_status.setText(
            "Подготовка переноса. Awave будет активировано; наведите курсор на поле Frequency первой полосы."
        )
        self.dsp_paste_worker = DspPasteWorker(
            self.eq_solution.filters,
            total_bands=31,
            test_only_first=test_only,
            process_title=self.dsp_process_title.text().strip() or "Awave",
            freq_to_gain_y=self.dsp_offset_freq_gain.value(),
            gain_to_q_y=self.dsp_offset_gain_q.value(),
            q_to_next_x=self.dsp_offset_next_band.value(),
            start_delay_seconds=self.dsp_start_delay.value(),
            parent=self,
        )
        self.dsp_paste_worker.progress.connect(self.on_dsp_transfer_progress)
        self.dsp_paste_worker.finished_ok.connect(self.on_dsp_transfer_success)
        self.dsp_paste_worker.failed.connect(self.on_dsp_transfer_failure)
        self.dsp_paste_worker.finished.connect(self.on_dsp_transfer_worker_finished)
        self.dsp_paste_worker.start()

    def cancel_dsp_transfer(self):
        if self.dsp_paste_worker is not None:
            self.dsp_paste_worker.cancel()
            self.dsp_transfer_status.setText("Остановка запрошена. Текущая операция завершится и перенос остановится.")

    def on_dsp_transfer_progress(self, current, total, message):
        self.dsp_transfer_status.setText(
            f"{message}  ({current}/{total}). Для немедленной остановки нажмите Esc."
        )

    def on_dsp_transfer_success(self, message):
        self.dsp_transfer_status.setText("✓ " + message)
        QMessageBox.information(self, "Перенос завершён", message)

    def on_dsp_transfer_failure(self, message):
        self.dsp_transfer_status.setText("Перенос остановлен: " + message)
        QMessageBox.warning(self, "Перенос не завершён", message)

    def on_dsp_transfer_worker_finished(self):
        self.dsp_transfer_button.setEnabled(True)
        self.dsp_cancel_button.setEnabled(False)
        worker = self.dsp_paste_worker
        self.dsp_paste_worker = None
        if worker is not None:
            worker.deleteLater()

    def load_eq_measurement(self):
        if not self.project_data:
            QMessageBox.warning(self, "Нет активного проекта", "Сначала создайте или откройте проект на вкладке «Проект».")
            self.tabs.setCurrentIndex(0)
            return
        initial_dir = Path(self.project_data["project_dir"]) / "Measurements" / "REW"
        path, _ = QFileDialog.getOpenFileName(
            self, "Загрузить измеренную АЧХ", str(initial_dir),
            "Частотные характеристики (*.frd *.txt *.csv);;Все файлы (*.*)"
        )
        if not path:
            return
        try:
            drivers = [
                "Широкополосник — правый", "Широкополосник — левый",
                "Мидбас — правый", "Мидбас — левый",
                "Тыловой динамик — правый (положение условное)",
                "Тыловой динамик — левый (положение условное)",
                "Сабвуфер", "Другой динамик",
            ]
            default_driver = drivers.index(self.selected_speaker_name) if self.selected_speaker_name in drivers else 0
            driver, accepted = QInputDialog.getItem(
                self, "Назначить динамик", "К какому динамику относится импортируемая АЧХ?",
                drivers, default_driver, False
            )
            if not accepted:
                return
            frequencies, response = load_frequency_response(path)
            source_path = Path(path)
            destination_dir = Path(self.project_data["project_dir"]) / "Measurements" / "REW"
            destination_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            destination = destination_dir / (
                f"{stamp}_{safe_folder_name(driver).replace(' ', '_')}_{source_path.name}"
            )
            import shutil
            shutil.copy2(source_path, destination)
            add_measurement(self.project_data["project_dir"], {
                "mode": "REW import",
                "created_at": datetime.now().astimezone().isoformat(),
                "driver": driver,
                "source_file": str(source_path),
                "project_file": str(destination),
            })
            self.refresh_project_display()
            # Select/restore the destination speaker first, then replace only
            # that speaker's measurement with the newly imported REW trace.
            self._select_speaker_by_name(driver, navigate=False, preserve_measurement=True)
            self.eq_measurement = (frequencies, response, f"{driver} — {source_path.name}")
            self._save_current_speaker_state()
            self.last_mmm_payload = None
            self.last_mmm_context = None
            self.mmm_export.setEnabled(False)
            self._invalidate_eq_stages("Измерение изменено")
            self.eq_source_status.setText(f"Источник АЧХ: {driver} — {source_path.name}")
            self.crossover_source_status.setText(f"Источник АЧХ: {driver} — {source_path.name}")
            self._preview_eq_plot()
            self.statusBar().showMessage(f"Измерение REW импортировано в проект: {destination}")
            self._refresh_navigation()
            self.tabs.setCurrentIndex(4)
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка загрузки АЧХ", str(exc))

    def _current_driver_type(self):
        state = self.speaker_workflows.get(self.selected_speaker_id)
        return state.driver_type if state is not None else "custom"

    def _default_level_fit_window(self, driver_type):
        return {
            "subwoofer": (28, 65),
            "midbass": (100, 350),
            "wideband": (500, 18000),
            "rear": (350, 4500),
        }.get(str(driver_type), (200, 18000))

    def _apply_level_fit_window(self):
        if not hasattr(self, "level_fit_low"):
            return
        driver_type = self._current_driver_type()
        saved = (self.target_profiles.get("level_windows", {}) or {}).get(driver_type)
        low, high = saved or self._default_level_fit_window(driver_type)
        saved_offset = float((self.target_profiles.get("level_offsets_db", {}) or {}).get(driver_type, 0.0))
        self.level_fit_low.blockSignals(True)
        self.level_fit_high.blockSignals(True)
        self.level_offset_spin.blockSignals(True)
        try:
            self.level_fit_low.setValue(int(low))
            self.level_fit_high.setValue(int(high))
            self.level_offset_spin.setValue(saved_offset)
        finally:
            self.level_fit_low.blockSignals(False)
            self.level_fit_high.blockSignals(False)
            self.level_offset_spin.blockSignals(False)

    def _level_fit_window_changed(self, _value):
        if not hasattr(self, "level_fit_low"):
            return
        low, high = self.level_fit_low.value(), self.level_fit_high.value()
        if low >= high:
            self.target_level_status.setText("Ошибка: нижняя частота окна подгонки должна быть меньше верхней.")
            return
        self.target_profiles.setdefault("level_windows", {})[self._current_driver_type()] = [low, high]
        self._persist_speaker_workflows()
        self._invalidate_eq_stages("Окно автоматической подгонки уровня изменено")

    def _level_offset_changed(self, value):
        if not hasattr(self, "level_offset_spin"):
            return
        self.target_profiles.setdefault("level_offsets_db", {})[self._current_driver_type()] = round(float(value), 1)
        self._persist_speaker_workflows()
        self._invalidate_eq_stages("Относительная поправка уровня полосы изменена")

    def _active_target_payload(self):
        profiles = getattr(self, "target_profiles", {}) or {}
        return resolve_target_profile(
            profiles.get("global"), profiles.get("driver_types"),
            self._current_driver_type(),
        )

    def _apply_active_target_profile(self):
        payload = self._active_target_payload()
        restored = target_profile_from_payload(payload)
        if restored is not None:
            self.eq_target = restored
            origin = "индивидуальная кривая типа динамика" if (
                (self.target_profiles.get("driver_types", {}) or {}).get(self._current_driver_type())
            ) else "общая системная кривая"
            self.eq_target_status.setText(f"Цель: {restored[2]} — {origin}.")
        else:
            self.eq_target = None
            self.eq_target_status.setText("Цель: ровная характеристика 0 dB (профиль не задан).")

    def _target_scope_changed(self, _index):
        if not hasattr(self, "eq_target_status"):
            return
        scope = self.target_scope_combo.currentData()
        if scope == "global":
            text = "Загрузка/очистка общей кривой. Она используется всеми типами динамиков без индивидуального профиля."
        else:
            text = f"Загрузка/очистка кривой типа «{self._current_driver_type()}». При отсутствии профиля действует общая кривая."
        self.eq_target_status.setText(text)

    def load_eq_target(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Загрузить целевую кривую", "",
            "Целевые характеристики (*.frd *.txt *.csv);;Все файлы (*.*)"
        )
        if not path:
            return
        try:
            frequencies, response = load_frequency_response(path)
            payload = target_profile_payload(frequencies, response, Path(path).name)
            self.target_profiles.setdefault("driver_types", {})
            if self.target_scope_combo.currentData() == "global":
                self.target_profiles["global"] = payload
                scope_name = "общий системный профиль"
            else:
                driver_type = self._current_driver_type()
                self.target_profiles["driver_types"][driver_type] = payload
                scope_name = f"профиль типа {driver_type}"
            self._apply_active_target_profile()
            self._persist_speaker_workflows()
            self._save_current_speaker_state()
            self._invalidate_eq_stages("Целевая кривая изменена")
            active_specific = (self.target_profiles.get("driver_types", {}) or {}).get(
                self._current_driver_type()
            )
            active_note = (
                " Текущий динамик продолжает использовать индивидуальную кривую этого типа."
                if self.target_scope_combo.currentData() == "global" and active_specific
                else ""
            )
            self.eq_target_status.setText(
                f"Загружена {scope_name}: {Path(path).name}. "
                "Индивидуальный профиль имеет приоритет над общей кривой." + active_note
            )
            self._preview_eq_plot()
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка загрузки целевой кривой", str(exc))

    def clear_eq_target(self):
        self.target_profiles.setdefault("driver_types", {})
        if self.target_scope_combo.currentData() == "global":
            self.target_profiles["global"] = None
            scope_name = "Общая системная кривая очищена"
        else:
            self.target_profiles["driver_types"].pop(self._current_driver_type(), None)
            scope_name = "Индивидуальная кривая очищена; будет использована общая, если она задана"
        self._apply_active_target_profile()
        self._persist_speaker_workflows()
        self._save_current_speaker_state()
        self._invalidate_eq_stages(scope_name)
        self.eq_target_status.setText(scope_name)
        self._preview_eq_plot()

    def _eq_data(self):
        if self.eq_measurement is None:
            raise ValueError("Сначала выполните MMM или загрузите измеренную АЧХ.")
        frequencies, measured, source_name = self.eq_measurement
        sample_rate = int(self.rate.currentText())
        valid = (
            (frequencies > 0) & (frequencies < sample_rate / 2)
            & np.isfinite(measured)
        )
        frequencies = np.asarray(frequencies[valid], dtype=float)
        measured = np.asarray(measured[valid], dtype=float)
        if frequencies.size < 64:
            raise ValueError("В измерении недостаточно пригодных частотных точек.")
        if self.eq_target is None:
            target = np.zeros_like(frequencies)
        else:
            target = interpolate_response(
                self.eq_target[0], self.eq_target[1], frequencies
            )

        # Use a fixed speaker-specific reference band, independent of the
        # currently selected crossover. If the normalization band followed
        # HPF/LPF settings, changing a crossover would silently move the
        # confirmed target level even when its numeric value stayed unchanged.
        low_hz, high_hz = self._effective_eq_band(sample_rate)
        if self.eq_target is not None:
            target_frequencies = np.asarray(self.eq_target[0], dtype=float)
            if low_hz < target_frequencies[0] or high_hz > target_frequencies[-1]:
                raise ValueError(
                    f"Целевая кривая не покрывает рабочую полосу "
                    f"{low_hz:.0f}–{high_hz:.0f} Hz. Загрузите файл с полным диапазоном."
                )
        reference_low, reference_high = reference_band_for_speaker(self.selected_speaker_id)
        if reference_low < frequencies[0] or reference_high > frequencies[-1]:
            raise ValueError(
                f"Измерение не покрывает опорную полосу динамика "
                f"{reference_low:.0f}–{reference_high:.0f} Hz."
            )
        reference_mask = (
            (frequencies >= reference_low) & (frequencies <= reference_high)
            & np.isfinite(measured) & np.isfinite(target)
        )
        if np.count_nonzero(reference_mask) < 3:
            raise ValueError(
                f"В фиксированной опорной полосе {reference_low:.0f}–{reference_high:.0f} Hz "
                "недостаточно точек для корректной нормировки. Проверьте измерение и тип динамика."
            )
        measured = measured - float(np.median(measured[reference_mask]))
        target = target - float(np.median(target[reference_mask]))
        return frequencies, measured, target, sample_rate, source_name

    def _effective_eq_band(self, sample_rate: int) -> tuple[float, float]:
        """Return AutoEQ limits clipped to the selected driver's active crossover band."""
        return effective_eq_band(
            self.low.value(), self.high.value(), sample_rate,
            hpf_enabled=self.cross_hpf_enabled.isChecked(),
            hpf_frequency_hz=self.cross_hpf_frequency.value(),
            lpf_enabled=self.cross_lpf_enabled.isChecked(),
            lpf_frequency_hz=self.cross_lpf_frequency.value(),
        )

    def _acoustic_crossover_target_db(self, frequencies_hz):
        """Ideal acoustic crossover magnitude for the currently enabled HPF/LPF."""
        frequencies = np.asarray(frequencies_hz, dtype=float)
        amplitude = np.ones_like(frequencies)
        family = str(self.cross_family.currentData())
        if self.cross_hpf_enabled.isChecked():
            amplitude *= acoustic_crossover_target(
                frequencies, float(self.cross_hpf_frequency.value()),
                int(self.cross_hpf_order.currentData()), "highpass", family,
            )
        if self.cross_lpf_enabled.isChecked():
            amplitude *= acoustic_crossover_target(
                frequencies, float(self.cross_lpf_frequency.value()),
                int(self.cross_lpf_order.currentData()), "lowpass", family,
            )
        return 20.0 * np.log10(np.maximum(amplitude, 1e-9))

    def _crossover_passband_mask(self, frequencies_hz):
        """Core passband used to define 0 dB reference for crossover shape."""
        frequencies = np.asarray(frequencies_hz, dtype=float)
        if self.cross_hpf_enabled.isChecked() and self.cross_lpf_enabled.isChecked():
            low = float(self.cross_hpf_frequency.value()) * 1.5
            high = float(self.cross_lpf_frequency.value()) * 0.70
        elif self.cross_hpf_enabled.isChecked():
            cutoff = float(self.cross_hpf_frequency.value())
            low = cutoff * 2.0
            high = min(cutoff * 5.0, float(self.rate.currentText()) * 0.45)
        elif self.cross_lpf_enabled.isChecked():
            cutoff = float(self.cross_lpf_frequency.value())
            low = max(float(frequencies[0]), cutoff * 0.15)
            high = cutoff * 0.45
        else:
            low, high = self._effective_eq_band(int(self.rate.currentText()))
        return (frequencies >= low) & (frequencies <= high)

    def _target_level_mode_changed(self, _index):
        self.target_level_db.setEnabled(self.target_level_mode.currentData() == "manual")
        self._invalidate_eq_stages("Режим или уровень целевой кривой изменён")
        self._preview_eq_plot()

    def _manual_target_level_changed(self, _value):
        if self.target_level_mode.currentData() == "manual":
            self._invalidate_eq_stages("Ручной уровень целевой кривой изменён")
            self._preview_eq_plot()

    def _invalidate_crossover_stage(self):
        self._clear_phase_optimizer_results("Параметры кроссовера изменены.")
        self.crossover_solution = None
        self.eq_solution = None
        self.advanced_eq_solution = None
        current_state = self.speaker_workflows.get(getattr(self, "selected_speaker_id", None))
        if current_state is not None:
            current_state.digital_crossover = None
            current_state.peq = []
            current_state.preamp_db = 0.0
            current_state.validation_history = []
        if hasattr(self, "cross_table"):
            self.cross_table.setRowCount(0)
            self.digital_cross_table.setRowCount(0)
        # The user's confirmed target level is an invariant. Changing HPF/LPF
        # invalidates only the digital crossover and downstream PEQ; it must
        # never silently recalculate or shift the target level.
        if not self.target_level_confirmed:
            self.recommended_target_level = None
        if hasattr(self, "autoeq_run_button"):
            self.autoeq_run_button.setEnabled(False)
            self.cross_run_button.setEnabled(False)
            self.cross_run_button.setText("Рассчитать акустический кроссовер")
            self.autoeq_run_button.setText("3. Выполнить AutoEQ")
            self.recommend_level_button.setEnabled(
                self.eq_measurement is not None and not self.target_level_confirmed
            )
            self.confirm_level_button.setEnabled(
                self.eq_measurement is not None and not self.target_level_confirmed
            )
            self.confirm_level_button.setText(
                "✓ Уровень подтверждён" if self.target_level_confirmed
                else "Подтвердить уровень цели"
            )
            self.target_level_status.setText(
                "Параметры кроссовера изменены. Подтверждённый уровень цели сохранён."
                if self.target_level_confirmed else
                "Параметры кроссовера изменены. Уровень цели ещё не подтверждён."
            )
            self.cross_status.setText(
                "Настройки кроссовера изменены. Пересчитайте цифровые фильтры; "
                "уровень цели не изменяется."
            )
        self._refresh_navigation()

    def _invalidate_eq_stages(self, reason):
        restoring_state = str(reason).startswith("Восстановлено состояние")
        if not restoring_state:
            self.sweep_sum_response = None
            self.sweep_sum_responses = {}
            self.level_alignment_applied = False
            state = self.speaker_workflows.get(getattr(self, "selected_speaker_id", None))
            if state is not None:
                state.measured_spl_db = None
                state.level_alignment_target_spl_db = None
                state.level_trim_db = 0.0
            if self.project_data:
                self.project_data["level_alignment_applied"] = False
                self._persist_speaker_workflows()
        else:
            self.level_alignment_applied = bool((self.project_data or {}).get("level_alignment_applied", False))
        if hasattr(self, "level_alignment_apply_button"):
            self.level_alignment_apply_button.setEnabled(False)
        if hasattr(self, "level_spl_table"):
            self._refresh_level_spl_table()
        if hasattr(self, "level_alignment_status"):
            self.level_alignment_status.setText(
                "После изменения измерения, цели или фильтров требуется повторно измерить абсолютный SPL."
            )
        self.validation_report = None
        self.validation_payload = None
        self.validation_raw_payload = None
        self.validation_repeat_requested = False
        self.validation_repeatable = False
        self.validation_repeatability_p95_db = None
        if hasattr(self, "validation_correct_button"):
            self.validation_correct_button.setEnabled(False)
        if hasattr(self, "validation_status"):
            self.validation_status.setText("Цель, измерение или кроссовер изменены. Требуется новый AutoEQ и контроль.")
        self.target_level_confirmed = False
        self.recommended_target_level = None
        self.crossover_solution = None
        self.eq_solution = None
        self.advanced_eq_solution = None
        if hasattr(self, "cross_table"):
            self.cross_table.setRowCount(0)
            self.digital_cross_table.setRowCount(0)
        if hasattr(self, "confirm_level_button"):
            self.confirm_level_button.setEnabled(self.eq_measurement is not None)
            self.confirm_level_button.setText("Подтвердить уровень цели")
            self.recommend_level_button.setText("Рассчитать рекомендуемый уровень")
            self.cross_run_button.setText("Рассчитать акустический кроссовер")
            self.autoeq_run_button.setText("3. Выполнить AutoEQ")
            self.recommend_level_button.setEnabled(self.eq_measurement is not None)
            self.cross_run_button.setEnabled(False)
            self.autoeq_run_button.setEnabled(False)
            self.target_level_status.setText(
                f"{reason}. Рассчитайте и подтвердите уровень целевой кривой."
            )
        self.refresh_frequency_plot()
        self._refresh_navigation()

    def recommend_target_level(self):
        try:
            frequencies, measured, target_shape, sample_rate, _ = self._eq_data()
            low_hz, high_hz = self._effective_eq_band(sample_rate)
            band = (frequencies >= low_hz) & (frequencies <= high_hz)
            if np.count_nonzero(band) < 8:
                raise ValueError("Недостаточно измерительных точек в диапазоне AutoEQ.")
            # Robust level alignment: logarithmic-frequency weighted median,
            # MAD outlier rejection and a robust feasibility interval. This
            # prevents a single narrow peak/null from moving the whole target.
            fit_low = max(float(self.level_fit_low.value()), low_hz)
            fit_high = min(float(self.level_fit_high.value()), high_hz)
            if fit_low >= fit_high:
                raise ValueError(
                    f"Окно подгонки {self.level_fit_low.value()}–{self.level_fit_high.value()} Hz "
                    f"не пересекается с рабочей полосой динамика {low_hz:.0f}–{high_hz:.0f} Hz."
                )
            recommendation = calculate_target_level(
                frequencies, measured, target_shape, fit_low, fit_high,
                max_boost_db=float(self.eq_boost.value()),
                max_cut_db=float(self.eq_cut.value()),
            )
            relative_offset = float(self.level_offset_spin.value())
            initial_level = float(np.clip(recommendation.offset_db + relative_offset, -60.0, 12.0))
            coverage_fit = fit_target_level_coverage(
                frequencies, measured, target_shape, fit_low, fit_high, initial_level,
                max_boost_db=float(self.eq_boost.value()),
                max_cut_db=float(self.eq_cut.value()),
                required_coverage_percent=85.0,
                step_db=0.1,
                minimum_offset_db=-60.0,
            )
            if not coverage_fit.reached:
                self.recommended_target_level = None
                self.target_level_status.setText(
                    f"Автоматический подбор остановлен. {coverage_fit.message} "
                    f"Проверьте измерение, рабочее окно и ограничения PEQ."
                )
                self._preview_eq_plot()
                return
            level = coverage_fit.offset_db
            self.recommended_target_level = level
            self.target_level_db.setValue(level)
            self.target_level_status.setText(
                f"Рекомендуемый уровень: {level:.1f} dB. "
                f"Покрытие коррекцией: {coverage_fit.coverage_percent:.1f}% "
                f"(требуется ≥{coverage_fit.required_coverage_percent:.0f}%); "
                f"достоверное покрытие измерением: {coverage_fit.measurement_coverage_percent:.1f}%. "
                f"Исходная статистическая оценка: {recommendation.offset_db:+.1f} dB; "
                f"поправка полосы: {relative_offset:+.1f} dB; "
                f"автоматическое снижение: {initial_level - level:.1f} dB. "
                f"Достоверность исходной оценки: {recommendation.confidence}; "
                f"робастный разброс: {recommendation.robust_spread_db:.2f} dB; "
                f"точек: {recommendation.inlier_count}/{recommendation.point_count}. "
                f"{coverage_fit.message} Проверьте график и подтвердите уровень."
            )
            self._preview_eq_plot()
        except Exception as exc:
            QMessageBox.warning(self, "Не удалось подобрать уровень", str(exc))

    def confirm_target_level(self):
        try:
            if self.target_level_mode.currentData() == "auto":
                if self.recommended_target_level is None:
                    self.recommend_target_level()
                if self.recommended_target_level is None:
                    return
                level = float(self.recommended_target_level)
            else:
                level = float(self.target_level_db.value())
            self.target_level_db.blockSignals(True)
            self.target_level_db.setValue(level)
            self.target_level_db.blockSignals(False)
            self.target_level_confirmed = True
            self.recommend_level_button.setEnabled(False)
            self.confirm_level_button.setEnabled(False)
            self.cross_run_button.setEnabled(True)
            self.autoeq_run_button.setEnabled(False)
            self.crossover_solution = None
            self.eq_solution = None
            self.target_level_status.setText(
                f"✓ Уровень цели подтверждён: {level:.1f} dB. Следующий этап — настройка акустического кроссовера."
            )
            self.confirm_level_button.setText("✓ Уровень подтверждён")
            self._preview_eq_plot()
            self._refresh_navigation()
        except Exception as exc:
            QMessageBox.warning(self, "Ошибка подтверждения уровня", str(exc))

    def _preview_eq_plot(self):
        """Refresh the shared frequency-response plot."""
        self.refresh_frequency_plot()

    def _invalidate_autoeq_only(self, *_args):
        """Clear only downstream EQ results; preserve the confirmed target and crossover."""
        self.eq_solution = None
        self.advanced_eq_solution = None
        state = self.speaker_workflows.get(getattr(self, "selected_speaker_id", None))
        if state is not None:
            state.peq = []
            state.preamp_db = 0.0
            state.validation_history = []
            state.measured_spl_db = None
            state.level_alignment_target_spl_db = None
            state.level_trim_db = 0.0
        self.level_alignment_applied = False
        if self.project_data:
            self.project_data["level_alignment_applied"] = False
            self._persist_speaker_workflows()
        if hasattr(self, "level_alignment_apply_button"):
            self.level_alignment_apply_button.setEnabled(False)
        if hasattr(self, "level_spl_table"):
            self._refresh_level_spl_table()
        if hasattr(self, "level_alignment_status"):
            self.level_alignment_status.setText(
                "Параметры AutoEQ изменены. Повторно выполните измерение уровня после настройки."
            )
        if hasattr(self, "validation_correct_button"):
            self.validation_correct_button.setEnabled(False)
        if hasattr(self, "validation_status"):
            self.validation_status.setText("Параметры AutoEQ изменены. Контрольное измерение необходимо выполнить заново.")
        if hasattr(self, "peq"):
            self.peq.setRowCount(31)
            for row in range(31):
                for col, value in enumerate((str(row + 1), "0", "0", "0")):
                    self.peq.setItem(row, col, QTableWidgetItem(value))
        if hasattr(self, "shelf_candidate_table"):
            for row in range(2):
                for col in range(4):
                    self.shelf_candidate_table.setItem(row, col, QTableWidgetItem("—"))
        if hasattr(self, "autoeq_run_button"):
            self.autoeq_run_button.setEnabled(
                bool(self.target_level_confirmed and self.crossover_solution is not None)
            )
            self.autoeq_run_button.setText("3. Выполнить AutoEQ")
        if hasattr(self, "eq_status"):
            self.eq_status.setText("Настройки AutoEQ изменены. Выполните расчёт заново.")
        self.validation_report = None
        self.validation_payload = None
        self.validation_raw_payload = None
        self.refresh_frequency_plot()
        self._refresh_navigation()

    def run_autoeq(self):
        # A failed rerun must never leave a stale prior solution visible or valid.
        self.validation_report = None
        self.validation_payload = None
        self.validation_raw_payload = None
        self.eq_solution = None
        self.advanced_eq_solution = None
        current_state = self.speaker_workflows.get(getattr(self, "selected_speaker_id", None))
        if current_state is not None:
            current_state.peq = []
            current_state.preamp_db = 0.0
            current_state.validation_history = []
        if hasattr(self, "level_alignment_apply_button"):
            self.level_alignment_apply_button.setEnabled(False)
        if hasattr(self, "peq"):
            self.peq.setRowCount(31)
            for row in range(31):
                for col, value in enumerate((str(row + 1), "0", "0", "0")):
                    self.peq.setItem(row, col, QTableWidgetItem(value))
        self.eq_status.setText("Предыдущий результат сброшен. Выполняется новый расчёт…")
        self._refresh_navigation()
        self.autoeq_run_button.setText("Выполняется AutoEQ…")
        self.autoeq_run_button.setEnabled(False)
        QApplication.processEvents()
        try:
            if not self.target_level_confirmed:
                raise ValueError("Сначала выберите и подтвердите уровень целевой кривой.")
            if self.crossover_solution is None:
                raise ValueError("Сначала рассчитайте акустический кроссовер.")
            frequencies, measured, target_shape, sample_rate, source_name = self._eq_data()
            post_crossover = self.crossover_solution.predicted_db.copy()

            # PEQ is fitted only after the user has confirmed target level and
            # completed the acoustic crossover stage.
            low_hz, high_hz = self._effective_eq_band(sample_rate)
            fit_band = (frequencies >= low_hz) & (frequencies <= high_hz)
            if np.count_nonzero(fit_band) < 48:
                raise ValueError("Недостаточно точек в выбранной полосе AutoEQ.")
            target_level = float(self.target_level_db.value())
            level_note = (
                "автоматически подобран и подтверждён до кроссовера"
                if self.target_level_mode.currentData() == "auto"
                else "задан вручную и подтверждён до кроссовера"
            )
            # Preserve the confirmed target's absolute level in the passband.
            # Only the frequency-dependent acoustic crossover roll-off is
            # applied at the band edges; its passband gain must be 0 dB.
            crossover_shape = np.asarray(self.crossover_solution.target_db, dtype=float)
            if crossover_shape.shape != target_shape.shape:
                raise ValueError("Размер целевой характеристики кроссовера не совпадает с измерением.")
            target = target_shape + target_level + crossover_shape
            reference_low, reference_high = reference_band_for_speaker(self.selected_speaker_id)
            reference_mask = (
                (frequencies >= reference_low) & (frequencies <= reference_high)
                & np.isfinite(crossover_shape)
            )
            if np.count_nonzero(reference_mask) < 8:
                raise ValueError("Недостаточно точек в фиксированной опорной полосе для проверки уровня цели.")
            reference_shift = float(np.median(crossover_shape[reference_mask]))
            if abs(reference_shift) > 0.10:
                raise RuntimeError(
                    f"Кроссовер смещает утверждённую целевую кривую относительно её опорной полосы "
                    f"на {reference_shift:+.2f} dB. Расчёт остановлен."
                )

            advanced_solution = None
            if self.shelf_enabled.isChecked():
                if self.shelf_slope_min.value() > self.shelf_slope_max.value():
                    raise ValueError("Минимальный Shelf slope не может быть выше максимального.")
                advanced_solution = dsp_calculations.optimize_shelves_then_peq(
                    frequencies, post_crossover, target, sample_rate,
                    min_frequency_hz=low_hz,
                    max_frequency_hz=high_hz,
                    shelf_gain_limit_db=float(self.shelf_gain_limit.value()),
                    shelf_slope_min=float(self.shelf_slope_min.value()),
                    shelf_slope_max=float(self.shelf_slope_max.value()),
                    max_peq_filters=int(self.count.value()),
                    max_boost_db=float(self.eq_boost.value()),
                    max_cut_db=float(self.eq_cut.value()),
                )
                if not advanced_solution.success:
                    raise RuntimeError("Shelf-assisted AutoEQ не подтвердил сходимость: " + advanced_solution.message)
                solution = advanced_solution.peq
            else:
                solution = dsp_calculations.optimize_peq(
                    frequencies, post_crossover, target, sample_rate,
                    max_filters=int(self.count.value()),
                    min_frequency_hz=low_hz,
                    max_frequency_hz=high_hz,
                    max_boost_db=float(self.eq_boost.value()),
                    max_cut_db=float(self.eq_cut.value()),
                )
            self.advanced_eq_solution = advanced_solution
            if advanced_solution is not None:
                for row, section in enumerate((advanced_solution.low_shelf, advanced_solution.high_shelf)):
                    values = ("—", "—", "—", "—") if section is None else (
                        f"{section.kind}", f"{section.frequency_hz:.1f}",
                        f"{section.gain_db:+.2f}", f"{section.slope:.2f}",
                    )
                    for col, value in enumerate(values):
                        self.shelf_candidate_table.setItem(row, col, QTableWidgetItem(value))
            else:
                for row in range(2):
                    for col in range(4):
                        self.shelf_candidate_table.setItem(row, col, QTableWidgetItem("—"))
            if not solution.success:
                raise RuntimeError(
                    "Оптимизатор PEQ не подтвердил сходимость. Результат не принят "
                    "и не будет отмечен как завершённый. Подробности: " + solution.message
                )
            self.eq_solution = solution
            self._save_current_speaker_state()
            self.refresh_frequency_plot()
            self.peq.setRowCount(31)
            for row in range(31):
                if row < len(solution.filters):
                    section = solution.filters[row]
                    values = (str(row + 1), f"{section.frequency_hz:.0f}",
                              f"{section.gain_db:.1f}", f"{section.q:.2f}")
                else:
                    values = (str(row + 1), "0.0", "0.0", "0.0")
                for col, value in enumerate(values):
                    self.peq.setItem(row, col, QTableWidgetItem(value))

            self.autoeq_run_button.setText("✓ AutoEQ рассчитан")
            self.autoeq_run_button.setEnabled(True)
            crossover_note = (
                "HPF/LPF отключены"
                if self.crossover_solution.alignment == "bypass"
                else ", ".join(
                    name for name, enabled in (
                        (f"HPF {self.cross_hpf_frequency.value()} Hz", self.cross_hpf_enabled.isChecked()),
                        (f"LPF {self.cross_lpf_frequency.value()} Hz", self.cross_lpf_enabled.isChecked()),
                    ) if enabled
                )
            )
            low_frequency_boosts = [
                section for section in solution.filters
                if section.frequency_hz < 100.0 and section.gain_db > 3.0
            ]
            low_boost_note = (
                " ВНИМАНИЕ: буст выше +3 dB ниже 100 Hz требует проверки запаса "
                "мощности усилителя и хода динамика."
                if low_frequency_boosts else ""
            )
            shelf_note = ""
            if advanced_solution is not None:
                low_label = (
                    f"{advanced_solution.low_shelf.gain_db:+.2f} dB"
                    if advanced_solution.low_shelf is not None else "не требуется"
                )
                high_label = (
                    f"{advanced_solution.high_shelf.gain_db:+.2f} dB"
                    if advanced_solution.high_shelf is not None else "не требуется"
                )
                shelf_note = (
                    f" Shelf-кандидаты: Low={low_label} / High={high_label}; "
                    f"общая RMS-ошибка {advanced_solution.error_rms_db:.2f} dB. "
                    "Эти блоки пока только расчётные и не входят в экспорт."
                )
            self.eq_status.setText(
                f"Источник: {source_name}. Кроссовер: {crossover_note}. "
                f"Уровень цели: {target_level:.1f} dB ({level_note}). "
                f"Рабочая полоса AutoEQ: {low_hz:.0f}–{high_hz:.0f} Hz. "
                f"PEQ: {len(solution.filters)} из {self.count.value()}. "
                f"Ошибка RMS: {solution.error_rms_db:.2f} dB. "
                f"Пиковая коррекция: {solution.peak_correction_db:.2f} dB; "
                f"рекомендуемый preamp: {solution.recommended_preamp_db:.2f} dB. "
                f"{solution.message}{low_boost_note}{shelf_note}"
            )
            self._refresh_navigation()
        except Exception as exc:
            self.autoeq_run_button.setText("3. Выполнить AutoEQ")
            self.autoeq_run_button.setEnabled(True)
            self.eq_status.setText(f"AutoEQ не выполнен. Результат не принят: {exc}")
            QMessageBox.critical(self, "Ошибка последовательного расчёта", str(exc))

    def run_acoustic_crossover(self):
        # Invalidate both previous crossover and PEQ results before recalculation.
        self.crossover_solution = None
        self.eq_solution = None
        if hasattr(self, "cross_table"):
            self.cross_table.setRowCount(0)
            self.digital_cross_table.setRowCount(0)
        self.autoeq_run_button.setEnabled(False)
        self._refresh_navigation()
        self.cross_status.setText("Предыдущий результат сброшен. Выполняется новый расчёт…")
        self.cross_run_button.setText("Расчёт кроссовера…")
        self.cross_run_button.setEnabled(False)
        QApplication.processEvents()
        try:
            if not self.target_level_confirmed:
                raise ValueError("Сначала выберите и подтвердите уровень целевой кривой.")
            frequencies, measured, _target, sample_rate, source_name = self._eq_data()
            enabled = []
            if self.cross_hpf_enabled.isChecked():
                enabled.append((
                    "highpass", int(self.cross_hpf_order.currentData()),
                    float(self.cross_hpf_frequency.value())
                ))
            if self.cross_lpf_enabled.isChecked():
                enabled.append((
                    "lowpass", int(self.cross_lpf_order.currentData()),
                    float(self.cross_lpf_frequency.value())
                ))

            if not enabled:
                solution = CrossoverSolution(
                    alignment="bypass", acoustic_family="Не применяется",
                    acoustic_order=0, acoustic_frequency_hz=0.0, filters=(),
                    frequencies_hz=frequencies.copy(), target_db=np.zeros_like(frequencies),
                    predicted_db=measured.copy(), error_rms_db=0.0,
                    success=True, message="Both crossover filters are disabled."
                )
                rows = [("Отключён", "—", "—", "—")]
            else:
                hpf_hint = float(self.cross_hpf_frequency.value())
                lpf_hint = float(self.cross_lpf_frequency.value())
                solution = dsp_calculations.auto_select_acoustic_crossover(
                    frequencies, measured, sample_rate,
                    hpf_enabled=self.cross_hpf_enabled.isChecked(),
                    hpf_frequency_hint_hz=hpf_hint,
                    lpf_enabled=self.cross_lpf_enabled.isChecked(),
                    lpf_frequency_hint_hz=lpf_hint,
                    fit_band_hz=(
                        float(self.low.value()),
                        min(float(self.high.value()), sample_rate / 2.0 - 1.0),
                    ),
                    reference_band_hz=reference_band_for_speaker(self.selected_speaker_id),
                )
                if solution.success:
                    # Reflect the chosen design in the controls, but suppress
                    # their signals so the accepted target level is untouched.
                    controls = [
                        self.cross_family, self.cross_hpf_order, self.cross_hpf_frequency,
                        self.cross_lpf_order, self.cross_lpf_frequency,
                    ]
                    for control in controls:
                        control.blockSignals(True)
                    try:
                        family_index = self.cross_family.findData(solution.acoustic_family)
                        if family_index >= 0:
                            self.cross_family.setCurrentIndex(family_index)
                        for order_control, selected_order in (
                            (self.cross_hpf_order, solution.highpass_order),
                            (self.cross_lpf_order, solution.lowpass_order),
                        ):
                            if selected_order is not None:
                                order_index = order_control.findData(int(selected_order))
                                if order_index >= 0:
                                    order_control.setCurrentIndex(order_index)
                        # Do not overwrite the acoustic target boundary with
                        # the optimized digital Fc. They are distinct values:
                        # the target boundary remains user-defined, while the
                        # digital implementation Fc is shown in its own table.
                    finally:
                        for control in controls:
                            control.blockSignals(False)
                    self._save_current_crossover_settings()
                    enabled = []
                    if self.cross_hpf_enabled.isChecked():
                        enabled.append((
                            "highpass", int(self.cross_hpf_order.currentData()),
                            float(self.cross_hpf_frequency.value())
                        ))
                    if self.cross_lpf_enabled.isChecked():
                        enabled.append((
                            "lowpass", int(self.cross_lpf_order.currentData()),
                            float(self.cross_lpf_frequency.value())
                        ))
                if not solution.success:
                    raise RuntimeError(
                        "Не удалось рассчитать кроссовер: " + solution.message
                    )

                # Enforce the user's explicit filter switches. With LPF off,
                # a low-pass section must never be silently introduced by the
                # optimizer or by a combined-crossover path.
                expected_kinds = set()
                if self.cross_hpf_enabled.isChecked():
                    expected_kinds.add("highpass")
                if self.cross_lpf_enabled.isChecked():
                    expected_kinds.add("lowpass")
                unexpected = [section.kind for section in solution.filters
                              if section.kind not in expected_kinds]
                if unexpected:
                    raise RuntimeError(
                        "В расчёте появились фильтры, отключённые пользователем: "
                        + ", ".join(unexpected)
                    )
                rows = []
                for alignment, order, cutoff in enabled:
                    rows.append((
                        "HPF (ФВЧ)" if alignment == "highpass" else "LPF (ФНЧ)",
                        str(self.cross_family.currentData()),
                        f"{order}-й ({order * 6} дБ/окт)",
                        f"{cutoff:.0f}",
                    ))

            self.crossover_solution = solution
            self._save_current_speaker_state()
            self.refresh_frequency_plot()
            self.autoeq_run_button.setEnabled(True)
            self.cross_table.setRowCount(len(rows))
            for row, values in enumerate(rows):
                for col, value in enumerate(values):
                    self.cross_table.setItem(row, col, QTableWidgetItem(value))

            digital_filters = tuple(solution.filters)
            logical_rows = []
            family_key = str(self.cross_family.currentData()).strip().lower().replace("-", "").replace(" ", "")
            for alignment, order, cutoff in enabled:
                kind = alignment
                sections = [section for section in digital_filters if section.kind == kind]
                if not sections:
                    continue
                fc_values = [section.frequency_hz for section in sections]
                fc_text = f"{float(np.mean(fc_values)):.0f}"
                if family_key in ("linkwitzriley", "lr"):
                    architecture = f"{len(sections)} biquad, Q=0.707 фикс."
                else:
                    architecture = f"{len(sections)} biquad"
                logical_rows.append((
                    f"{'HPF' if kind == 'highpass' else 'LPF'} LR{order * 6}"
                    if family_key in ("linkwitzriley", "lr")
                    else f"{'HPF' if kind == 'highpass' else 'LPF'} {self.cross_family.currentData()}",
                    architecture, fc_text, str(len(sections))
                ))
            self.digital_cross_table.setRowCount(max(1, len(logical_rows)))
            if logical_rows:
                for row, values in enumerate(logical_rows):
                    for col, value in enumerate(values):
                        self.digital_cross_table.setItem(row, col, QTableWidgetItem(value))
            else:
                values = ("—", "Фильтры не требуются", "—", "0")
                for col, value in enumerate(values):
                    self.digital_cross_table.setItem(0, col, QTableWidgetItem(value))
            self.cross_run_button.setText("✓ Кроссовер рассчитан")
            self.cross_run_button.setEnabled(True)
            active_names = []
            if self.cross_hpf_enabled.isChecked():
                active_names.append(f"HPF {self.cross_hpf_frequency.value()} Hz")
            if self.cross_lpf_enabled.isChecked():
                active_names.append(f"LPF {self.cross_lpf_frequency.value()} Hz")
            if not active_names:
                status_text = (
                    f"Источник: {source_name}. HPF и LPF отключены. "
                    "Исходная АЧХ передана в AutoEQ без кроссоверной фильтрации."
                )
            else:
                status_text = (
                    f"Источник: {source_name}. Включены: {', '.join(active_names)}. "
                    f"Тип: {self.cross_family.currentText()}. "
                    f"Ошибка аппроксимации АЧХ: {solution.error_rms_db:.2f} dB. "
                    "Это амплитудная оптимизация; фаза и суммирование полос требуют "
                    "комплексных sweep-измерений."
                )
            if not self.cross_lpf_enabled.isChecked():
                status_text += (
                    " LPF выключен: ФНЧ отсутствует в цифровом каскаде. "
                    "ВЧ после HPF не должны спадать из-за кроссовера; "
                    "изменения после AutoEQ зависят от PEQ и целевой кривой."
                )
            self.cross_status.setText(status_text)
            self._refresh_navigation()
        except Exception as exc:
            self.cross_run_button.setText("Рассчитать акустический кроссовер")
            self.cross_run_button.setEnabled(True)
            self.cross_status.setText(f"Кроссовер не рассчитан. Результат не принят: {exc}")
            self._refresh_navigation()
            QMessageBox.critical(self, "Ошибка синтеза кроссовера", str(exc))
