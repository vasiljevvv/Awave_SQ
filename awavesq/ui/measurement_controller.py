"""Microphone setup and MMM measurement UI controller."""
import json
from datetime import datetime
from pathlib import Path

import numpy as np
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout,
    QHBoxLayout, QLabel, QMessageBox, QPushButton, QSpinBox, QVBoxLayout,
    QWidget,
)

from awavesq.ui.workers import MmmWorker


class MeasurementControllerMixin:
    """Owns microphone configuration and MMM capture lifecycle UI."""

    def measure_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(7)
        title = QLabel("Измерительная система")
        title.setStyleSheet("font-size:14pt;font-weight:600")
        layout.addWidget(title)
        layout.addWidget(QLabel(
            "Текущая тестовая версия проверяет аудиовход, сохраняет диагностическую "
            "запись и загружает файлы калибровки микрофона."
        ))
        layout.addWidget(QLabel(
            "MMM, логарифмический Sweep, фазовый анализ и AutoEQ пока находятся "
            "в разработке и не обозначаются как готовые функции."
        ))
        self.device_summary = QLabel("Аудиоустройства ещё не проверены.")
        layout.addWidget(self.device_summary)
        refresh = QPushButton("Обновить список аудиоустройств")
        refresh.clicked.connect(self.refresh_devices)
        layout.addWidget(refresh)
        layout.addStretch()
        # Device diagnostics are shown in the microphone setup step.

    def mic_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        title = QLabel("USB-микрофон и калибровка")
        title.setStyleSheet("font-size:14pt;font-weight:600")
        layout.addWidget(title)

        form = QFormLayout()
        form.setContentsMargins(0, 2, 0, 2)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(5)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form.setContentsMargins(0, 2, 0, 2)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(5)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.mic = QComboBox()
        self.mic.currentIndexChanged.connect(self.device_changed)
        self.mic.currentIndexChanged.connect(self._refresh_navigation)
        self.rate = QComboBox()
        self.rate.addItems(["44100", "48000", "96000", "192000"])
        self.rate.setCurrentText("48000")
        self.channels = QComboBox()
        self.channels.addItems(["1"])
        self.orientation = QComboBox()
        self.orientation.addItems(["0°", "90°"])
        self.orientation.currentIndexChanged.connect(self._refresh_navigation)
        form.addRow("Устройство ввода", self.mic)
        form.addRow("Частота дискретизации", self.rate)
        form.addRow("Входной каналов", self.channels)
        form.addRow("Ориентация калибровки", self.orientation)
        layout.addLayout(form)
        self.device_summary = QLabel("Аудиоустройства ещё не проверены.")
        self.device_summary.setWordWrap(True)
        layout.addWidget(self.device_summary)

        row = QHBoxLayout()
        refresh = QPushButton("Обновить устройства")
        refresh.clicked.connect(self.refresh_devices)
        self.test_button = QPushButton("Записать тест входа (3 секунды)")
        self.test_button.clicked.connect(self.run_input_test)
        row.addWidget(refresh)
        row.addWidget(self.test_button)
        layout.addLayout(row)

        self.input_result = QLabel(
            "Тест входа ещё не выполнялся. Запись сохранит необработанный WAV-файл."
        )
        self.input_result.setWordWrap(True)
        layout.addWidget(self.input_result)

        layout.addWidget(QLabel("Калибровочные файлы"))
        cal_row = QHBoxLayout()
        self.load_cal_button = QPushButton("Загрузить файл для выбранной ориентации")
        self.load_cal_button.clicked.connect(self.load_calibration_file)
        cal_row.addWidget(self.load_cal_button)
        layout.addLayout(cal_row)
        self.calibration_status = QLabel("Калибровки 0° и 90° не загружены.")
        self.calibration_status.setWordWrap(True)
        layout.addWidget(self.calibration_status)
        layout.addWidget(QLabel(
            "Файл проверяется и сохраняется в настройках текущего сеанса. "
            "Поправка будет применяться к спектру после подключения MMM-движка; "
            "тестовая WAV-запись остаётся сырой."
        ))
        layout.addStretch()
        self.addtab("03 Микрофон", w)

    def mmm_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        title = QLabel("MMM — пространственно усреднённая АЧХ")
        title.setStyleSheet("font-size:14pt;font-weight:600")
        layout.addWidget(title)
        layout.addWidget(QLabel(
            "Методика REW RTA: периодический розовый шум 64k, FFT 64k, Rectangular, "
            "93,75% overlap. Сядьте на водительское место и медленно перемещайте "
            "направленный вверх микрофон от уха к уху, делая круговые движения у каждого уха. "
            "Измеряется один динамик за раз; MMM не измеряет фазу и задержку."
        ))
        warning = QLabel(
            "Важно: выбор динамика присваивает измерению имя и папку, но не управляет маршрутизацией DSP. "
            "Вручную отключите остальные динамики. Измерение включает все действующие DSP-фильтры "
            "и PEQ этого канала. Если рассчитываете новый набор с нуля, отключите прежние HPF/LPF/PEQ "
            "на измеряемом канале, сохранив безопасную защиту динамика. Если оставляете их включёнными, "
            "новые рассчитанные секции будут добавочными, а не заменой старых."
        )
        warning.setWordWrap(True)
        warning.setStyleSheet("padding:7px;border:1px solid #9a7138;border-radius:6px;background:#2b2418;color:#f0d7a8")
        layout.addWidget(warning)
        self.mmm_protocol_confirm = QCheckBox(
            "Громкость системы и уровень тестового сигнала не менялись с первого замера."
        )
        self.mmm_protocol_confirm.setToolTip(
            "Подтвердите одинаковые мастер-громкость головного устройства/DSP и цифровой уровень "
            "тестового сигнала для всех исходных замеров проекта."
        )
        self.mmm_mute_confirm = QCheckBox(
            "Остальные динамики отключены в DSP (Mute)."
        )
        self.mmm_mute_confirm.setToolTip(
            "Подтвердите, что активен только выбранный измеряемый динамик; остальные выходы DSP отключены."
        )
        layout.addWidget(self.mmm_protocol_confirm)
        layout.addWidget(self.mmm_mute_confirm)
        form = QFormLayout()
        form.setContentsMargins(0, 2, 0, 2)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(5)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.mmm_output = QComboBox()
        self.mmm_output.currentIndexChanged.connect(self._refresh_navigation)
        self.mmm_record_samples = QSpinBox()
        self.mmm_record_samples.setRange(48000, 28800000)
        self.mmm_record_samples.setSingleStep(48000)
        self.mmm_record_samples.setValue(1440000)
        self.mmm_driver_type = QComboBox()
        self.mmm_driver_type.setEditable(True)
        self.mmm_driver_type.addItems([
            "Широкополосник — правый", "Широкополосник — левый",
            "Мидбас — правый", "Мидбас — левый",
            "Тыловой динамик — левый (положение условное)",
            "Тыловой динамик — правый (положение условное)",
            "Сабвуфер", "Другой динамик",
        ])
        self.mmm_driver_type.setCurrentIndex(-1)
        self.mmm_driver_type.setEditText("")
        self.mmm_driver_type.currentTextChanged.connect(self._speaker_text_changed)
        self.mmm_averages = QSpinBox()
        self.mmm_averages.setRange(2, 500)
        self.mmm_averages.setValue(100)
        self.mmm_driver_type.currentIndexChanged.connect(self.set_mmm_preset)
        self.mmm_average_time = QLabel("Ожидаемая длительность: 9,8 с при 48 kHz")
        self.mmm_averages.valueChanged.connect(self.update_mmm_sample_time)
        self.mmm_record_time = QLabel("30,00 с при 48 kHz")
        self.mmm_record_samples.valueChanged.connect(self.update_mmm_sample_time)
        self.rate.currentTextChanged.connect(self.update_mmm_sample_time)
        self.mmm_level = QDoubleSpinBox()
        self.mmm_level.setRange(-30.0, -0.1)
        self.mmm_level.setSingleStep(0.5)
        self.mmm_level.setValue(-3.0)
        self.mmm_level.setSuffix(" dBFS peak")
        form.addRow("Измеряемый динамик", self.mmm_driver_type)
        form.addRow("Число усреднений (Stop at)", self.mmm_averages)
        form.addRow("Ожидаемая длительность", self.mmm_average_time)
        form.addRow("Выходное устройство", self.mmm_output)
        form.addRow("Лимит записи (сэмплы)", self.mmm_record_samples)
        form.addRow("Максимальная длительность", self.mmm_record_time)
        form.addRow("Пиковый уровень тестового сигнала", self.mmm_level)
        layout.addLayout(form)

        buttons = QHBoxLayout()
        self.mmm_start = QPushButton("Начать MMM")
        self.mmm_start.setProperty("role", "primary")
        self.mmm_start.clicked.connect(self.start_mmm)
        self.mmm_stop = QPushButton("Остановить")
        self.mmm_stop.setProperty("role", "danger")
        self.mmm_stop.setEnabled(False)
        self.mmm_stop.clicked.connect(self.stop_mmm)
        refresh = QPushButton("Обновить устройства")
        refresh.clicked.connect(self.refresh_devices)
        self.mmm_export = QPushButton("Экспорт пакета для REW")
        self.mmm_export.setEnabled(False)
        self.mmm_export.clicked.connect(self.export_last_mmm)
        buttons.addWidget(self.mmm_start)
        buttons.addWidget(self.mmm_stop)
        buttons.addWidget(self.mmm_export)
        buttons.addWidget(refresh)
        layout.addLayout(buttons)

        self.rew_import_button = QPushButton("Импортировать измерение REW (.frd / .txt / .csv)")
        self.rew_import_button.clicked.connect(self.load_eq_measurement)
        layout.addWidget(self.rew_import_button)

        self.mmm_status = QLabel(
            "Перед запуском выберите выходное устройство и проверьте, что "
            "громкость системы/усилителя установлена на безопасный уровень."
        )
        self.mmm_status.setWordWrap(True)
        layout.addWidget(self.mmm_status)

        self.addtab("04 Измерение", w)

    def set_mmm_preset(self, index):
        presets = {0: 100, 1: 100, 2: 80, 3: 80, 4: 50}
        if index in presets:
            self.mmm_averages.setValue(presets[index])
        self.update_mmm_sample_time()

    def update_mmm_sample_time(self, *_):
        if not hasattr(self, "mmm_record_samples"):
            return
        rate = int(self.rate.currentText())
        seconds = self.mmm_record_samples.value() / rate
        required = (65536 + (self.mmm_averages.value() - 1) * 4096) / rate
        self.mmm_record_time.setText(f"{seconds:.2f} с при {rate} Hz")
        self.mmm_average_time.setText(
            f"{required:.2f} с при {rate} Hz; FFT 64k, overlap 93,75%"
        )

    def start_mmm(self):
        if self.capture_lock_active:
            return
        validation_mode = bool(self.validation_requested)
        self.validation_requested = False
        if validation_mode and self.eq_solution is None:
            QMessageBox.warning(self, "Нет AutoEQ", "Сначала рассчитайте AutoEQ для выбранного динамика.")
            return
        if not self.project_data:
            QMessageBox.warning(self, "Нет активного проекта", "Сначала создайте или откройте проект на вкладке «Проект».")
            self.tabs.setCurrentIndex(0)
            return
        if not self.selected_speaker_id:
            QMessageBox.warning(self, "Динамик не выбран", "Вернитесь к схеме автомобиля и выберите динамик.")
            self.tabs.setCurrentIndex(1)
            return
        if not self.mmm_protocol_confirm.isChecked():
            QMessageBox.warning(
                self, "Не подтверждён уровень измерения",
                "Перед каждым замером подтвердите, что мастер-громкость и цифровой уровень тестового сигнала "
                "не менялись относительно остальных исходных измерений проекта."
            )
            return
        if not self.mmm_mute_confirm.isChecked():
            QMessageBox.warning(
                self, "Не подтверждена маршрутизация",
                "Отключите остальные выходы DSP и подтвердите, что работает только выбранный динамик."
            )
            return
        device = self.selected_device()
        output_device = self.mmm_output.currentData()
        if device is None or output_device is None:
            QMessageBox.warning(self, "Нет устройства", "Выберите микрофон и выходное аудиоустройство.")
            return
        if int(self.channels.currentData() or 1) != 1:
            QMessageBox.warning(
                self, "Нужен один канал",
                "Текущая версия MMM записывает один входной канал. Выберите 1 канал на вкладке «Микрофон».",
            )
            return
        calibration = self.calibrations.get(self.orientation.currentText())
        if validation_mode and calibration is None:
            QMessageBox.warning(
                self, "Для контроля нужна калибровка",
                "Контрольное MMM требует загруженного калибровочного файла для выбранной ориентации микрофона."
            )
            return
        if calibration is None:
            answer = QMessageBox.question(
                self, "Нет калибровки",
                "Для выбранной ориентации микрофона калибровочный файл не загружен. "
                "Продолжить измерение без калибровочной поправки?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.mmm_calibration_used = calibration is not None
        self.pending_mmm_context = {
            "capture_mode": "validation" if validation_mode else "measurement",
            "input_device": device.name,
            "input_host_api": device.host_api,
            "output_device": next((d.name for d in self.output_devices if d.index == int(output_device)), None),
            "output_host_api": next((d.host_api for d in self.output_devices if d.index == int(output_device)), None),
            "measurement_started_at": datetime.now().astimezone().isoformat(),
            "microphone_calibration_orientation": self.orientation.currentText(),
            "microphone_calibration_source": calibration.source if calibration else None,
            "digital_stimulus_level_dbfs_peak": float(self.mmm_level.value()),
            "master_volume_consistency_confirmed": bool(self.mmm_protocol_confirm.isChecked()),
            "single_speaker_routing_confirmed": bool(self.mmm_mute_confirm.isChecked()),
            "driver_type": self.mmm_driver_type.currentText().strip(),
            "project_name": self.project_data.get("project_name"),
            "project_dir": self.project_data.get("project_dir"),
            "averages_count": int(self.mmm_averages.value()),
            "fft_length": 65536,
            "window": "Rectangular",
            "overlap_percent": 93.75,
            "rta_smoothing": "1/48 octave display",
            "normalization_band_hz": list(self.measurement_service.reference_band_for_speaker(self.selected_speaker_id)),
            "record_samples_limit": int(self.mmm_record_samples.value()),
            "record_duration_limit_seconds": self.mmm_record_samples.value() / int(self.rate.currentText()),
        }
        required_samples = 65536 + (self.mmm_averages.value() - 1) * 4096
        if required_samples > self.mmm_record_samples.value():
            QMessageBox.warning(self, "Недостаточная длина записи", f"Для выбранного числа усреднений нужно не менее {required_samples} сэмплов.")
            return
        if not validation_mode:
            self.eq_measurement = None
            self.last_mmm_payload = None
            self.last_mmm_context = None
            self.mmm_export.setEnabled(False)
            if hasattr(self, "eq_source_status"):
                self.eq_source_status.setText("Источник АЧХ: выполняется новое MMM-измерение.")
                self.crossover_source_status.setText("Источник АЧХ: выполняется новое MMM-измерение.")
            self._invalidate_eq_stages("Запущено новое измерение MMM")
        else:
            self.validation_status.setText("Выполняется независимое контрольное MMM. Не меняйте громкость, DSP-маршрут и настройки микрофона.")
            self.validation_measure_button.setEnabled(False)
        self.mmm_start.setEnabled(False)
        self.mmm_start.setText("MMM выполняется…")
        self.mmm_stop.setEnabled(True)
        for control in (self.mic, self.rate, self.channels, self.orientation, self.mmm_output, self.mmm_record_samples, self.mmm_averages, self.mmm_driver_type, self.mmm_protocol_confirm, self.mmm_mute_confirm, self.rew_import_button):
            control.setEnabled(False)
        self.mmm_status.setText(
            "Измерение выполняется. Медленно перемещайте микрофон в зоне головы; "
            "не меняйте громкость и не переключайте устройства."
        )
        driver_folder = self.project_service.safe_folder_name(self.mmm_driver_type.currentText().strip()).replace(" ", "_")
        measurement_dir = self.project_service.storage_directory(
            self.project_data["project_dir"], "Measurements/MMM", driver_folder
        )
        self.mmm_worker = MmmWorker(
            device.index, int(output_device), int(self.rate.currentText()),
            int(self.mmm_record_samples.value()), int(self.mmm_averages.value()),
            float(self.mmm_level.value()), calibration, measurement_dir,
            self.measurement_service.reference_band_for_speaker(self.selected_speaker_id),
            self.measurement_service,
        )
        self.mmm_worker.result_ready.connect(self.on_mmm_result)
        self.mmm_worker.failed.connect(self.on_mmm_failed)
        self.mmm_worker.finished.connect(self.on_mmm_worker_finished)
        self._set_capture_lock(True)
        self.mmm_worker.start()

    def stop_mmm(self):
        if self.mmm_worker is not None:
            self.mmm_worker.cancel_event.set()
            self.mmm_status.setText("Останавливаю измерение…")

    def on_mmm_result(self, payload):
        result, wav_path, csv_path = payload
        self.last_mmm_payload = payload
        self.last_mmm_context = dict(self.pending_mmm_context or {})
        driver_name = self.last_mmm_context.get("driver_type") or self.selected_speaker_name or "Динамик"
        validation_mode = self.last_mmm_context.get("capture_mode") == "validation"
        if result.callback_warnings:
            warning_text = "; ".join(result.callback_warnings)
            if validation_mode:
                self.validation_status.setText(
                    "Контрольный MMM не принят: аудиопоток сообщил предупреждения. "
                    "Повторите измерение после проверки маршрутизации и USB-аудио.\n"
                    + warning_text
                )
                self.validation_measure_button.setEnabled(True)
                self.validation_correct_button.setEnabled(False)
            else:
                self.mmm_status.setText(
                    "Запись сохранена для диагностики, но не принята как измерение АЧХ: "
                    "аудиопоток сообщил предупреждения. Повторите MMM после проверки USB-аудио.\n"
                    + warning_text
                )
            self.mmm_export.setEnabled(True)
            self._refresh_navigation()
            return
        if validation_mode:
            self._process_validation_result(result, wav_path, csv_path)
        else:
            self.eq_measurement = (
                result.frequencies_hz.copy(), result.calibrated_response_db.copy(), f"MMM — {driver_name}"
            )
            self._save_current_speaker_state()
            self._invalidate_eq_stages("Получено новое измерение MMM")
            self.refresh_frequency_plot()
            if hasattr(self, "eq_source_status"):
                self.eq_source_status.setText(f"Источник АЧХ: MMM — {driver_name}")
            if hasattr(self, "crossover_source_status"):
                self.crossover_source_status.setText(f"Источник АЧХ: MMM — {driver_name}")
        try:
            measurement_project = self.last_mmm_context.get("project_dir") or self.project_data["project_dir"]
            self.project_service.add_measurement(measurement_project, {
                "mode": "MMM_VALIDATION" if validation_mode else "MMM", "created_at": self.last_mmm_context.get("measurement_started_at"),
                "driver": self.last_mmm_context.get("driver_type"),
                "wav_file": str(wav_path), "csv_file": str(csv_path),
                "sample_rate_hz": int(result.sample_rate), "averages": int(result.segments_averaged),
                "microphone_calibration": self.last_mmm_context.get("microphone_calibration_source"),
                "digital_stimulus_level_dbfs_peak": self.last_mmm_context.get("digital_stimulus_level_dbfs_peak"),
                "master_volume_consistency_confirmed": self.last_mmm_context.get("master_volume_consistency_confirmed", False),
                "single_speaker_routing_confirmed": self.last_mmm_context.get("single_speaker_routing_confirmed", False),
            })
            self.refresh_project_display()
        except Exception as exc:
            self.statusBar().showMessage(f"Измерение сохранено, но журнал проекта не обновлён: {exc}")
        self.mmm_export.setEnabled(True)
        self._refresh_navigation()
        warnings = "; ".join(result.callback_warnings) if result.callback_warnings else "нет"
        calibration_used = self.mmm_calibration_used
        normalization_low, normalization_high = result.normalization_band_hz
        clipping_warning = (
            "ВНИМАНИЕ: входной сигнал клиппирует — уменьшите уровень и повторите измерение. "
            if result.input_peak >= 0.999 else ""
        )
        self.mmm_status.setText(
            f"{clipping_warning}Измерение завершено. Спектральных сегментов усреднено: {result.segments_averaged}. "
            f"Вход Peak: {20*np.log10(max(result.input_peak, 1e-12)):.1f} dBFS; "
            f"RMS: {20*np.log10(max(result.input_rms, 1e-12)):.1f} dBFS. "
            f"Состояния аудиопотока: {warnings}.\n"
            f"Калибровка: {'применена' if calibration_used else 'не применялась'}. "
            f"Кривая относительная, нормирована по {normalization_low:.0f}–{normalization_high:.0f} Hz; "
            "абсолютный SPL не измеряется.\n"
            f"WAV: {wav_path}\nCSV: {csv_path}"
        )

    def export_last_mmm(self):
        if self.last_mmm_payload is None:
            QMessageBox.information(self, "Нет измерения", "Сначала выполните MMM.")
            return
        result, _wav_path, _csv_path = self.last_mmm_payload
        default_name = f"AwaveSQ_MMM_REW_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
        export_project = (self.last_mmm_context or {}).get("project_dir") or self.project_data["project_dir"]
        export_dir = self.project_service.storage_directory(export_project, "Exports")
        destination, _ = QFileDialog.getSaveFileName(
            self, "Экспорт измерения для REW",
            str(export_dir / default_name),
            "Архив REW comparison (*.zip)",
        )
        if not destination:
            return
        if not destination.lower().endswith(".zip"):
            destination += ".zip"
        metadata = dict(self.last_mmm_context or {})
        calibration_source = metadata.get("microphone_calibration_source")
        try:
            path = self.export_service.export_mmm_rew(result, destination, metadata, calibration_source)
            self.statusBar().showMessage(f"Пакет для REW сохранён: {path}")
            QMessageBox.information(self, "Экспорт завершён",
                f"Архив создан:\n{path}\n\n"
                "Внутри: синхронная стереозапись (выходной сигнал + микрофон), "
                "два отдельных WAV, три файла АЧХ без выдуманной фазы и metadata.json.\n\n"
                "Для сравнения АЧХ импортируйте один из response/*.txt в REW как "
                "частотную характеристику. WAV — исходные данные, а не импульсная характеристика.")
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка экспорта", str(exc))
    def on_mmm_failed(self, message):
        self.mmm_status.setText(f"MMM не завершено: {message}")
        if hasattr(self, "validation_status") and (self.pending_mmm_context or {}).get("capture_mode") == "validation":
            self.validation_status.setText(f"Контрольное MMM не завершено: {message}")
            self.validation_measure_button.setEnabled(True)

    def on_mmm_worker_finished(self):
        worker = self.sender()
        self._set_capture_lock(False)
        if worker is self.mmm_worker:
            self.mmm_worker = None
        self.mmm_start.setEnabled(True)
        self.mmm_start.setText("Начать MMM")
        self.mmm_stop.setEnabled(False)
        if hasattr(self, "validation_measure_button"):
            self.validation_measure_button.setEnabled(True)
        for control in (self.mic, self.rate, self.channels, self.orientation, self.mmm_output, self.mmm_record_samples, self.mmm_averages, self.mmm_driver_type, self.mmm_protocol_confirm, self.mmm_mute_confirm, self.rew_import_button):
            control.setEnabled(True)
        self.mmm_protocol_confirm.setChecked(False)
        self.mmm_mute_confirm.setChecked(False)
        if worker is not None:
            worker.deleteLater()
