"""Speaker selection and per-speaker workflow UI controller."""
from pathlib import Path

import numpy as np
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from awavesq.ui.car_map import CarSpeakerMap
from awavesq.domain.speaker_workflow import SpeakerWorkflowState, default_crossover_settings


class SpeakerControllerMixin:
    """Owns speaker-map interaction and persisted per-speaker UI state."""

    def vehicle_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        heading = QLabel("Changan UNI-S / CS55 Plus — расположение динамиков")
        heading.setStyleSheet("font-size:16pt;font-weight:650")
        layout.addWidget(heading)
        intro = QLabel(
            "Интерактивная модель Changan UNI-S / CS55 Plus в виде сверху. Нажмите на маркер динамика. AwaveSQ выберет соответствующую полосу "
            "и откроет её рабочий этап. Перед MMM необходимо отключить остальные полосы в DSP вручную."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        row = QHBoxLayout()
        row.setSpacing(16)
        self.car_speaker_map = CarSpeakerMap()
        self.car_speaker_map.speakerSelected.connect(self.select_speaker)
        row.addWidget(self.car_speaker_map, 1)
        details = QVBoxLayout()
        details.setSpacing(8)
        details.addWidget(QLabel("КОНФИГУРАЦИЯ АУДИОСИСТЕМЫ"))
        self.selected_speaker_status = QLabel("Динамик не выбран")
        self.selected_speaker_status.setWordWrap(True)
        self.selected_speaker_status.setStyleSheet(
            "font-size:15pt;font-weight:650;padding:12px;background:#1d2b39;"
            "border:1px solid #3c617b;border-radius:8px;color:#e8f7ff"
        )
        details.addWidget(self.selected_speaker_status)
        details.addWidget(QLabel(
            "Широкополосники: левая и правая стойки A\n"
            "Мидбасы: передние двери\n"
            "Сабвуфер: багажное отделение"
        ))
        details.addWidget(QLabel(
            "Модель показывает расположение элементов системы, а не физическую "
            "маршрутизацию DSP. Выбор маркера не выполняет Mute других динамиков."
        ))
        details.addStretch(1)
        self.vehicle_next_button = QPushButton("Перейти к настройке выбранного динамика")
        self.vehicle_next_button.setProperty("role", "primary")
        self.vehicle_next_button.setEnabled(False)
        self.vehicle_next_button.clicked.connect(self.start_selected_speaker_work)
        details.addWidget(self.vehicle_next_button)
        row.addLayout(details, 1)
        layout.addLayout(row, 1)
        self.addtab("02 Автомобиль", page)

    def _persist_speaker_workflows(self):
        if not self.project_data:
            return
        project_dir = Path(self.project_data["project_dir"])
        manifest_path = project_dir / "awavesq-project.json"
        try:
            import json
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["speaker_workflows"] = {
                speaker_id: state.to_dict()
                for speaker_id, state in self.speaker_workflows.items()
            }
            manifest["target_profiles"] = self.target_profiles
            manifest["level_alignment_applied"] = bool(getattr(self, "level_alignment_applied", False))
            write_project_manifest(project_dir, manifest)
            self.project_data.update(manifest)
            self.project_data["project_dir"] = str(project_dir)
        except Exception as exc:
            self.statusBar().showMessage(
                f"Не удалось сохранить состояние динамиков в проекте: {exc}"
            )

    def _save_current_speaker_state(self):
        speaker_id = getattr(self, "selected_speaker_id", None)
        state = self.speaker_workflows.get(speaker_id) if speaker_id else None
        if state is None:
            return
        if self.eq_measurement is None:
            state.measurement = None
        else:
            frequencies, response, source_name = self.eq_measurement
            state.measurement = {
                "frequencies_hz": np.asarray(frequencies, dtype=float).tolist(),
                "response_db": np.asarray(response, dtype=float).tolist(),
                "source_name": str(source_name),
            }
        if self.eq_target is None:
            state.target = None
        else:
            frequencies, response, source_name = self.eq_target
            state.target = {
                "frequencies_hz": np.asarray(frequencies, dtype=float).tolist(),
                "response_db": np.asarray(response, dtype=float).tolist(),
                "source_name": str(source_name),
            }
        if hasattr(self, "cross_hpf_enabled"):
            state.acoustic_crossover = self._current_crossover_settings()
        if hasattr(self, "dsp_input_channel_edit"):
            state.dsp_input_channel = self.dsp_input_channel_edit.text().strip()
            state.dsp_output_channel = self.dsp_output_channel_edit.text().strip()
            state.geometric_delay_ms = float(self.dsp_delay_ms.value())
            state.polarity_inverted = self.dsp_polarity_check.isChecked()
            normalized_rotation = int(round(self.dsp_phase_rotation.value() / 6.0) * 6)
            self.dsp_phase_rotation.setValue(normalized_rotation)
            state.set_phase_rotation(normalized_rotation)
        if self.crossover_solution is not None:
            state.digital_crossover = {
                "alignment": self.crossover_solution.alignment,
                "acoustic_family": self.crossover_solution.acoustic_family,
                "acoustic_order": int(self.crossover_solution.acoustic_order),
                "acoustic_frequency_hz": float(self.crossover_solution.acoustic_frequency_hz),
                "error_rms_db": float(self.crossover_solution.error_rms_db),
                "filters": [
                    {"kind": item.kind, "frequency_hz": float(item.frequency_hz),
                     "gain_db": float(item.gain_db), "q": float(item.q)}
                    for item in self.crossover_solution.filters
                ],
            }
            state.transfer_status["crossover"] = "calculated"
        if self.eq_solution is not None:
            state.peq = [
                {"frequency_hz": float(item.frequency_hz),
                 "gain_db": float(item.gain_db), "q": float(item.q)}
                for item in self.eq_solution.filters
            ]
            state.preamp_db = float(self.eq_solution.recommended_preamp_db)
            state.target_level_db = float(self.target_level_db.value())
            state.transfer_status["peq"] = "calculated"
        self._persist_speaker_workflows()

    def _restore_speaker_state(self, state):
        if state.measurement:
            self.eq_measurement = (
                np.asarray(state.measurement["frequencies_hz"], dtype=float),
                np.asarray(state.measurement["response_db"], dtype=float),
                str(state.measurement.get("source_name", state.display_name)),
            )
        else:
            self.eq_measurement = None
        # Prefer project-level target profiles: a type-specific profile
        # overrides the shared system curve. Legacy per-speaker targets remain
        # a fallback for projects created before target-profile support.
        self._apply_active_target_profile()
        if self.eq_target is None and state.target:
            self.eq_target = (
                np.asarray(state.target["frequencies_hz"], dtype=float),
                np.asarray(state.target["response_db"], dtype=float),
                str(state.target.get("source_name", "Сохранённая цель")),
            )
        # Derived filters are deliberately invalidated and must be recalculated
        # from this speaker's own measurement and target.
        self.crossover_solution = None
        self.eq_solution = None
        self.advanced_eq_solution = None
        self.target_level_confirmed = False
        self.recommended_target_level = None
        self.level_alignment_applied = bool((self.project_data or {}).get("level_alignment_applied", False))
        if hasattr(self, "level_spl_table"):
            self._refresh_level_spl_table()
        if hasattr(self, "dsp_input_channel_edit"):
            self.dsp_input_channel_edit.setText(state.dsp_input_channel)
            self.dsp_output_channel_edit.setText(state.dsp_output_channel)
            self.dsp_delay_ms.setValue(float(state.geometric_delay_ms))
            self.dsp_polarity_check.setChecked(bool(state.polarity_inverted))
            self.dsp_phase_rotation.setValue(int(state.phase_rotation_deg))
        self.last_mmm_payload = None
        self.last_mmm_context = None
        if hasattr(self, "mmm_export"):
            self.mmm_export.setEnabled(False)
        if hasattr(self, "eq_source_status"):
            source = self.eq_measurement[2] if self.eq_measurement else "ещё не выбран"
            self.eq_source_status.setText(f"Источник АЧХ: {source}")
            self.crossover_source_status.setText(f"Источник АЧХ: {source}")
            target_name = self.eq_target[2] if self.eq_target else "ровная характеристика 0 дБ"
            self.eq_target_status.setText(f"Цель: {target_name}.")
            self._invalidate_eq_stages("Восстановлено состояние выбранного динамика")
            self._preview_eq_plot()

    def _current_crossover_settings(self):
        return {
            "hpf_enabled": self.cross_hpf_enabled.isChecked(),
            "hpf_order": int(self.cross_hpf_order.currentData()),
            "hpf_frequency_hz": int(self.cross_hpf_frequency.value()),
            "lpf_enabled": self.cross_lpf_enabled.isChecked(),
            "lpf_order": int(self.cross_lpf_order.currentData()),
            "lpf_frequency_hz": int(self.cross_lpf_frequency.value()),
            "family": str(self.cross_family.currentData()),
        }

    def _save_current_crossover_settings(self):
        speaker_id = getattr(self, "selected_speaker_id", None)
        state = self.speaker_workflows.get(speaker_id) if speaker_id else None
        if state is not None and hasattr(self, "cross_hpf_enabled"):
            state.acoustic_crossover = self._current_crossover_settings()
            self._persist_speaker_workflows()

    def _apply_crossover_settings(self, settings):
        controls = (
            self.cross_hpf_enabled, self.cross_hpf_order, self.cross_hpf_frequency,
            self.cross_lpf_enabled, self.cross_lpf_order, self.cross_lpf_frequency,
            self.cross_family,
        )
        for control in controls:
            control.blockSignals(True)
        try:
            self.cross_hpf_enabled.setChecked(bool(settings.get("hpf_enabled", False)))
            self.cross_hpf_order.setCurrentIndex(
                max(0, self.cross_hpf_order.findData(int(settings.get("hpf_order", 4))))
            )
            self.cross_hpf_frequency.setValue(int(settings.get("hpf_frequency_hz", 20)))
            self.cross_lpf_enabled.setChecked(bool(settings.get("lpf_enabled", False)))
            self.cross_lpf_order.setCurrentIndex(
                max(0, self.cross_lpf_order.findData(int(settings.get("lpf_order", 4))))
            )
            self.cross_lpf_frequency.setValue(int(settings.get("lpf_frequency_hz", 20000)))
            family_index = self.cross_family.findData(settings.get("family", "Linkwitz-Riley"))
            self.cross_family.setCurrentIndex(max(0, family_index))
        finally:
            for control in controls:
                control.blockSignals(False)

    def _select_speaker_by_name(self, name, navigate=False, preserve_measurement=False):
        clean = str(name or "").strip()
        if not clean:
            return
        self._save_current_speaker_state()
        changed = bool(self.selected_speaker_name and self.selected_speaker_name != clean)
        if changed and self.capture_lock_active:
            self.statusBar().showMessage("Смена динамика заблокирована до завершения MMM.")
            return
        if changed and not preserve_measurement:
            self.eq_measurement = None
            self.last_mmm_payload = None
            self.last_mmm_context = None
            if hasattr(self, "mmm_export"):
                self.mmm_export.setEnabled(False)
            self.refresh_frequency_plot()
            if hasattr(self, "mmm_status"):
                self.mmm_status.setText("Выбран другой динамик. Выполните новое MMM или импортируйте REW-файл.")
            if hasattr(self, "eq_source_status"):
                self.eq_source_status.setText("Источник АЧХ: требуется новое измерение для выбранного динамика.")
            if hasattr(self, "crossover_source_status"):
                self.crossover_source_status.setText("Источник АЧХ: требуется новое измерение для выбранного динамика.")
            if hasattr(self, "recommend_level_button"):
                self._invalidate_eq_stages("Выбран другой динамик")
        speaker_id = next(
            (sid for sid, (label, _x, _y) in CarSpeakerMap.SPEAKERS.items() if label == clean),
            "custom",
        )
        self.selected_speaker_id = speaker_id
        self.selected_speaker_name = clean
        if hasattr(self, "level_alignment_apply_button"):
            self.level_alignment_apply_button.setEnabled(False)
            self._refresh_level_spl_table()
        if speaker_id not in self.speaker_workflows:
            driver_type = (
                "wideband" if speaker_id.startswith("wide_") else
                "midbass" if speaker_id.startswith("mid_") else
                "rear" if speaker_id.startswith("rear_") else
                "subwoofer" if speaker_id == "sub" else "custom"
            )
            known_models = {
                "wide_l": "CDT ES-02A", "wide_r": "CDT ES-02A",
                "mid_l": "Best Balance R6", "mid_r": "Best Balance R6",
                "sub": "Recoil PW10D2",
            }
            self.speaker_workflows[speaker_id] = SpeakerWorkflowState(
                speaker_id=speaker_id, display_name=clean,
                driver_type=driver_type, model=known_models.get(speaker_id, ""),
            )
        state_for_speaker = self.speaker_workflows[speaker_id]
        self._apply_level_fit_window()
        if not state_for_speaker.acoustic_crossover:
            state_for_speaker.acoustic_crossover = default_crossover_settings(speaker_id)
        self._apply_crossover_settings(state_for_speaker.acoustic_crossover)
        self._restore_speaker_state(state_for_speaker)
        if hasattr(self, "car_speaker_map"):
            self.car_speaker_map.set_selected(speaker_id)
        if hasattr(self, "mmm_driver_type") and self.mmm_driver_type.currentText() != clean:
            self.mmm_driver_type.blockSignals(True)
            self.mmm_driver_type.setCurrentText(clean)
            self.mmm_driver_type.blockSignals(False)
        if hasattr(self, "selected_speaker_status"):
            self.selected_speaker_status.setText(clean)
        if hasattr(self, "vehicle_next_button"):
            self.vehicle_next_button.setEnabled(bool(self.project_data))
        self._refresh_navigation()
        self.refresh_frequency_plot()
        if navigate:
            self.start_selected_speaker_work()

    def _speaker_text_changed(self, text):
        clean = str(text or "").strip()
        if not clean:
            return
        self._select_speaker_by_name(clean, navigate=False)

    def select_speaker(self, speaker_id):
        if not self.project_data:
            self.tabs.setCurrentIndex(0)
            QMessageBox.information(self, "Сначала проект", "Создайте или откройте проект, затем выберите динамик.")
            return
        if speaker_id not in CarSpeakerMap.SPEAKERS:
            return
        label = CarSpeakerMap.SPEAKERS[speaker_id][0]
        self._select_speaker_by_name(label, navigate=False)
        self.statusBar().showMessage(f"Выбран динамик: {label}")
        self.start_selected_speaker_work()

    def start_selected_speaker_work(self):
        if not self.selected_speaker_id:
            return
        if self.mic.currentData() is None:
            self.tabs.setCurrentIndex(2)
            self.statusBar().showMessage("Сначала выберите USB-микрофон и калибровку.")
        else:
            self.tabs.setCurrentIndex(3)
            self.statusBar().showMessage(
                f"Готово к измерению: {self.selected_speaker_name}. Проверьте Mute остальных полос DSP."
            )
        self._refresh_navigation()
