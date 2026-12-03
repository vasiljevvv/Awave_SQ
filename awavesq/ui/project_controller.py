"""Project, device and calibration UI controller mixin.

This module owns Qt presentation and user interaction for project lifecycle,
audio-device selection and calibration-file loading. Persistent project logic,
audio capture and calibration parsing remain in their service modules.
"""
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QTableWidgetItem, QVBoxLayout, QWidget,
)

from awavesq.application.measurement_service import measurement_service
from awavesq.calibration import load_calibration
from awavesq.paths import user_data_dir
from awavesq.application.project_service import project_service
from awavesq.domain.speaker_workflow import SpeakerWorkflowState


class ProjectControllerMixin:
    """UI actions for project lifecycle and measurement-device setup."""

    def project_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        title = QLabel("Проект измерений")
        title.setStyleSheet("font-size:14pt;font-weight:600")
        layout.addWidget(title)
        layout.addWidget(QLabel(
            "Каждое измерение сохраняется внутри выбранного проекта. Создайте новый проект "
            "или откройте существующий перед началом MMM и импортом REW."
        ))
        form = QFormLayout()
        self.project_name_edit = QLineEdit()
        self.project_name_edit.setPlaceholderText("Например: Changan UNI-S — настройка SQ")
        self.project_parent_edit = QLineEdit(str(Path.home() / "Documents" / "AwaveSQ Projects"))
        browse = QPushButton("Обзор…")
        browse.clicked.connect(self.browse_project_parent)
        parent_row = QHBoxLayout()
        parent_row.addWidget(self.project_parent_edit, 1)
        parent_row.addWidget(browse)
        form.addRow("Название проекта", self.project_name_edit)
        form.addRow("Папка для проектов", parent_row)
        layout.addLayout(form)
        actions = QHBoxLayout()
        create_btn = QPushButton("Создать проект")
        create_btn.setProperty("role", "primary")
        create_btn.clicked.connect(self.create_new_project)
        open_btn = QPushButton("Открыть проект…")
        open_btn.clicked.connect(self.open_existing_project)
        actions.addWidget(create_btn)
        actions.addWidget(open_btn)
        layout.addLayout(actions)
        self.project_status = QLabel()
        self.project_status.setWordWrap(True)
        self.project_status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.project_measurements = QLabel()
        self.project_measurements.setWordWrap(True)
        layout.addWidget(self.project_status)
        layout.addWidget(self.project_measurements)
        layout.addStretch()
        self.refresh_project_display()
        self.addtab("01 Проект", w)

    def browse_project_parent(self):
        current = self.project_parent_edit.text().strip() or str(Path.home())
        folder = QFileDialog.getExistingDirectory(self, "Выберите место хранения проектов", current)
        if folder:
            self.project_parent_edit.setText(folder)

    def _reset_project_workflow(self):
        self.speaker_workflows = {}
        self.level_alignment_applied = bool((self.project_data or {}).get("level_alignment_applied", False))
        self.target_profiles = (self.project_data or {}).get(
            "target_profiles", {"global": None, "driver_types": {}}
        )
        if not isinstance(self.target_profiles, dict):
            self.target_profiles = {}
        self.target_profiles.setdefault("global", None)
        self.target_profiles.setdefault("driver_types", {})
        saved_states = (self.project_data or {}).get("speaker_workflows", {})
        for speaker_id, payload in saved_states.items():
            try:
                self.speaker_workflows[speaker_id] = SpeakerWorkflowState.from_dict(payload)
            except Exception:
                continue
        self.selected_speaker_id = None
        self.selected_speaker_name = ""
        self.eq_measurement = None
        self.eq_target = None
        self.eq_solution = None
        self.crossover_solution = None
        self.target_level_confirmed = False
        self.recommended_target_level = None
        self.last_mmm_payload = None
        self.last_mmm_context = None
        self.pending_mmm_context = None
        if hasattr(self, "car_speaker_map"):
            self.car_speaker_map.set_selected(None)
        if hasattr(self, "selected_speaker_status"):
            self.selected_speaker_status.setText("Динамик не выбран")
        if hasattr(self, "vehicle_next_button"):
            self.vehicle_next_button.setEnabled(False)
        if hasattr(self, "mmm_driver_type"):
            self.mmm_driver_type.blockSignals(True)
            self.mmm_driver_type.setCurrentIndex(-1)
            self.mmm_driver_type.setEditText("")
            self.mmm_driver_type.blockSignals(False)
        if hasattr(self, "eq_source_status"):
            self.eq_source_status.setText("Источник АЧХ: ещё не выбран.")
            self.crossover_source_status.setText("Источник АЧХ: ещё не выбран.")
            self.eq_target_status.setText("Цель: ровная характеристика 0 дБ.")
            self._invalidate_eq_stages("Открыт другой проект")
        if hasattr(self, "sweep_step_index"):
            saved_sweeps = (self.project_data or {}).get("sweep_measurements", {})
            self.sweep_results = {}
            self.sweep_analysis_by_speaker = {}
            self.sweep_completed_steps.clear()
            for index, step in enumerate(self.sweep_steps):
                history = saved_sweeps.get(step["speaker_id"], [])
                if history:
                    self.sweep_results[index] = list(history)
                    self.sweep_completed_steps.add(index)
                    latest = history[-1]
                    try:
                        analysis_folder = Path(latest["frequency_response_file"]).parent
                        self.sweep_analysis_by_speaker[step["speaker_id"]] = measurement_service.load_sweep_analysis(analysis_folder)
                    except Exception as load_error:
                        self.statusBar().showMessage(
                            f"Не удалось восстановить Sweep {step['speaker_id']}: {load_error}"
                        )
            incomplete = [
                index for index in range(len(self.sweep_steps))
                if index not in self.sweep_completed_steps
            ]
            self.sweep_step_index = incomplete[0] if incomplete else len(self.sweep_steps) - 1
            self.update_sweep_route_preview()
            self.refresh_sweep_phase_table()
        if hasattr(self, "mmm_export"):
            self.mmm_export.setEnabled(False)
        for axes_name, canvas_name in (
            ("mmm_axes", "mmm_canvas"), ("eq_axes", "eq_canvas"), ("cross_axes", "cross_canvas")
        ):
            axes = getattr(self, axes_name, None)
            canvas = getattr(self, canvas_name, None)
            if axes is not None and canvas is not None:
                axes.clear()
                canvas.draw_idle()
        if hasattr(self, "peq"):
            self.peq.setRowCount(31)
            for row in range(31):
                for col, value in enumerate((str(row + 1), "0", "0", "0")):
                    self.peq.setItem(row, col, QTableWidgetItem(value))
        if hasattr(self, "eq_status"):
            self.eq_status.setText("Расчёт ещё не выполнялся.")
            self.cross_status.setText("Расчёт кроссовера ещё не выполнялся.")
        self._refresh_navigation()

    def create_new_project(self):
        if self.capture_lock_active:
            QMessageBox.information(self, "MMM выполняется", "Дождитесь завершения измерения перед сменой проекта.")
            return
        name = self.project_name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Название проекта не задано", "Введите название проекта.")
            self.project_name_edit.setFocus()
            return
        parent_text = self.project_parent_edit.text().strip()
        if not parent_text:
            QMessageBox.warning(self, "Не выбрано место хранения", "Укажите папку, в которой будет создан проект.")
            return
        parent = Path(parent_text).expanduser()
        try:
            parent.mkdir(parents=True, exist_ok=True)
            manifest = project_service.create_project(name, parent)
            self.project_data = dict(manifest)
            self.project_data["project_dir"] = str(parent / manifest["folder_name"])
            self._reset_project_workflow()
            self.refresh_project_display()
            self.statusBar().showMessage(f"Создан проект: {self.project_data['project_dir']}")
            self._refresh_navigation()
            self.tabs.setCurrentIndex(1)
            QMessageBox.information(
                self, "Проект создан",
                f"Папка проекта создана:\n{self.project_data['project_dir']}\n\n"
                "Измерения будут сохраняться в этой папке."
            )
        except FileExistsError as exc:
            QMessageBox.warning(self, "Папка уже существует", f"{exc}\nВыберите другое имя или откройте существующий проект.")
        except Exception as exc:
            QMessageBox.critical(self, "Не удалось создать проект", str(exc))

    def open_existing_project(self):
        if self.capture_lock_active:
            QMessageBox.information(self, "MMM выполняется", "Дождитесь завершения измерения перед сменой проекта.")
            return
        folder = QFileDialog.getExistingDirectory(self, "Открыть проект AwaveSQ", str(Path.home()))
        if not folder:
            return
        try:
            self.project_data = project_service.load_project(folder)
            self._reset_project_workflow()
            self.refresh_project_display()
            self.statusBar().showMessage(f"Открыт проект: {folder}")
            self._refresh_navigation()
            self.tabs.setCurrentIndex(1)
        except Exception as exc:
            QMessageBox.critical(self, "Не удалось открыть проект", str(exc))

    def refresh_project_display(self):
        if not hasattr(self, "project_status"):
            return
        if not self.project_data:
            self.project_status.setText(
                "Активный проект не выбран. MMM и импорт REW заблокированы до создания или открытия проекта."
            )
            self.project_measurements.setText("Измерения: —")
            if hasattr(self, "project_brief"):
                self.project_brief.setText("Проект не выбран")
            if hasattr(self, "header_project"):
                self.header_project.setText("Проект не выбран")
            self._refresh_navigation()
            return
        project_dir = Path(self.project_data["project_dir"])
        try:
            import json
            manifest = json.loads((project_dir / "awavesq-project.json").read_text(encoding="utf-8"))
            count = len(manifest.get("measurements", []))
            self.project_data.update(manifest)
            self.project_data["project_dir"] = str(project_dir)
            self.project_status.setText(
                f"Активный проект: {manifest.get('project_name', project_dir.name)}\nПапка: {project_dir}"
            )
            self.project_measurements.setText(
                f"Зарегистрировано измерений: {count}\n"
                "Структура: Measurements/MMM, Measurements/REW, Exports, Targets, "
                "Calibration, Diagnostics, Reports"
            )
            if hasattr(self, "project_brief"):
                self.project_brief.setText(f"АКТИВНЫЙ ПРОЕКТ\n{manifest.get('project_name', project_dir.name)}")
            if hasattr(self, "header_project"):
                self.header_project.setText(str(manifest.get("project_name", project_dir.name)))
            self._refresh_navigation()
        except Exception as exc:
            self.project_status.setText(f"Ошибка чтения проекта: {exc}")
            self.project_measurements.setText("Журнал измерений недоступен.")

    def refresh_devices(self):
        try:
            self.devices = measurement_service.list_input_devices()
            previous = self.mic.currentData() if hasattr(self, "mic") else None
            if hasattr(self, "mic"):
                self.mic.blockSignals(True)
                self.mic.clear()
                for device in self.devices:
                    label = (
                        f"{device.index}: {device.name} — {device.host_api} "
                        f"({device.channels} ch, {device.default_samplerate:.0f} Hz)"
                    )
                    self.mic.addItem(label, device.index)
                if previous is not None:
                    idx = self.mic.findData(previous)
                    if idx >= 0:
                        self.mic.setCurrentIndex(idx)
                self.mic.blockSignals(False)
                self.device_changed()
            if hasattr(self, "device_summary"):
                self.device_summary.setText(
                    f"Найдено входных устройств: {len(self.devices)}. "
                    "Выберите измерительный микрофон на вкладке «Микрофон»."
                )
            self.output_devices = measurement_service.list_output_devices()
            if hasattr(self, "mmm_output"):
                previous_output = self.mmm_output.currentData()
                self.mmm_output.blockSignals(True)
                self.mmm_output.clear()
                for output in self.output_devices:
                    label = (
                        f"{output.index}: {output.name} — {output.host_api} "
                        f"({output.channels} ch, {output.default_samplerate:.0f} Hz)"
                    )
                    self.mmm_output.addItem(label, output.index)
                if previous_output is not None:
                    output_index = self.mmm_output.findData(previous_output)
                    if output_index >= 0:
                        self.mmm_output.setCurrentIndex(output_index)
                self.mmm_output.blockSignals(False)
            if hasattr(self, "sweep_output"):
                previous_sweep_output = self.sweep_output.currentData()
                self.sweep_output.blockSignals(True)
                self.sweep_output.clear()
                for output in self.output_devices:
                    label = (
                        f"{output.index}: {output.name} — {output.host_api} "
                        f"({output.channels} ch, {output.default_samplerate:.0f} Hz)"
                    )
                    self.sweep_output.addItem(label, output.index)
                if previous_sweep_output is not None:
                    output_index = self.sweep_output.findData(previous_sweep_output)
                    if output_index >= 0:
                        self.sweep_output.setCurrentIndex(output_index)
                self.sweep_output.blockSignals(False)
            self.statusBar().showMessage(
                f"Обнаружено входных устройств: {len(self.devices)}"
            )
            self._refresh_navigation()
        except Exception as exc:
            self.statusBar().showMessage(f"Ошибка аудиосистемы: {exc}")
            QMessageBox.critical(self, "Ошибка аудиосистемы", str(exc))

    def selected_device(self):
        device_index = self.mic.currentData()
        for device in self.devices:
            if device.index == device_index:
                return device
        return None

    def device_changed(self):
        if not hasattr(self, "channels"):
            return
        device = self.selected_device()
        self.channels.clear()
        if device is None:
            self.channels.addItem("Нет доступного входа", 1)
            self.test_button.setEnabled(False)
            return
        self.test_button.setEnabled(True)
        for channel_count in range(1, min(device.channels, 2) + 1):
            self.channels.addItem(str(channel_count), channel_count)

    def load_calibration_file(self):
        orientation = self.orientation.currentText()
        path, _ = QFileDialog.getOpenFileName(
            self,
            f"Калибровочный файл для {orientation}",
            "",
            "Файлы калибровки (*.txt *.csv *.frd);;Все файлы (*.*)",
        )
        if not path:
            return
        try:
            curve = load_calibration(path)
            key = orientation
            self.calibrations[key] = curve
            low, high = curve.frequency_range
            self.update_calibration_status()
            self._refresh_navigation()
            QMessageBox.information(
                self,
                "Калибровка проверена",
                f"Файл: {Path(path).name}\n"
                f"Точек: {len(curve.frequencies_hz)}\n"
                f"Диапазон: {low:.1f}–{high:.1f} Hz\n"
                f"Ориентация: {orientation}\n\n"
                "Файл успешно прочитан. Применение поправки к спектру "
                "будет задействовано в MMM-модуле.",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка калибровочного файла", str(exc))

    def update_calibration_status(self):
        lines = []
        for orientation in ("0°", "90°"):
            curve = self.calibrations.get(orientation)
            if curve is None:
                lines.append(f"{orientation}: не загружена")
            else:
                low, high = curve.frequency_range
                lines.append(
                    f"{orientation}: {Path(curve.source).name} "
                    f"({len(curve.frequencies_hz)} точек, {low:.0f}–{high:.0f} Hz)"
                )
        self.calibration_status.setText("\n".join(lines))

    def run_input_test(self):
        device = self.selected_device()
        if device is None:
            QMessageBox.warning(self, "Нет устройства", "Выберите аудиовход.")
            return
        sample_rate = int(self.rate.currentText())
        channels = int(self.channels.currentData())
        try:
            self.test_button.setEnabled(False)
            self.test_button.setText("Запись выполняется…")
            self.statusBar().showMessage("Запись входного сигнала, 3 секунды…")
            QApplication.processEvents()
            output_dir = (Path(self.project_data["project_dir"]) / "Diagnostics") if self.project_data else (user_data_dir() / "Diagnostics")
            output_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output = output_dir / f"input_test_{stamp}.wav"
            report = measurement_service.capture_input_test(
                device.index, sample_rate, channels, 3.0, output
            )
            clipping_text = "ОБНАРУЖЕН КЛИППИНГ" if report.clipped else "Клиппинг не обнаружен"
            self.input_result.setText(
                f"Запись завершена: {report.duration_seconds:.1f} с\n"
                f"Peak: {report.peak_dbfs:.1f} dBFS | "
                f"RMS: {report.rms_dbfs:.1f} dBFS\n"
                f"{clipping_text}\n"
                f"WAV: {report.path}\n"
                "SNR не оценивается: для этого нужен известный тестовый "
                "акустический сигнал и корректная процедура измерения."
            )
            self.statusBar().showMessage("Тест входа завершён; WAV сохранён.")
            QMessageBox.information(
                self, "Тест входа завершён",
                f"{clipping_text}\nPeak: {report.peak_dbfs:.1f} dBFS\n"
                f"RMS: {report.rms_dbfs:.1f} dBFS\n\nФайл:\n{report.path}",
            )
        except Exception as exc:
            self.statusBar().showMessage("Ошибка тестовой записи.")
            QMessageBox.critical(self, "Не удалось записать вход", str(exc))
        finally:
            self.test_button.setEnabled(device is not None)
            self.test_button.setText("✓ Тест записан" if 'report' in locals() else "Записать тест входа (3 секунды)")
