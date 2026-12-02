import sys
import numpy as np
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QMainWindow, QMessageBox, QInputDialog, QPushButton, QSpinBox, QStatusBar,
    QScrollArea, QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from awavesq.audio import capture_input_test, list_input_devices
from awavesq.autoeq import effective_eq_band, optimize_peq
from awavesq.curves import interpolate_response, load_frequency_response
from awavesq.filters import CrossoverSolution, acoustic_crossover_target, synthesize_acoustic_crossover, synthesize_acoustic_bandpass, auto_select_acoustic_crossover
from awavesq.calibration import load_calibration
from awavesq.mmm import capture_mmm, list_output_devices, reference_band_for_speaker
from awavesq.rew_export import export_mmm_rew
from awavesq.paths import user_data_dir
from awavesq.projects import add_measurement, create_project, get_current_project, load_project, safe_folder_name, write_project_manifest
from awavesq.car_map import CarSpeakerMap
from awavesq.speaker_workflow import SpeakerWorkflowState, default_crossover_settings
from awavesq.level_matching import calculate_level_match
from awavesq.validation import compare_post_eq_response, reoptimize_from_validation

DARK = """
QMainWindow,QWidget{background:#151a21;color:#e7edf5;font-family:'Segoe UI';font-size:9pt}
QFrame#side{background:#10151b}
QPushButton{background:#293746;color:#f4f7fb;border:1px solid #506174;border-radius:6px;padding:6px 9px;font-weight:600;min-height:18px}
QPushButton:hover{background:#35485c;border-color:#7890a8}
QPushButton:pressed{background:#101820;border:2px solid #68a8e8;padding-top:10px;padding-bottom:8px}
QPushButton:focus{border:2px solid #68a8e8}
QPushButton:disabled{background:#20262e;color:#75808d;border:1px solid #303944}
QPushButton[role="primary"]{background:#1769aa;border:1px solid #328bd0;color:white}
QPushButton[role="primary"]:hover{background:#2180c8}
QPushButton[role="primary"]:pressed{background:#0d4778;border:2px solid #8ccaff}
QPushButton[role="danger"]{background:#71363a;border:1px solid #a34d54}
QPushButton[role="danger"]:pressed{background:#482126}
QComboBox,QSpinBox,QDoubleSpinBox,QLineEdit{background:#202a35;color:#e7edf5;padding:5px;min-height:22px;border:1px solid #3a4655;border-radius:5px}
QTableWidget{background:#1b232d;gridline-color:#354252}
QPushButton[nav="true"]{text-align:left;background:#1a2531;border:1px solid #344556;padding:8px 9px;min-height:24px;color:#c7d4e0}
QPushButton[nav="true"]:checked{background:#123d5e;border:1px solid #36a9e8;color:#ffffff}
QPushButton[nav="true"]:disabled{background:#171e27;color:#647384;border-color:#27313d}
QTabWidget::pane{border:1px solid #2b3a49;border-radius:8px;background:#151d27}
QScrollArea{border:0;background:transparent}
QHeaderView::section{background:#293543;padding:7px}
QGroupBox{border:1px solid #3a4655;border-radius:8px;margin-top:12px;padding:10px;font-weight:600}
QGroupBox::title{subcontrol-origin:margin;left:10px;padding:0 5px}
"""
LIGHT = """
QMainWindow,QWidget{background:#f3f6fa;color:#202a35;font-family:'Segoe UI';font-size:9pt}
QFrame#side{background:#e8edf4}
QPushButton{background:#ffffff;color:#253344;border:1px solid #b8c5d4;border-radius:6px;padding:6px 9px;font-weight:600;min-height:18px}
QPushButton:hover{background:#eaf3fc;border-color:#6b9bc8}
QPushButton:pressed{background:#c9def2;border:2px solid #2878bd;padding-top:10px;padding-bottom:8px}
QPushButton:focus{border:2px solid #2878bd}
QPushButton:disabled{background:#edf0f3;color:#9aa5b1;border:1px solid #d6dde5}
QPushButton[role="primary"]{background:#1769aa;border:1px solid #1769aa;color:white}
QPushButton[role="primary"]:hover{background:#2180c8}
QPushButton[role="primary"]:pressed{background:#0d4778;border:2px solid #7ab9ef}
QPushButton[role="danger"]{background:#a94349;border:1px solid #8f343a;color:white}
QPushButton[role="danger"]:pressed{background:#76262c}
QComboBox,QSpinBox,QDoubleSpinBox,QLineEdit{background:white;color:#202a35;padding:5px;min-height:22px;border:1px solid #cbd5e1;border-radius:5px}
QTableWidget{background:white}
QPushButton[nav="true"]{text-align:left;background:#ffffff;border:1px solid #cbd5e1;padding:8px 9px;min-height:24px;color:#334155}
QPushButton[nav="true"]:checked{background:#dceeff;border:1px solid #2d83c7;color:#154e7b}
QPushButton[nav="true"]:disabled{background:#edf0f3;color:#9aa5b1;border-color:#d6dde5}
QTabWidget::pane{border:1px solid #cbd5e1;border-radius:8px;background:#f3f6fa}
QScrollArea{border:0;background:transparent}
QHeaderView::section{background:#e7edf4;padding:7px}
QGroupBox{border:1px solid #cbd5e1;border-radius:8px;margin-top:12px;padding:10px;font-weight:600}
QGroupBox::title{subcontrol-origin:margin;left:10px;padding:0 5px}
"""


def configure_frequency_plot(canvas, axes, readout):
    """Apply the Awave-style plot and an interactive frequency/level cursor."""
    old_cid = getattr(canvas, "_frequency_cursor_cid", None)
    if old_cid is not None:
        canvas.mpl_disconnect(old_cid)

    axes.set_facecolor("#ffffff")
    axes.figure.set_facecolor("#f1f3f6")
    axes.tick_params(axis="both", colors="#465363", labelsize=9)
    for spine in axes.spines.values():
        spine.set_color("#aeb9c5")
        spine.set_linewidth(0.8)
    axes.grid(True, which="major", color="#cbd3dc", linewidth=0.75, alpha=0.8)
    axes.grid(True, which="minor", color="#e3e8ed", linewidth=0.45, alpha=0.9)
    axes.set_axisbelow(True)
    axes.xaxis.label.set_color("#344252")
    axes.yaxis.label.set_color("#344252")
    axes.title.set_color("#263545")

    vertical = axes.axvline(20, color="#68798b", linewidth=0.8, linestyle="--", alpha=0.9, visible=False)
    horizontal = axes.axhline(0, color="#68798b", linewidth=0.8, linestyle="--", alpha=0.9, visible=False)
    marker, = axes.plot([], [], marker="o", markersize=5, markerfacecolor="#ffffff",
                        markeredgecolor="#1769aa", markeredgewidth=1.5, linestyle="None",
                        zorder=20, visible=False)

    def on_move(event):
        if event.inaxes is not axes or event.xdata is None or event.ydata is None:
            vertical.set_visible(False)
            horizontal.set_visible(False)
            marker.set_visible(False)
            readout.setText("Курсор: наведите на график")
            canvas.draw_idle()
            return
        frequency = float(event.xdata)
        level = float(event.ydata)
        if frequency <= 0 or not np.isfinite(frequency) or not np.isfinite(level):
            return
        vertical.set_xdata([frequency, frequency])
        horizontal.set_ydata([level, level])
        vertical.set_visible(True)
        horizontal.set_visible(True)

        trace_values = []
        nearest = None
        nearest_distance = float("inf")
        for line in axes.lines:
            if line in (vertical, horizontal, marker) or not line.get_visible():
                continue
            label = line.get_label()
            if not label or label.startswith("_"):
                continue
            x = np.asarray(line.get_xdata(), dtype=float)
            y = np.asarray(line.get_ydata(), dtype=float)
            valid = np.isfinite(x) & np.isfinite(y) & (x > 0)
            x, y = x[valid], y[valid]
            if x.size < 2 or frequency < np.min(x) or frequency > np.max(x):
                continue
            order = np.argsort(x)
            x, y = x[order], y[order]
            value = float(np.interp(np.log10(frequency), np.log10(x), y))
            trace_values.append(f"{label}: {value:+.2f} dB")
            idx = int(np.argmin(np.abs(np.log10(x) - np.log10(frequency))))
            distance = abs(float(y[idx]) - level)
            if distance < nearest_distance:
                nearest_distance = distance
                nearest = (frequency, value)

        if nearest is not None:
            marker.set_data([nearest[0]], [nearest[1]])
            marker.set_visible(True)
        else:
            marker.set_visible(False)

        freq_text = f"{frequency:.1f} Hz" if frequency < 1000 else f"{frequency / 1000:.3f} kHz"
        details = " | ".join(trace_values[:4])
        readout.setText(
            f"Курсор: {freq_text}    Уровень: {level:+.2f} dB"
            + (f"    │    {details}" if details else "")
        )
        canvas.draw_idle()

    canvas._frequency_cursor_cid = canvas.mpl_connect("motion_notify_event", on_move)
    readout.setText("Курсор: наведите на график")


class MmmWorker(QThread):
    result_ready = Signal(object)
    failed = Signal(str)

    def __init__(self, input_device, output_device, sample_rate, record_samples, averages_count, level_dbfs, calibration, output_dir, normalization_band_hz):
        super().__init__()
        import threading
        self.cancel_event = threading.Event()
        self.args = (input_device, output_device, sample_rate, record_samples, averages_count, level_dbfs,
                     calibration, output_dir, self.cancel_event, normalization_band_hz)

    def run(self):
        try:
            self.result_ready.emit(capture_mmm(*self.args))
        except Exception as exc:
            self.failed.emit(str(exc))


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AwaveSQ — настройка автомобильной аудиосистемы")
        self.resize(1180, 760)
        # ThinkPad T14 and high-DPI Windows layouts: permit a smaller logical
        # work area; each workflow page already scrolls vertically.
        self.setMinimumSize(760, 520)
        self.dark = True
        self.devices = []
        self.output_devices = []
        self.calibrations = {}
        self.mmm_worker = None
        self.last_mmm_payload = None
        self.last_mmm_context = None
        self.pending_mmm_context = None
        self.validation_report = None
        self.validation_payload = None
        self.validation_raw_payload = None
        self.validation_iterations = []
        self.eq_measurement = None
        self.eq_target = None
        self.eq_solution = None
        self.crossover_solution = None
        self.target_level_confirmed = False
        self.recommended_target_level = None
        self.project_data = get_current_project()
        self.selected_speaker_id = None
        self.selected_speaker_name = ""
        self.speaker_workflows = {}
        self.level_alignment_applied = False
        self.nav_buttons = []
        self.capture_lock_active = False
        self.validation_report = None
        self.validation_payload = None
        self.validation_iterations = []
        self.validation_requested = False
        self.validation_repeat_requested = False
        self.validation_repeatable = False
        self.validation_repeatability_p95_db = None

        root = QWidget()
        outer = QHBoxLayout(root)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(8)
        side = QFrame()
        side.setObjectName("side")
        side.setMinimumWidth(175)
        side.setMaximumWidth(205)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(12, 14, 12, 12)
        sl.setSpacing(6)
        brand = QLabel("AwaveSQ")
        brand.setStyleSheet("font-size:21pt;font-weight:750;color:#55caff")
        sl.addWidget(brand)
        sl.addWidget(QLabel("CAR AUDIO WORKSPACE"))
        theme = QComboBox()
        theme.addItems(["Тёмная тема", "Светлая тема"])
        theme.setCurrentIndex(0)
        theme.currentIndexChanged.connect(self.set_theme)
        sl.addWidget(theme)
        self.nav_layout = QVBoxLayout()
        self.nav_layout.setContentsMargins(0, 12, 0, 8)
        self.nav_layout.setSpacing(5)
        sl.addLayout(self.nav_layout)
        sl.addStretch(1)
        self.project_brief = QLabel("Проект не выбран")
        self.project_brief.setWordWrap(True)
        self.project_brief.setStyleSheet("color:#9eafc0;padding:6px;border-top:1px solid #354354")
        sl.addWidget(self.project_brief)
        sl.addWidget(QLabel("AwaveSQ 0.9.2-alpha"))
        side_scroll = QScrollArea()
        side_scroll.setWidgetResizable(True)
        side_scroll.setFrameShape(QFrame.Shape.NoFrame)
        side_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        side_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        side_scroll.setFixedWidth(205)
        side_scroll.setWidget(side)
        outer.addWidget(side_scroll)

        self.tabs = QTabWidget()
        self.tabs.tabBar().hide()
        self.tabs.setDocumentMode(True)
        self.tabs.currentChanged.connect(self._sync_navigation_selection)
        outer.addWidget(self.tabs, 1)
        self.setCentralWidget(root)
        self.setStatusBar(QStatusBar())
        self.setStyleSheet(DARK)

        self.project_tab()
        self.vehicle_tab()
        self.mic_tab()
        self.mmm_tab()
        self.eq_tab()
        self.validation_tab()
        self.level_alignment_tab()
        self.phase_tab()
        self._build_navigation()
        self.refresh_devices()
        self._refresh_navigation()

        # Fit the initial window to the usable desktop area after Qt has
        # applied Windows display scaling (100/125/150/175%).
        screen = self.screen() or QApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            width = min(1180, max(760, int(available.width() * 0.92)))
            height = min(760, max(520, int(available.height() * 0.90)))
            width = min(width, available.width())
            height = min(height, available.height())
            self.setMinimumSize(min(760, available.width()), min(520, available.height()))
            self.resize(width, height)
            self.move(
                available.x() + max(0, (available.width() - width) // 2),
                available.y() + max(0, (available.height() - height) // 2),
            )

    def addtab(self, title, widget):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setWidget(widget)
        self.tabs.addTab(scroll, title)

    def _build_navigation(self):
        items = [
            ("01", "Проект", 0),
            ("02", "Автомобиль и динамики", 1),
            ("03", "Микрофон", 2),
            ("04", "Измерение (MMM / REW)", 3),
            ("05", "Цель, кроссовер и AutoEQ", 4),
            ("06", "Контроль после AutoEQ", 5),
            ("07", "Выравнивание уровня", 6),
            ("08", "Sweep / временная опора", 7),
        ]
        for number, label, page_index in items:
            button = QPushButton(f"{number}   {label}")
            button.setCheckable(True)
            button.setMinimumHeight(39)
            button.setProperty("nav", "true")
            button.clicked.connect(
                lambda checked=False, idx=page_index: self._navigate_to(idx)
            )
            self.nav_layout.addWidget(button)
            self.nav_buttons.append((page_index, button, number, label))
        self._refresh_navigation()

    def _can_enter_stage(self, index):
        if index == 0:
            return True, ""
        if not self.project_data:
            return False, "Сначала создайте или откройте проект."
        if index == 1:
            return True, ""
        if not self.selected_speaker_id:
            return False, "Сначала выберите динамик на схеме автомобиля."
        if index == 2:
            return True, ""
        if index == 3:
            return True, ""
        if index == 4:
            if self.eq_measurement is None:
                return False, "Сначала выполните MMM или импортируйте REW-файл на предыдущем этапе."
            return True, ""
        if index == 5:
            if self.eq_solution is None:
                return False, "Сначала выполните AutoEQ для выбранного динамика."
            return True, ""
        if index == 6:
            if self.eq_solution is None or self.validation_report is None or not self.validation_report.passed or not self.validation_repeatable:
                return False, "Сначала подтвердите соответствие АЧХ и повторяемость контрольных MMM-измерений."
            return True, ""
        if index == 7:
            if self.eq_solution is None:
                return False, "Сначала завершите AutoEQ."
            return True, ""
        return False, "Этот этап пока недоступен."

    def _refresh_navigation(self):
        if not getattr(self, "nav_buttons", None):
            return
        completed = {
            0: bool(self.project_data),
            1: bool(self.selected_speaker_id),
            2: self.mic.currentData() is not None if hasattr(self, "mic") else False,
            3: bool(self.eq_measurement),
            4: bool(self.target_level_confirmed and self.crossover_solution is not None and self.eq_solution is not None),
            5: bool(self.validation_report is not None and self.validation_report.passed and self.validation_repeatable),
            6: bool(self.eq_solution is not None and getattr(self, 'level_alignment_applied', False)),
            7: False,
        }
        for index, button, number, label in self.nav_buttons:
            allowed, reason = self._can_enter_stage(index)
            if self.capture_lock_active and index in (0, 1):
                allowed, reason = False, "MMM выполняется: смена проекта и динамика временно заблокирована."
            button.setEnabled(allowed)
            button.setText(f"{number}   {label}" + ("   ✓" if completed.get(index) else ""))
            button.setToolTip("Этап выполнен." if completed.get(index) else (reason or "Открыть раздел"))
            button.setChecked(self.tabs.currentIndex() == index)
        current = self.tabs.currentIndex()
        allowed, _ = self._can_enter_stage(current)
        if current > 0 and not allowed:
            for index in range(current - 1, -1, -1):
                if self._can_enter_stage(index)[0]:
                    self.tabs.setCurrentIndex(index)
                    break

    def _set_capture_lock(self, locked):
        self.capture_lock_active = bool(locked)
        if hasattr(self, "car_speaker_map"):
            self.car_speaker_map.setEnabled(not locked)
        self._refresh_navigation()

    def _sync_navigation_selection(self, index):
        for page_index, button, _number, _label in self.nav_buttons:
            button.setChecked(page_index == index)

    def _navigate_to(self, index):
        allowed, reason = self._can_enter_stage(index)
        if not allowed:
            self.statusBar().showMessage(reason)
            return
        self.tabs.setCurrentIndex(index)
        self._sync_navigation_selection(index)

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
        if state.target:
            self.eq_target = (
                np.asarray(state.target["frequencies_hz"], dtype=float),
                np.asarray(state.target["response_db"], dtype=float),
                str(state.target.get("source_name", "Сохранённая цель")),
            )
        else:
            self.eq_target = None
        # Derived filters are deliberately invalidated and must be recalculated
        # from this speaker's own measurement and target.
        self.crossover_solution = None
        self.eq_solution = None
        self.target_level_confirmed = False
        self.recommended_target_level = None
        self.level_alignment_applied = False
        if hasattr(self, "level_alignment_measured_spl"):
            self.level_alignment_measured_spl.clear()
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
            if hasattr(self, "mmm_axes"):
                self.mmm_axes.clear()
                self.mmm_canvas.draw_idle()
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
        self.level_alignment_applied = False
        if hasattr(self, "level_alignment_apply_button"):
            state_for_level = self.speaker_workflows.get(speaker_id)
            self.level_alignment_apply_button.setEnabled(False)
            if state_for_level is not None:
                self.level_alignment_gain.setValue(float(state_for_level.level_trim_db))
                self.level_alignment_status.setText(
                    f"Сохранённая поправка этого динамика: {state_for_level.level_trim_db:+.1f} dB. "
                    "Проверьте её после загрузки соответствующих измерений."
                )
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
        warning.setStyleSheet("padding:7px;border:1px solid #c58b35;border-radius:6px")
        layout.addWidget(warning)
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

        self.mmm_figure = Figure(figsize=(8, 4), tight_layout=True)
        self.mmm_canvas = FigureCanvasQTAgg(self.mmm_figure)
        self.mmm_axes = self.mmm_figure.add_subplot(111)
        self.mmm_axes.set_xscale("log")
        self.mmm_axes.set_xlim(20, 20000)
        self.mmm_axes.set_xlabel("Частота, Hz")
        self.mmm_axes.set_ylabel("Относительный уровень, dB")
        self.mmm_readout = QLabel("Курсор: наведите на график")
        self.mmm_readout.setStyleSheet("padding:6px 9px;background:#e8eef5;color:#263545;border:1px solid #c5d0dc;border-radius:4px;font-family:Consolas")
        layout.addWidget(self.mmm_readout)
        configure_frequency_plot(self.mmm_canvas, self.mmm_axes, self.mmm_readout)
        self.mmm_canvas.setMinimumHeight(300)
        layout.addWidget(self.mmm_canvas, 1)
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
            "driver_type": self.mmm_driver_type.currentText().strip(),
            "project_name": self.project_data.get("project_name"),
            "project_dir": self.project_data.get("project_dir"),
            "averages_count": int(self.mmm_averages.value()),
            "fft_length": 65536,
            "window": "Rectangular",
            "overlap_percent": 93.75,
            "rta_smoothing": "1/48 octave display",
            "normalization_band_hz": list(reference_band_for_speaker(self.selected_speaker_id)),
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
        self.mmm_axes.clear()
        self.mmm_canvas.draw_idle()
        self.mmm_start.setEnabled(False)
        self.mmm_start.setText("MMM выполняется…")
        self.mmm_stop.setEnabled(True)
        for control in (self.mic, self.rate, self.channels, self.orientation, self.mmm_output, self.mmm_record_samples, self.mmm_averages, self.mmm_driver_type, self.rew_import_button):
            control.setEnabled(False)
        self.mmm_status.setText(
            "Измерение выполняется. Медленно перемещайте микрофон в зоне головы; "
            "не меняйте громкость и не переключайте устройства."
        )
        driver_folder = safe_folder_name(self.mmm_driver_type.currentText().strip()).replace(" ", "_")
        measurement_dir = Path(self.project_data["project_dir"]) / "Measurements" / "MMM" / driver_folder
        measurement_dir.mkdir(parents=True, exist_ok=True)
        self.mmm_worker = MmmWorker(
            device.index, int(output_device), int(self.rate.currentText()),
            int(self.mmm_record_samples.value()), int(self.mmm_averages.value()),
            float(self.mmm_level.value()), calibration, measurement_dir,
            reference_band_for_speaker(self.selected_speaker_id),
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
        if validation_mode:
            self._process_validation_result(result, wav_path, csv_path)
        else:
            self.eq_measurement = (
                result.frequencies_hz.copy(), result.calibrated_response_db.copy(), f"MMM — {driver_name}"
            )
            self._save_current_speaker_state()
            self._invalidate_eq_stages("Получено новое измерение MMM")
            if hasattr(self, "eq_source_status"):
                self.eq_source_status.setText(f"Источник АЧХ: MMM — {driver_name}")
            if hasattr(self, "crossover_source_status"):
                self.crossover_source_status.setText(f"Источник АЧХ: MMM — {driver_name}")
        try:
            measurement_project = self.last_mmm_context.get("project_dir") or self.project_data["project_dir"]
            add_measurement(measurement_project, {
                "mode": "MMM_VALIDATION" if validation_mode else "MMM", "created_at": self.last_mmm_context.get("measurement_started_at"),
                "driver": self.last_mmm_context.get("driver_type"),
                "wav_file": str(wav_path), "csv_file": str(csv_path),
                "sample_rate_hz": int(result.sample_rate), "averages": int(result.segments_averaged),
                "microphone_calibration": self.last_mmm_context.get("microphone_calibration_source"),
            })
            self.refresh_project_display()
        except Exception as exc:
            self.statusBar().showMessage(f"Измерение сохранено, но журнал проекта не обновлён: {exc}")
        self.mmm_export.setEnabled(True)
        self._refresh_navigation()
        mask = (result.frequencies_hz >= 20) & (result.frequencies_hz <= 20000)
        self.mmm_axes.clear()
        configure_frequency_plot(self.mmm_canvas, self.mmm_axes, self.mmm_readout)
        self.mmm_axes.semilogx(
            result.frequencies_hz[mask], result.normalized_response_db[mask],
            linewidth=1.2, label="Измеренная АЧХ MMM",
        )
        self.mmm_axes.legend(loc="best")
        self.mmm_axes.set_xlim(20, 20000)
        self.mmm_axes.set_xlabel("Частота, Hz")
        self.mmm_axes.set_ylabel("Относительный уровень, dB")
        self.mmm_axes.set_title(
            f"MMM — нормировка по рабочей полосе "
            f"{result.normalization_band_hz[0]:.0f}–{result.normalization_band_hz[1]:.0f} Hz"
        )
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
            str(Path((self.last_mmm_context or {}).get("project_dir") or self.project_data["project_dir"]) / "Exports" / default_name),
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
        for control in (self.mic, self.rate, self.channels, self.orientation, self.mmm_output, self.mmm_record_samples, self.mmm_averages, self.mmm_driver_type, self.rew_import_button):
            control.setEnabled(True)
        if worker is not None:
            worker.deleteLater()

    def eq_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        title = QLabel("1. Измерение и целевая кривая")
        title.setStyleSheet("font-size:14pt;font-weight:600")
        layout.addWidget(title)
        layout.addWidget(QLabel(
            "Измерение уже выбрано на предыдущем этапе. Теперь выберите целевую кривую, "
            "подтвердите её уровень и настройте акустический кроссовер. AutoEQ доступен после расчёта кроссовера."
        ))
        source_row = QHBoxLayout()
        load_target = QPushButton("Загрузить целевую кривую")
        load_target.clicked.connect(self.load_eq_target)
        flat_target = QPushButton("Цель: 0 дБ")
        flat_target.clicked.connect(self.clear_eq_target)
        source_row.addWidget(load_target)
        source_row.addWidget(flat_target)
        layout.addLayout(source_row)
        self.eq_source_status = QLabel("Источник АЧХ: ещё не выбран. Можно использовать результат MMM.")
        self.eq_source_status.setWordWrap(True)
        layout.addWidget(self.eq_source_status)
        self.eq_target_status = QLabel("Цель: ровная характеристика 0 дБ.")
        layout.addWidget(self.eq_target_status)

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
        self.eq_cut.setValue(12.0)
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
        self.eq_figure = Figure(figsize=(8, 2.5), tight_layout=True)
        self.eq_canvas = FigureCanvasQTAgg(self.eq_figure)
        self.eq_axes = self.eq_figure.add_subplot(111)
        self.eq_axes.set_xscale("log")
        self.eq_axes.set_xlim(20, 20000)
        self.eq_axes.set_xlabel("Частота, Hz")
        self.eq_axes.set_ylabel("Уровень, dB")
        self.eq_readout = QLabel("Курсор: наведите на график")
        self.eq_readout.setStyleSheet("padding:6px 9px;background:#e8eef5;color:#263545;border:1px solid #c5d0dc;border-radius:4px;font-family:Consolas")
        layout.addWidget(self.eq_readout)
        configure_frequency_plot(self.eq_canvas, self.eq_axes, self.eq_readout)
        self.eq_canvas.setMinimumHeight(235)
        layout.addWidget(self.eq_canvas, 1)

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
        self.cross_figure = Figure(figsize=(8, 2.5), tight_layout=True)
        self.cross_canvas = FigureCanvasQTAgg(self.cross_figure)
        self.cross_axes = self.cross_figure.add_subplot(111)
        self.cross_axes.set_xscale("log")
        self.cross_axes.set_xlim(20, 20000)
        self.cross_axes.set_xlabel("Частота, Hz")
        self.cross_axes.set_ylabel("Уровень, dB")
        self.cross_readout = QLabel("Курсор: наведите на график")
        self.cross_readout.setStyleSheet("padding:6px 9px;background:#e8eef5;color:#263545;border:1px solid #c5d0dc;border-radius:4px;font-family:Consolas")
        cl.addWidget(self.cross_readout)
        configure_frequency_plot(self.cross_canvas, self.cross_axes, self.cross_readout)
        self.cross_canvas.setMinimumHeight(235)
        cl.addWidget(self.cross_canvas, 1)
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
        self.peq = QTableWidget(31, 4)
        self.peq.setMaximumHeight(300)
        self.peq.setHorizontalHeaderLabels(["№", "Frequency (Hz)", "Gain (dB)", "Q"])
        for row in range(31):
            self.peq.setItem(row, 0, QTableWidgetItem(str(row + 1)))
            for col in range(1, 4):
                self.peq.setItem(row, col, QTableWidgetItem("0"))
        pl.addWidget(self.peq)
        self.addtab("06 AutoEQ и PEQ", p)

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

    def load_eq_target(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Загрузить целевую кривую", "",
            "Целевые характеристики (*.frd *.txt *.csv);;Все файлы (*.*)"
        )
        if not path:
            return
        try:
            frequencies, response = load_frequency_response(path)
            self.eq_target = (frequencies, response, Path(path).name)
            self._save_current_speaker_state()
            self._invalidate_eq_stages("Целевая кривая изменена")
            self.eq_target_status.setText(f"Цель: {Path(path).name}. Нормировка формы будет выполнена в рабочей полосе динамика.")
            self._preview_eq_plot()
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка загрузки целевой кривой", str(exc))

    def clear_eq_target(self):
        self.eq_target = None
        self._save_current_speaker_state()
        self._invalidate_eq_stages("Выбрана ровная целевая кривая")
        self.eq_target_status.setText("Цель: ровная характеристика.")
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
        self.crossover_solution = None
        self.eq_solution = None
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
        self._refresh_navigation()

    def recommend_target_level(self):
        try:
            frequencies, measured, target_shape, sample_rate, _ = self._eq_data()
            low_hz, high_hz = self._effective_eq_band(sample_rate)
            band = (frequencies >= low_hz) & (frequencies <= high_hz)
            if np.count_nonzero(band) < 8:
                raise ValueError("Недостаточно измерительных точек в диапазоне AutoEQ.")
            # Select target level from the measured response and user target
            # only. Crossover roll-off is a frequency-dependent filter shape,
            # not a reason to raise/lower the confirmed passband target level.
            required = measured[band] - target_shape[band]
            lower = float(np.max(required - float(self.eq_cut.value())))
            upper = float(np.min(required + float(self.eq_boost.value())))
            if lower <= upper:
                level = 0.5 * (lower + upper)
                note = "уровень помещает требуемую коррекцию в заданные пределы Gain"
            else:
                level = float(np.median(required))
                note = "компромиссный уровень: ограничения Gain не позволяют охватить весь диапазон"
            self.recommended_target_level = level
            self.target_level_db.setValue(level)
            self.target_level_status.setText(
                f"Рекомендуемый уровень: {level:.1f} dB; {note}. "
                "Проверьте график и подтвердите уровень либо измените его вручную."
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
        """Show raw measured response and the target before crossover design."""
        if self.eq_measurement is None or not hasattr(self, "target_level_db"):
            return
        try:
            frequencies, measured, target_shape, sample_rate, _source_name = self._eq_data()
            if self.target_level_mode.currentData() == "manual":
                level = float(self.target_level_db.value())
            elif self.recommended_target_level is not None:
                level = float(self.recommended_target_level)
            else:
                level = 0.0
            target = target_shape + level
            mask = (frequencies >= 20) & (frequencies <= min(20000, sample_rate / 2))
            self.eq_axes.clear()
            configure_frequency_plot(self.eq_canvas, self.eq_axes, self.eq_readout)
            self.eq_axes.semilogx(frequencies[mask], measured[mask], label="Исходное измерение")
            self.eq_axes.semilogx(frequencies[mask], target[mask], label="Целевая кривая (зафиксированный уровень)")
            self.eq_axes.set_xlim(20, min(20000, sample_rate / 2))
            self.eq_axes.set_xlabel("Частота, Hz")
            self.eq_axes.set_ylabel("Уровень, dB")
            self.eq_axes.grid(True, which="major", alpha=0.35)
            self.eq_axes.grid(True, which="minor", alpha=0.12)
            self.eq_axes.legend(loc="best")
            self.eq_canvas.draw()
        except Exception:
            return

    def run_autoeq(self):
        # A failed rerun must never leave a stale prior solution visible or valid.
        self.validation_report = None
        self.validation_payload = None
        self.validation_raw_payload = None
        self.eq_solution = None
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

            solution = optimize_peq(
                frequencies, post_crossover, target, sample_rate,
                max_filters=int(self.count.value()),
                min_frequency_hz=low_hz,
                max_frequency_hz=high_hz,
                max_boost_db=float(self.eq_boost.value()),
                max_cut_db=float(self.eq_cut.value()),
            )
            if not solution.success:
                raise RuntimeError(
                    "Оптимизатор PEQ не подтвердил сходимость. Результат не принят "
                    "и не будет отмечен как завершённый. Подробности: " + solution.message
                )
            self.eq_solution = solution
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

            self.eq_axes.clear()
            configure_frequency_plot(self.eq_canvas, self.eq_axes, self.eq_readout)
            mask = (frequencies >= 20) & (frequencies <= min(20000, sample_rate / 2))
            self.eq_axes.semilogx(frequencies[mask], measured[mask], label="Исходная АЧХ")
            self.eq_axes.semilogx(frequencies[mask], post_crossover[mask], label="После кроссовера")
            self.eq_axes.semilogx(frequencies[mask], target[mask], label="Целевая кривая")
            self.eq_axes.semilogx(solution.frequencies_hz[mask], solution.predicted_db[mask],
                                  label="После AutoEQ", linewidth=2.0)
            self.eq_axes.set_xlim(20, min(20000, sample_rate / 2))
            self.eq_axes.set_xlabel("Частота, Hz")
            self.eq_axes.set_ylabel("Уровень, dB")
            self.eq_axes.grid(True, which="major", alpha=0.35)
            self.eq_axes.grid(True, which="minor", alpha=0.12)
            self.eq_axes.legend(loc="best")
            self.eq_canvas.draw()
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
            self.eq_status.setText(
                f"Источник: {source_name}. Кроссовер: {crossover_note}. "
                f"Уровень цели: {target_level:.1f} dB ({level_note}). "
                f"Рабочая полоса AutoEQ: {low_hz:.0f}–{high_hz:.0f} Hz. "
                f"PEQ: {len(solution.filters)} из {self.count.value()}. "
                f"Ошибка RMS: {solution.error_rms_db:.2f} dB. "
                f"Пиковая коррекция: {solution.peak_correction_db:.2f} dB; "
                f"рекомендуемый preamp: {solution.recommended_preamp_db:.2f} dB. "
                f"{solution.message}{low_boost_note}"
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
                solution = auto_select_acoustic_crossover(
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
            self.cross_axes.clear()
            configure_frequency_plot(self.cross_canvas, self.cross_axes, self.cross_readout)
            mask = (frequencies >= 20) & (frequencies <= 20000)
            self.cross_axes.semilogx(frequencies[mask], measured[mask], label="Измерение")
            if solution.alignment != "bypass":
                self.cross_axes.semilogx(
                    solution.frequencies_hz[mask], solution.target_db[mask],
                    label="Целевая характеристика фильтра(ов)"
                )
                self.cross_axes.semilogx(
                    solution.frequencies_hz[mask], solution.predicted_db[mask],
                    label="После выбранных фильтров"
                )
            else:
                self.cross_axes.semilogx(
                    solution.frequencies_hz[mask], solution.predicted_db[mask],
                    label="Без HPF и LPF", linestyle="--"
                )
            self.cross_axes.set_xlim(20, 20000)
            self.cross_axes.set_xlabel("Частота, Hz")
            self.cross_axes.set_ylabel("Уровень, dB")
            self.cross_axes.grid(True, which="both", alpha=0.25)
            self.cross_axes.legend()
            self.cross_canvas.draw()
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
            report = compare_post_eq_response(
                result.frequencies_hz, result.calibrated_response_db,
                self.eq_solution.frequencies_hz, self.eq_solution.target_db,
                active_band_hz=active_band,
                reference_band_hz=reference_band_for_speaker(self.selected_speaker_id),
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
                    report = compare_post_eq_response(
                        result.frequencies_hz, averaged_raw,
                        self.eq_solution.frequencies_hz, self.eq_solution.target_db,
                        active_band_hz=active_band,
                        reference_band_hz=reference_band_for_speaker(self.selected_speaker_id),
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
            try:
                import json
                project_dir = Path(self.project_data["project_dir"])
                manifest_path = project_dir / "awavesq-project.json"
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                validation_history = manifest.setdefault("validation_history", {})
                speaker_history = validation_history.setdefault(self.selected_speaker_id, [])
                speaker_history.append(history_item)
                validation_history[self.selected_speaker_id] = speaker_history[-50:]
                write_project_manifest(project_dir, manifest)
                self.project_data.update(manifest)
                self.project_data["project_dir"] = str(project_dir)
            except Exception as history_error:
                self.statusBar().showMessage(f"Контроль выполнен, но история не записана: {history_error}")
            self.validation_axes.clear()
            configure_frequency_plot(self.validation_canvas, self.validation_axes, self.validation_readout)
            mask = (report.frequencies_hz >= active_band[0]) & (report.frequencies_hz <= active_band[1])
            self.validation_axes.semilogx(report.frequencies_hz[mask], report.target_db[mask], label="Зафиксированная цель", linewidth=2)
            self.validation_axes.semilogx(report.frequencies_hz[mask], report.measured_smoothed_db[mask], label="Контрольный MMM, 1/12 октавы")
            mid_mask = mask & (report.frequencies_hz >= 200.0) & (report.frequencies_hz <= 10000.0)
            if np.count_nonzero(mid_mask) > 2:
                self.validation_axes.fill_between(
                    report.frequencies_hz[mid_mask], report.target_db[mid_mask] - 1.0,
                    report.target_db[mid_mask] + 1.0, alpha=0.10, label="±1 dB (200 Hz–10 kHz)"
                )
            self.validation_axes.set_xlim(active_band[0], active_band[1])
            self.validation_axes.set_xlabel("Частота, Hz")
            self.validation_axes.set_ylabel("Уровень, dB")
            self.validation_axes.grid(True, which="both", alpha=0.25)
            self.validation_axes.legend(loc="best")
            self.validation_canvas.draw()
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
            solution = reoptimize_from_validation(
                frequencies, measured,
                np.interp(np.log(frequencies), np.log(self.eq_solution.frequencies_hz), self.eq_solution.target_db),
                np.interp(np.log(frequencies), np.log(self.eq_solution.frequencies_hz), self.eq_solution.predicted_db),
                np.interp(np.log(frequencies), np.log(self.crossover_solution.frequencies_hz), self.crossover_solution.predicted_db),
                int(self.rate.currentText()), max_filters=int(self.count.value()),
                min_frequency_hz=self._effective_eq_band(int(self.rate.currentText()))[0],
                max_frequency_hz=self._effective_eq_band(int(self.rate.currentText()))[1],
                max_boost_db=float(self.eq_boost.value()), max_cut_db=float(self.eq_cut.value()),
                reference_band_hz=reference_band_for_speaker(self.selected_speaker_id),
            )
            if not solution.success:
                raise RuntimeError("Оптимизатор не подтвердил сходимость: " + solution.message)
            self.eq_solution = solution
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
        self.validation_figure = Figure(figsize=(8, 3.0), tight_layout=True)
        self.validation_canvas = FigureCanvasQTAgg(self.validation_figure)
        self.validation_axes = self.validation_figure.add_subplot(111)
        self.validation_axes.set_xscale("log")
        self.validation_readout = QLabel("Курсор: наведите на график")
        layout.addWidget(self.validation_readout)
        configure_frequency_plot(self.validation_canvas, self.validation_axes, self.validation_readout)
        self.validation_canvas.setMinimumHeight(260)
        layout.addWidget(self.validation_canvas, 1)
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

    def level_alignment_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        title = QLabel("4. Выравнивание уровня динамика")
        title.setStyleSheet("font-size:16pt;font-weight:650")
        layout.addWidget(title)
        intro = QLabel(
            "После AutoEQ измерьте абсолютный SPL каждого динамика в одной и той же точке "
            "прослушивания и при неизменной громкости системы. Введите показание "
            "калиброванного SPL-метра (или микрофонной системы с абсолютной SPL-калибровкой) "
            "и общий целевой уровень. Нормированный MMM сам по себе абсолютный SPL не определяет."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        form = QFormLayout()
        self.level_alignment_measured_spl = QLineEdit()
        self.level_alignment_measured_spl.setPlaceholderText("Например: 74.5")
        self.level_alignment_target_spl = QLineEdit()
        self.level_alignment_target_spl.setPlaceholderText("Например: 75.0")
        self.level_alignment_gain = QDoubleSpinBox()
        self.level_alignment_gain.setRange(-24.0, 12.0)
        self.level_alignment_gain.setDecimals(1)
        self.level_alignment_gain.setSingleStep(0.1)
        self.level_alignment_gain.setSuffix(" dB")
        self.level_alignment_status = QLabel("Сначала выполните AutoEQ и измерьте SPL.")
        self.level_alignment_status.setWordWrap(True)
        self.level_alignment_calculate_button = QPushButton("Рассчитать поправку уровня")
        self.level_alignment_calculate_button.clicked.connect(self.calculate_level_alignment)
        self.level_alignment_apply_button = QPushButton("Сохранить поправку для динамика")
        self.level_alignment_apply_button.setProperty("role", "primary")
        self.level_alignment_apply_button.setEnabled(False)
        self.level_alignment_apply_button.clicked.connect(self.apply_level_alignment)
        form.addRow("Измеренный SPL, dB", self.level_alignment_measured_spl)
        form.addRow("Целевой SPL, dB", self.level_alignment_target_spl)
        form.addRow("Поправка общего Gain", self.level_alignment_gain)
        form.addRow(self.level_alignment_calculate_button)
        form.addRow(self.level_alignment_apply_button)
        layout.addLayout(form)
        layout.addWidget(self.level_alignment_status)
        note = QLabel(
            "Поправка рассчитывается как целевой SPL минус измеренный SPL. "
            "Она предназначена для Gain соответствующего канала DSP и не изменяет PEQ. "
            "После переноса обязательно проверьте клиппинг и фактический уровень повторным измерением."
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch(1)
        self.addtab("07 Выравнивание уровня", w)

    def calculate_level_alignment(self):
        if self.eq_solution is None:
            QMessageBox.information(self, "Нет AutoEQ", "Сначала выполните AutoEQ.")
            return
        try:
            measured_spl = float(self.level_alignment_measured_spl.text().strip().replace(",", "."))
            target_spl = float(self.level_alignment_target_spl.text().strip().replace(",", "."))
            match = calculate_level_match(
                self.selected_speaker_id, measured_spl, target_spl
            )
            if not -24.0 <= match.trim_db <= 12.0:
                raise ValueError(
                    f"Требуемая поправка {match.trim_db:+.1f} dB выходит за безопасный "
                    "диапазон Gain −24…+12 dB. Проверьте SPL-измерения и целевой уровень."
                )
        except (ValueError, TypeError) as exc:
            QMessageBox.warning(self, "Некорректный SPL", str(exc) or "Введите измеренный и целевой SPL.")
            return
        self.level_alignment_gain.setValue(match.trim_db)
        self.level_alignment_status.setText(
            f"Измерено: {match.measured_spl_db:.1f} dB SPL; "
            f"цель: {match.target_spl_db:.1f} dB SPL; "
            f"поправка Gain: {match.trim_db:+.1f} dB."
        )
        self.level_alignment_apply_button.setEnabled(True)

    def apply_level_alignment(self):
        if self.eq_solution is None or not self.selected_speaker_id:
            return
        state = self.speaker_workflows.get(self.selected_speaker_id)
        if state is None:
            QMessageBox.warning(self, "Нет состояния динамика", "Повторно выберите динамик на схеме.")
            return
        state.level_trim_db = float(self.level_alignment_gain.value())
        self._save_current_speaker_state()
        self.level_alignment_applied = True
        self.level_alignment_status.setText(f"Поправка {state.level_trim_db:+.1f} dB сохранена для «{self.selected_speaker_name}». Перенесите её в Gain соответствующего канала DSP и проверьте фактический SPL измерением.")
        self._refresh_navigation()

    def phase_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        title = QLabel("Sweep: подготовка измерений и временная опора")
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
            {"name": "Широкополосник — правый CDT ES-02A", "channel": "R", "reference_only": False},
            {"name": "Широкополосник — левый CDT ES-02A", "channel": "L", "reference_only": True},
            {"name": "Мидбас — левый Best Balance R6", "channel": "L", "reference_only": True},
            {"name": "Мидбас — правый Best Balance R6", "channel": "L", "reference_only": True},
            {"name": "Тыловой динамик — левый (модель не задана)", "channel": "L", "reference_only": True},
            {"name": "Тыловой динамик — правый (модель не задана)", "channel": "L", "reference_only": True},
            {"name": "Сабвуфер — Recoil PW10D2", "channel": "L", "reference_only": True},
        ]
        self.sweep_step_index = 0
        self.sweep_completed_steps = set()

        progress = QGroupBox("Порядок измерений")
        progress_layout = QVBoxLayout(progress)
        self.sweep_progress = QLabel()
        self.sweep_progress.setWordWrap(True)
        progress_layout.addWidget(self.sweep_progress)
        self.sweep_stage = QLabel()
        self.sweep_stage.setWordWrap(True)
        self.sweep_stage.setStyleSheet(
            "padding:12px;border:1px solid #9aabba;border-radius:7px;"
            "background:rgba(90,130,170,0.10);font-size:11pt;font-weight:600"
        )
        progress_layout.addWidget(self.sweep_stage)
        self.sweep_upcoming = QLabel()
        self.sweep_upcoming.setWordWrap(True)
        progress_layout.addWidget(self.sweep_upcoming)
        layout.addWidget(progress)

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
        for control in (
            self.sweep_route_confirm, self.sweep_mute_confirm,
            self.sweep_previous_mute_confirm, self.sweep_gate_confirm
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
        note.setStyleSheet("padding:10px;border-radius:7px;background:rgba(90,130,170,0.13)")
        layout.addWidget(note)

        buttons = QHBoxLayout()
        self.sweep_confirm_button = QPushButton("Подтвердить подготовку текущего этапа")
        self.sweep_confirm_button.setProperty("role", "primary")
        self.sweep_confirm_button.clicked.connect(self.check_sweep_readiness)
        buttons.addWidget(self.sweep_confirm_button)
        self.sweep_start_button = QPushButton("Начать измерение")
        self.sweep_start_button.setEnabled(False)
        self.sweep_start_button.setToolTip(
            "Запуск станет доступен после реализации Sweep-движка и коррекции clock drift."
        )
        buttons.addWidget(self.sweep_start_button)
        layout.addLayout(buttons)

        self.sweep_status = QLabel(
            "Этап 1 из 7. Проверьте маршрутизацию и состояние Mute в DSP. "
            "Измерительный движок пока не подключён."
        )
        self.sweep_status.setWordWrap(True)
        self.sweep_status.setStyleSheet("padding:10px;border:1px solid #8a713d;border-radius:7px")
        layout.addWidget(self.sweep_status)
        layout.addStretch()
        self.update_sweep_route_preview()
        self.addtab("07 Сведение", w)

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
        for control in (self.sweep_route_confirm, self.sweep_mute_confirm, self.sweep_gate_confirm):
            control.setChecked(False)
        self.sweep_start_button.setEnabled(False)
        self.sweep_status.setText(
            f"Подготовка этапа {self.sweep_step_index + 1}/{total}. "
            "После проверки схема будет отмечена как подготовленная; этап не будет считаться "
            "измеренным без фактической записи Sweep."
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
        if problems:
            self.sweep_status.setText("Подготовка не подтверждена:\n• " + "\n• ".join(problems))
            self.sweep_status.setStyleSheet("padding:10px;border:1px solid #bd5b5b;border-radius:7px")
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
            "Запуск измерения пока заблокирован: Sweep-движок, обработка двух временных маркеров "
            "и коррекция clock drift ещё не реализованы. Этап не отмечен как выполненный."
        )
        self.sweep_status.setStyleSheet("padding:10px;border:1px solid #4b9b70;border-radius:7px")
        self.statusBar().showMessage("Схема текущего этапа сведения проверена.")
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
            self.sweep_step_index = 0
            self.sweep_completed_steps.clear()
            self.update_sweep_route_preview()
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
            manifest = create_project(name, parent)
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
            self.project_data = load_project(folder)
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
            self._refresh_navigation()
        except Exception as exc:
            self.project_status.setText(f"Ошибка чтения проекта: {exc}")
            self.project_measurements.setText("Журнал измерений недоступен.")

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
            self.test_button.setText("✓ Тест записан" if 'report' in locals() else "Записать тест входа (3 секунды)")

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
