"""Independent post-EQ validation UI controller."""
from datetime import datetime
from pathlib import Path

import numpy as np
from PySide6.QtWidgets import QLabel, QMessageBox, QPushButton, QTableWidgetItem, QVBoxLayout, QWidget

from awavesq.application.measurement_service import measurement_service
from awavesq.application.project_service import project_service
from awavesq.application.dsp_service import dsp_calculations


class ValidationControllerMixin:
    """Owns post-EQ MMM verification and full-set reoptimization interaction."""

    def start_validation_mmm(self):
        if self.eq_solution is None:
            QMessageBox.warning(self, "Нет AutoEQ", "Сначала выполните AutoEQ.")
            return
        answer = QMessageBox.question(
            self, "Контроль после эквализации",
            "Перед измерением перенесите текущие HPF/LPF и все 31 PEQ в DSP. "
            "Включите их на выбранном канале, отключите обработку других динамиков и "
            "не меняйте громкость системы. Выполнить контрольное MMM?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.validation_repeat_requested = (
            self.validation_report is not None and not self.validation_repeatable
        )
        self.validation_requested = True
        if self.validation_repeat_requested:
            self.validation_status.setText(
                "Повторный контроль для оценки повторяемости. Не меняйте громкость, положение микрофона и настройки DSP."
            )
        self.start_mmm()

    def _process_validation_result(self, result, wav_path, csv_path):
        try:
            if result.input_peak >= 0.999:
                raise RuntimeError("Входной сигнал клиппирует. Уменьшите уровень и повторите MMM; такой контроль не принимается.")
            if self.eq_solution is None or self.crossover_solution is None:
                raise RuntimeError("Расчёт AutoEQ или кроссовера был изменён. Контрольный результат не принят.")
            active_band = self._effective_eq_band(int(result.sample_rate))
            previous_payload = self.validation_payload
            previous_raw_payload = self.validation_raw_payload
            previous_report = self.validation_report
            repeat_requested = self.validation_repeat_requested
            self.validation_repeat_requested = False
            report = dsp_calculations.compare_post_eq_response(
                result.frequencies_hz, result.calibrated_response_db,
                self.eq_solution.frequencies_hz, self.eq_solution.target_db,
                active_band_hz=active_band,
                reference_band_hz=measurement_service.reference_band_for_speaker(self.selected_speaker_id),
            )
            repeatability_p95 = None
            repeatability_unstable = False
            if repeat_requested and previous_payload is not None and previous_report is not None and previous_raw_payload is not None:
                previous_f, previous_response = previous_payload
                previous_on_current = np.interp(
                    np.log(result.frequencies_hz), np.log(previous_f), previous_response
                )
                repeat_mask = (
                    (result.frequencies_hz >= active_band[0])
                    & (result.frequencies_hz <= active_band[1])
                )
                repeatability_p95 = float(np.percentile(
                    np.abs(report.measured_smoothed_db[repeat_mask] - previous_on_current[repeat_mask]), 95
                ))
                if repeatability_p95 <= 1.0:
                    previous_raw_f, previous_raw = previous_raw_payload
                    previous_raw_on_current = np.interp(
                        np.log(result.frequencies_hz), np.log(previous_raw_f), previous_raw
                    )
                    averaged_raw = 0.5 * (result.calibrated_response_db + previous_raw_on_current)
                    report = dsp_calculations.compare_post_eq_response(
                        result.frequencies_hz, averaged_raw,
                        self.eq_solution.frequencies_hz, self.eq_solution.target_db,
                        active_band_hz=active_band,
                        reference_band_hz=measurement_service.reference_band_for_speaker(self.selected_speaker_id),
                    )
                    self.validation_repeatable = True
                else:
                    repeatability_unstable = True
                    self.validation_repeatable = False
            else:
                self.validation_repeatable = bool(report.passed)
            self.validation_repeatability_p95_db = repeatability_p95
            self.validation_report = report
            self.validation_payload = (result.frequencies_hz.copy(), report.measured_smoothed_db.copy())
            self.validation_raw_payload = (result.frequencies_hz.copy(), result.calibrated_response_db.copy())
            history_item = {
                "created_at": datetime.now().astimezone().isoformat(),
                "speaker_id": self.selected_speaker_id,
                "speaker_name": self.selected_speaker_name,
                "wav_file": str(wav_path), "csv_file": str(csv_path),
                "passed": report.passed,
                "repeatability_p95_db": repeatability_p95,
                "repeatable": self.validation_repeatable,
                "bands": [dict(item) for item in report.bands],
                "smoothing": report.smoothing,
            }
            self.validation_iterations.append(history_item)
            speaker_state = self.speaker_workflows.get(self.selected_speaker_id)
            if speaker_state is not None:
                speaker_state.validation_history.append(history_item)
                speaker_state.validation_history = speaker_state.validation_history[-50:]
                self._persist_speaker_workflows()
            try:
                import json
                project_dir = Path(self.project_data["project_dir"])
                manifest_path = project_dir / "awavesq-project.json"
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                validation_history = manifest.setdefault("validation_history", {})
                speaker_history = validation_history.setdefault(self.selected_speaker_id, [])
                speaker_history.append(history_item)
                validation_history[self.selected_speaker_id] = speaker_history[-50:]
                project_service.write_project_manifest(project_dir, manifest)
                self.project_data.update(manifest)
                self.project_data["project_dir"] = str(project_dir)
            except Exception as history_error:
                self.statusBar().showMessage(f"Контроль выполнен, но история не записана: {history_error}")
            details = []
            for band in report.bands:
                lo, hi = band["range_hz"]
                state = "OK" if band["passed"] else "НЕ СООТВЕТСТВУЕТ"
                details.append(
                    f"{lo:.0f}–{hi:.0f} Hz: RMS {band['rms_db']:.2f} dB; "
                    f"P95 {band['p95_abs_db']:.2f} dB / допуск ±{band['tolerance_db']:.1f} dB — {state}"
                )
            repeat_note = (
                f"Повторяемость двух MMM: P95 разницы {repeatability_p95:.2f} dB "
                f"({'допуск ≤1,0 dB соблюдён' if self.validation_repeatable else 'нестабильно — коррекция заблокирована'}).\n"
                if repeatability_p95 is not None else
                ("Первый контроль не прошёл: выполните повторный MMM для проверки повторяемости.\n"
                 if not report.passed else "Контроль пройден; повторный замер не требуется.\n")
            )
            if repeatability_unstable:
                self.validation_status.setText(
                    "Контрольные замеры нестабильны. PEQ не изменён. Проверьте положение микрофона, "
                    "уровень сигнала, DSP-маршрут и повторите MMM.\n" + repeat_note + "\n".join(details)
                )
                self.validation_correct_button.setEnabled(False)
            elif report.passed:
                self.validation_status.setText("✓ Контроль пройден. Независимый MMM соответствует зафиксированной цели.\n" + repeat_note + "\n".join(details))
                self.validation_correct_button.setEnabled(False)
            else:
                self.validation_status.setText("Контроль не пройден. Фильтры не изменены. После подтверждения повторяемости можно пересчитать полный набор PEQ.\n" + repeat_note + "\n".join(details))
                self.validation_correct_button.setEnabled(self.validation_repeatable)
            self.validation_measure_button.setEnabled(True)
            self._refresh_navigation()
        except Exception as exc:
            self.validation_report = None
            self.validation_status.setText(f"Контроль не принят: {exc}")
            self.validation_measure_button.setEnabled(True)
            self.validation_correct_button.setEnabled(False)
            self._refresh_navigation()

    def reoptimize_peq_from_validation(self):
        if (self.validation_report is None or self.validation_report.passed
                or self.validation_payload is None or not self.validation_repeatable):
            return
        try:
            frequencies, _raw_measured = self.validation_payload
            measured = self.validation_report.measured_smoothed_db
            solution = dsp_calculations.reoptimize_from_validation(
                frequencies, measured,
                np.interp(np.log(frequencies), np.log(self.eq_solution.frequencies_hz), self.eq_solution.target_db),
                np.interp(np.log(frequencies), np.log(self.eq_solution.frequencies_hz), self.eq_solution.predicted_db),
                np.interp(np.log(frequencies), np.log(self.crossover_solution.frequencies_hz), self.crossover_solution.predicted_db),
                int(self.rate.currentText()), max_filters=int(self.count.value()),
                min_frequency_hz=self._effective_eq_band(int(self.rate.currentText()))[0],
                max_frequency_hz=self._effective_eq_band(int(self.rate.currentText()))[1],
                max_boost_db=float(self.eq_boost.value()), max_cut_db=float(self.eq_cut.value()),
                reference_band_hz=measurement_service.reference_band_for_speaker(self.selected_speaker_id),
            )
            if not solution.success:
                raise RuntimeError("Оптимизатор не подтвердил сходимость: " + solution.message)
            self.eq_solution = solution
            self.refresh_frequency_plot()
            self.peq.setRowCount(31)
            for row in range(31):
                section = solution.filters[row] if row < len(solution.filters) else None
                values = (str(row + 1), f"{section.frequency_hz:.0f}" if section else "0.0",
                          f"{section.gain_db:.1f}" if section else "0.0",
                          f"{section.q:.2f}" if section else "0.0")
                for col, value in enumerate(values):
                    self.peq.setItem(row, col, QTableWidgetItem(value))
            self.validation_report = None
            self.validation_payload = None
            self.validation_raw_payload = None
            self.validation_repeatable = False
            self.validation_repeatability_p95_db = None
            self.validation_correct_button.setEnabled(False)
            self.validation_status.setText(
                f"PEQ полностью пересчитан по контрольному MMM: {len(solution.filters)} фильтров, "
                f"расчётная RMS {solution.error_rms_db:.2f} dB. Перенесите НОВЫЙ полный набор PEQ в DSP "
                "вместо предыдущего и выполните повторный контрольный MMM."
            )
            self._refresh_navigation()
        except Exception as exc:
            QMessageBox.critical(self, "Не удалось пересчитать PEQ", str(exc))

    def validation_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        title = QLabel("6. Контроль АЧХ после эквализации")
        title.setStyleSheet("font-size:16pt;font-weight:650")
        layout.addWidget(title)
        intro = QLabel(
            "Это независимая физическая проверка, а не повторный расчёт модели. Сначала перенесите "
            "текущий кроссовер и полный набор PEQ в DSP. Выполните новое MMM при тех же громкости, "
            "маршрутизации, положении микрофона и калибровке. Форма целевой кривой фиксирована; абсолютный SPL проверяется отдельно."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.validation_measure_button = QPushButton("Выполнить контрольное MMM")
        self.validation_measure_button.setProperty("role", "primary")
        self.validation_measure_button.clicked.connect(self.start_validation_mmm)
        layout.addWidget(self.validation_measure_button)
        self.validation_status = QLabel("Ожидается независимый контрольный замер после переноса фильтров в DSP.")
        self.validation_status.setWordWrap(True)
        layout.addWidget(self.validation_status)
        self.validation_correct_button = QPushButton("Полностью пересчитать 31 PEQ по контрольному замеру")
        self.validation_correct_button.setEnabled(False)
        self.validation_correct_button.clicked.connect(self.reoptimize_peq_from_validation)
        layout.addWidget(self.validation_correct_button)
        note = QLabel(
            "Анализ формы АЧХ: сглаживание 1/12 октавы; 20–200 Hz ±1,5 dB; 200 Hz–10 kHz ±1 dB; "
            "10–20 kHz ±1,5 dB. Ошибка оценивается по 95-му процентилю, а не по единичному узкому пику. "
            "После первого неудовлетворительного результата требуется повторный MMM: P95 разницы двух замеров "
            "должен быть не выше 1 dB, иначе коррекция блокируется. MMM нормируется по опорной полосе, поэтому "
            "абсолютный SPL и постоянное смещение уровня цели проверяются отдельно. Коррекция заново оптимизирует "
            "весь набор PEQ, а не добавляет фильтры поверх старых."
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        self.addtab("07 Контроль после EQ", page)
