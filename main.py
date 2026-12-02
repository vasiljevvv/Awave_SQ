import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout,
    QLabel, QMainWindow, QMessageBox, QPushButton, QSpinBox, QStatusBar,
    QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from awavesq.audio import capture_input_test, list_input_devices
from awavesq.calibration import load_calibration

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


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AwaveSQ — Automotive Audio Tuning")
        self.resize(1120, 740)
        self.dark = True
        self.devices = []
        self.calibrations = {}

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
        sl.addWidget(QLabel("Beta 0.6.0-alpha"))
        outer.addWidget(side)

        self.tabs = QTabWidget()
        outer.addWidget(self.tabs, 1)
        self.setCentralWidget(root)
        self.setStatusBar(QStatusBar())
        self.setStyleSheet(DARK)

        self.measure_tab()
        self.mic_tab()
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
            root = QStandardPaths.writableLocation(
                QStandardPaths.StandardLocation.AppLocalDataLocation
            )
            # QStandardPaths can return an empty string when application metadata
            # is unavailable in a frozen Windows build. Always use a real,
            # writable per-user directory and create it before recording.
            if not root:
                import os
                local_app_data = os.environ.get("LOCALAPPDATA")
                root = str(Path(local_app_data) / "AwaveSQ") if local_app_data else str(
                    Path.home() / "AppData" / "Local" / "AwaveSQ"
                )
            output_dir = Path(root) / "Diagnostics"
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
