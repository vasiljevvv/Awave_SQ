import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout,
    QLabel, QMainWindow, QMessageBox, QPushButton, QSpinBox, QStatusBar,
    QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from awavesq.audio import capture_input_test, list_input_devices
from awavesq.calibration import load_calibration
from awavesq.mmm import capture_mmm, list_output_devices
from awavesq.rew_export import export_mmm_rew
from awavesq.paths import user_data_dir

DARK = """
QMainWindow,QWidget{background:#151a21;color:#e7edf5;font-family:'Segoe UI'}
QFrame#side{background:#10151b}
QPushButton{background:#27313d;color:#e7edf5;border:1px solid #3a4655;border-radius:7px;padding:8px}
QComboBox,QSpinBox{background:#202a35;color:#e7edf5;padding:6px}
QTableWidget{background:#1b232d}
QHeaderView::section{background:#293543;padding:7px}
"""
LIGHT = """
QMainWindow,QWidget{background:#f3f6fa;color:#202a35;font-family:'Segoe UI'}
QFrame#side{background:#e8edf4}
QPushButton{background:white;color:#253344;border:1px solid #cbd5e1;border-radius:7px;padding:8px}
QComboBox,QSpinBox{background:white;color:#202a35;padding:6px}
QTableWidget{background:white}
QHeaderView::section{background:#e7edf4;padding:7px}
"""


class MmmWorker(QThread):
    result_ready = Signal(object)
    failed = Signal(str)

    def __init__(self, input_device, output_device, sample_rate, record_samples, averaging_samples, level_dbfs, calibration, output_dir):
        super().__init__()
        import threading
        self.cancel_event = threading.Event()
        self.args = (input_device, output_device, sample_rate, record_samples, averaging_samples, level_dbfs,
                     calibration, output_dir, self.cancel_event)

    def run(self):
        try:
            self.result_ready.emit(capture_mmm(*self.args))
        except Exception as exc:
            self.failed.emit(str(exc))


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AwaveSQ — Automotive Audio Tuning")
        self.resize(1120, 740)
        self.dark = True
        self.devices = []
        self.output_devices = []
        self.calibrations = {}
        self.mmm_worker = None
        self.last_mmm_payload = None
        self.last_mmm_context = None
        self.pending_mmm_context = None

        root = QWidget()
        outer = QHBoxLayout(root)
        side = QFrame()
        side.setObjectName("side")
        side.setFixedWidth(205)
        sl = QVBoxLayout(side)
        brand = QLabel("AwaveSQ")
        brand.setStyleSheet("font-size:22pt;font-weight:700")
        sl.addWidget(brand)
        sl.addWidget(QLabel("Automotive audio tuning"))
        theme = QComboBox()
        theme.addItems(["Тёмная тема", "Светлая тема"])
        theme.currentIndexChanged.connect(self.set_theme)
        sl.addWidget(theme)
        sl.addStretch()
        sl.addWidget(QLabel("Alpha 0.7.0-alpha"))
        outer.addWidget(side)

        self.tabs = QTabWidget()
        outer.addWidget(self.tabs, 1)
        self.setCentralWidget(root)
        self.setStatusBar(QStatusBar())
        self.setStyleSheet(DARK)

        self.measure_tab()
        self.mic_tab()
        self.mmm_tab()
        self.eq_tab()
        self.phase_tab()
        self.project_tab()
        self.refresh_devices()

    def addtab(self, title, widget):
        self.tabs.addTab(widget, title)

    def measure_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        title = QLabel("Измерительная система")
        title.setStyleSheet("font-size:18pt;font-weight:600")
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
        self.addtab("Обзор", w)

    def mic_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        title = QLabel("USB-микрофон и калибровка")
        title.setStyleSheet("font-size:18pt;font-weight:600")
        layout.addWidget(title)

        form = QFormLayout()
        self.mic = QComboBox()
        self.mic.currentIndexChanged.connect(self.device_changed)
        self.rate = QComboBox()
        self.rate.addItems(["44100", "48000", "96000", "192000"])
        self.rate.setCurrentText("48000")
        self.channels = QComboBox()
        self.channels.addItems(["1"])
        self.orientation = QComboBox()
        self.orientation.addItems(["0°", "90°"])
        form.addRow("Устройство ввода", self.mic)
        form.addRow("Частота дискретизации", self.rate)
        form.addRow("Входной каналов", self.channels)
        form.addRow("Ориентация калибровки", self.orientation)
        layout.addLayout(form)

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
        self.addtab("Микрофон", w)

    def mmm_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        title = QLabel("MMM — пространственно усреднённая АЧХ")
        title.setStyleSheet("font-size:18pt;font-weight:600")
        layout.addWidget(title)
        layout.addWidget(QLabel(
            "Воспроизводится периодический розовый шум и одновременно записывается "
            "сигнал USB-микрофона. Во время измерения медленно перемещайте микрофон "
            "в зоне головы. Измерение показывает только АЧХ, не фазу и не задержку."
        ))
        form = QFormLayout()
        self.mmm_output = QComboBox()
        self.mmm_record_samples = QSpinBox()
        self.mmm_record_samples.setRange(48000, 28800000)
        self.mmm_record_samples.setSingleStep(48000)
        self.mmm_record_samples.setValue(1440000)
        self.mmm_average_samples = QSpinBox()
        self.mmm_average_samples.setRange(8192, 28800000)
        self.mmm_average_samples.setSingleStep(48000)
        self.mmm_average_samples.setValue(480000)
        self.mmm_average_time = QLabel("10,00 с при 48 kHz")
        self.mmm_average_samples.valueChanged.connect(self.update_mmm_sample_time)
        self.mmm_record_time = QLabel("30,00 с при 48 kHz")
        self.mmm_record_samples.valueChanged.connect(self.update_mmm_sample_time)
        self.rate.currentTextChanged.connect(self.update_mmm_sample_time)
        self.mmm_level = QDoubleSpinBox()
        self.mmm_level.setRange(-40.0, -6.0)
        self.mmm_level.setSingleStep(1.0)
        self.mmm_level.setValue(-20.0)
        self.mmm_level.setSuffix(" dBFS RMS")
        form.addRow("Выходное устройство", self.mmm_output)
        form.addRow("Длина записи (сэмплы)", self.mmm_record_samples)
        form.addRow("Время записи", self.mmm_record_time)
        form.addRow("Временное усреднение (сэмплы)", self.mmm_average_samples)
        form.addRow("Время усреднения", self.mmm_average_time)
        form.addRow("Уровень цифрового сигнала", self.mmm_level)
        layout.addLayout(form)

        buttons = QHBoxLayout()
        self.mmm_start = QPushButton("Начать MMM")
        self.mmm_start.clicked.connect(self.start_mmm)
        self.mmm_stop = QPushButton("Остановить")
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

        self.mmm_status = QLabel(
            "Перед запуском выберите выходное устройство и проверьте, что "
            "громкость системы/усилителя установлена на безопасный уровень."
        )
        self.mmm_status.setWordWrap(True)
        layout.addWidget(self.mmm_status)

        self.mmm_figure = Figure(figsize=(8, 4), tight_layout=True)
        self.mmm_canvas = FigureCanvasQTAgg(self.mmm_figure)
        self.mmm_axes = self.mmm_figure.add_subplot(111)
        self.mmm_axes.set_xscale("log")
        self.mmm_axes.set_xlim(20, 20000)
        self.mmm_axes.set_xlabel("Частота, Hz")
        self.mmm_axes.set_ylabel("Относительный уровень, dB")
        self.mmm_axes.grid(True, which="both", alpha=0.25)
        layout.addWidget(self.mmm_canvas, 1)
        self.addtab("MMM", w)

    def update_mmm_sample_time(self, *_):
        if not hasattr(self, "mmm_record_samples"):
            return
        rate = int(self.rate.currentText())
        seconds = self.mmm_record_samples.value() / rate
        average_seconds = self.mmm_average_samples.value() / rate
        self.mmm_record_time.setText(f"{seconds:.2f} с при {rate} Hz")
        self.mmm_average_time.setText(f"{average_seconds:.2f} с при {rate} Hz")

    def start_mmm(self):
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
            "input_device": device.name,
            "input_host_api": device.host_api,
            "output_device": next((d.name for d in self.output_devices if d.index == int(output_device)), None),
            "output_host_api": next((d.host_api for d in self.output_devices if d.index == int(output_device)), None),
            "measurement_started_at": datetime.now().astimezone().isoformat(),
            "microphone_calibration_orientation": self.orientation.currentText(),
            "microphone_calibration_source": calibration.source if calibration else None,
            "digital_stimulus_level_dbfs_rms": float(self.mmm_level.value()),
            "record_samples": int(self.mmm_record_samples.value()),
            "averaging_samples": int(self.mmm_average_samples.value()),
            "record_duration_seconds": self.mmm_record_samples.value() / int(self.rate.currentText()),
        }
        if self.mmm_average_samples.value() > self.mmm_record_samples.value():
            QMessageBox.warning(self, "Неверные параметры", "Время усреднения не может быть больше длины записи.")
            return
        self.mmm_start.setEnabled(False)
        self.mmm_stop.setEnabled(True)
        for control in (self.mic, self.rate, self.channels, self.orientation, self.mmm_output, self.mmm_record_samples, self.mmm_average_samples):
            control.setEnabled(False)
        self.mmm_status.setText(
            "Измерение выполняется. Медленно перемещайте микрофон в зоне головы; "
            "не меняйте громкость и не переключайте устройства."
        )
        self.mmm_worker = MmmWorker(
            device.index, int(output_device), int(self.rate.currentText()),
            int(self.mmm_record_samples.value()), int(self.mmm_average_samples.value()),
            float(self.mmm_level.value()), calibration, user_data_dir() / "Measurements" / "MMM",
        )
        self.mmm_worker.result_ready.connect(self.on_mmm_result)
        self.mmm_worker.failed.connect(self.on_mmm_failed)
        self.mmm_worker.finished.connect(self.on_mmm_worker_finished)
        self.mmm_worker.start()

    def stop_mmm(self):
        if self.mmm_worker is not None:
            self.mmm_worker.cancel_event.set()
            self.mmm_status.setText("Останавливаю измерение…")

    def on_mmm_result(self, payload):
        result, wav_path, csv_path = payload
        self.last_mmm_payload = payload
        self.last_mmm_context = dict(self.pending_mmm_context or {})
        self.mmm_export.setEnabled(True)
        mask = (result.frequencies_hz >= 20) & (result.frequencies_hz <= 20000)
        self.mmm_axes.clear()
        self.mmm_axes.semilogx(
            result.frequencies_hz[mask], result.normalized_response_db[mask],
            linewidth=1.0,
        )
        self.mmm_axes.set_xlim(20, 20000)
        self.mmm_axes.set_xlabel("Частота, Hz")
        self.mmm_axes.set_ylabel("Относительный уровень, dB")
        self.mmm_axes.set_title("MMM — нормировка по полосе 500–1000 Hz")
        self.mmm_axes.grid(True, which="both", alpha=0.25)
        self.mmm_canvas.draw()
        warnings = "; ".join(result.callback_warnings) if result.callback_warnings else "нет"
        calibration_used = self.mmm_calibration_used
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
            "Кривая относительная, нормирована по 500–1000 Hz; абсолютный SPL не измеряется.\n"
            f"WAV: {wav_path}\nCSV: {csv_path}"
        )

    def export_last_mmm(self):
        if self.last_mmm_payload is None:
            QMessageBox.information(self, "Нет измерения", "Сначала выполните MMM.")
            return
        result, _wav_path, _csv_path = self.last_mmm_payload
        default_name = f"AwaveSQ_MMM_REW_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
        destination, _ = QFileDialog.getSaveFileName(
            self, "Экспорт измерения для REW",
            str(user_data_dir() / "Measurements" / "MMM" / default_name),
            "Архив REW comparison (*.zip)",
        )
        if not destination:
            return
        if not destination.lower().endswith(".zip"):
            destination += ".zip"
        metadata = dict(self.last_mmm_context or {})
        calibration_source = metadata.get("microphone_calibration_source")
        try:
            path = export_mmm_rew(result, destination, metadata, calibration_source)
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

    def on_mmm_worker_finished(self):
        worker = self.sender()
        if worker is self.mmm_worker:
            self.mmm_worker = None
        self.mmm_start.setEnabled(True)
        self.mmm_stop.setEnabled(False)
        for control in (self.mic, self.rate, self.channels, self.orientation, self.mmm_output, self.mmm_record_samples, self.mmm_average_samples):
            control.setEnabled(True)
        if worker is not None:
            worker.deleteLater()

    def eq_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        form = QFormLayout()
        self.count = QSpinBox()
        self.count.setRange(1, 31)
        self.count.setValue(31)
        self.low = QSpinBox()
        self.low.setRange(10, 20000)
        self.low.setValue(400)
        self.high = QSpinBox()
        self.high.setRange(100, 30000)
        self.high.setValue(20000)
        form.addRow("Количество PEQ", self.count)
        form.addRow("Нижняя частота, Hz", self.low)
        form.addRow("Верхняя частота, Hz", self.high)
        layout.addLayout(form)
        layout.addWidget(QLabel(
            "Интерфейс 31 PEQ сохранён. Расчёт AutoEQ ещё не подключён; "
            "параметры на этой вкладке не являются рассчитанными фильтрами."
        ))
        self.addtab("AutoEQ", w)

        p = QWidget()
        pl = QVBoxLayout(p)
        self.peq = QTableWidget(31, 4)
        self.peq.setHorizontalHeaderLabels(["№", "Frequency (Hz)", "Gain (dB)", "Q"])
        for r in range(31):
            self.peq.setItem(r, 0, QTableWidgetItem(str(r + 1)))
            for c in range(1, 4):
                self.peq.setItem(r, c, QTableWidgetItem("0"))
        pl.addWidget(self.peq)
        self.addtab("PEQ", p)

    def phase_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.addWidget(QLabel("Фаза и временное сведение"))
        layout.addWidget(QLabel(
            "Планируемый режим Sweep. Штатный акустический референс — "
            "правый CDT ES-02A. Измерительный движок ещё не реализован."
        ))
        self.addtab("Фаза", w)

    def project_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.addWidget(QLabel("Проект и экспорт"))
        layout.addWidget(QLabel(
            "Сохранение измерительных сессий, отчёты и экспорт Awave A10D "
            "будут добавлены на следующих этапах."
        ))
        self.addtab("Проект", w)

    def refresh_devices(self):
        try:
            self.devices = list_input_devices()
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
            self.output_devices = list_output_devices()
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
            self.statusBar().showMessage(
                f"Обнаружено входных устройств: {len(self.devices)}"
            )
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
            self.statusBar().showMessage("Запись входного сигнала, 3 секунды…")
            QApplication.processEvents()
            output_dir = user_data_dir() / "Diagnostics"
            output_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output = output_dir / f"input_test_{stamp}.wav"
            report = capture_input_test(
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

    def set_theme(self, index):
        self.dark = index == 0
        self.setStyleSheet(DARK if self.dark else LIGHT)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setOrganizationName("AwaveSQ")
    app.setApplicationName("AwaveSQ")
    win = Window()
    win.show()
    sys.exit(app.exec())
