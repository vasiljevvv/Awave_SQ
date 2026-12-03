import sys
import numpy as np
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QThread, Signal, Qt, QSize
from awavesq.ui.shell import build_main_shell

from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QMainWindow, QMessageBox, QInputDialog, QPushButton, QSpinBox, QStatusBar,
    QScrollArea, QSplitter, QSizePolicy, QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

import matplotlib
matplotlib.rcParams["font.family"] = "DejaVu Sans"
matplotlib.rcParams["axes.unicode_minus"] = False
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, LogLocator, MultipleLocator

from awavesq.audio import capture_input_test, list_input_devices
from awavesq.autoeq import effective_eq_band, optimize_peq
from awavesq.advanced_eq import optimize_shelves_then_peq
from awavesq.phase_optimizer import rank_phase_candidates
from awavesq.curves import interpolate_response, load_frequency_response
from awavesq.filters import CrossoverSolution, acoustic_crossover_target, synthesize_acoustic_crossover, synthesize_acoustic_bandpass, auto_select_acoustic_crossover
from awavesq.calibration import load_calibration
from awavesq.mmm import capture_mmm, list_output_devices, reference_band_for_speaker
from awavesq.rew_export import export_mmm_rew
from awavesq.paths import user_data_dir
from awavesq.projects import add_measurement, create_project, get_current_project, load_project, safe_folder_name, write_project_manifest
from awavesq.car_map import CarSpeakerMap
from awavesq.speaker_workflow import SpeakerWorkflowState, default_crossover_settings
from awavesq.level_matching import calculate_level_match, calculate_common_level_matches
from awavesq.validation import compare_post_eq_response, reoptimize_from_validation
from awavesq.dsp_copy_assistant import DspPasteWorker
from awavesq.dsp_transfer import build_dsp_transfer_package, export_dsp_transfer_package, format_peq_tsv
from awavesq.sweep import (build_sweep_stimulus, capture_sweep, analyze_sweep_recording,
                           load_sweep_analysis, phase_at_frequency, calculate_phase_alignment, coherent_sum_responses, coherent_sum_crossover_pair)
from awavesq.tuning_assistant import evaluate_tuning_workflow
from awavesq.target_profiles import (
    recommend_target_level as calculate_target_level, target_profile_payload,
    target_profile_from_payload, resolve_target_profile, fit_target_level_coverage,
)

DARK = """
QMainWindow,QWidget{background:#111820;color:#dce6ef;font-family:'Arial';font-size:9pt}
QMainWindow{background:#0d131a}
QFrame#side{background:#0b1118;border-right:1px solid #263544}
QFrame#frequencyPanel,QFrame#card{background:#151f29}
QLabel{background:transparent;color:#dce6ef}
QPushButton{background:#202d39;color:#e5edf5;border:1px solid #35495b;border-radius:5px;padding:5px 9px;font-weight:600;min-height:18px}
QPushButton:hover{background:#293b4b;border-color:#4b7897}
QPushButton:pressed{background:#102a3c;border:1px solid #37a9df}
QPushButton:focus{border:1px solid #39aee5}
QPushButton:disabled{background:#171f28;color:#637282;border:1px solid #26323e}
QPushButton[role="primary"]{background:#087eae;border:1px solid #13a0d4;color:#ffffff}
QPushButton[role="primary"]:hover{background:#0997cc}
QPushButton[role="primary"]:pressed{background:#075b80}
QPushButton[role="danger"]{background:#6b3038;border:1px solid #a34d59;color:#fff}
QPushButton[role="danger"]:pressed{background:#482129}
QPushButton[nav="true"]{text-align:left;background:#141e28;border:1px solid #293b4b;padding:8px 9px;min-height:24px;color:#b9c9d7}
QPushButton[nav="true"]:hover{background:#1b2b39;border-color:#3a617a}
QPushButton[nav="true"]:checked{background:#12384e;border:1px solid #18a4d6;color:#f2fbff}
QPushButton[nav="true"]:disabled{background:#111820;color:#526170;border-color:#202b36}
QComboBox,QSpinBox,QDoubleSpinBox,QLineEdit,QDateEdit,QTimeEdit{background:#192530;color:#e4edf5;padding:4px 7px;min-height:20px;border:1px solid #344858;border-radius:5px;selection-background-color:#087eae}
QComboBox:hover,QSpinBox:hover,QDoubleSpinBox:hover,QLineEdit:hover{border-color:#4a7895}
QComboBox:focus,QSpinBox:focus,QDoubleSpinBox:focus,QLineEdit:focus{border:1px solid #18a4d6}
QComboBox::drop-down{border:0;width:22px}
QComboBox QAbstractItemView{background:#17232e;color:#e4edf5;selection-background-color:#075d83;border:1px solid #3a5265}
QTableWidget,QTableView{background:#121b24;color:#dce6ef;alternate-background-color:#17232e;gridline-color:#2b3c4b;border:1px solid #2d4050;selection-background-color:#124d69;selection-color:#ffffff}
QTableWidget::item,QTableView::item{padding:4px}
QHeaderView::section{background:#202e3a;color:#cbd9e5;padding:6px;border:0;border-right:1px solid #344655;border-bottom:1px solid #344655;font-weight:600}
QTabWidget::pane{border:1px solid #263846;border-radius:6px;background:#111a23;top:-1px}
QScrollArea{border:0;background:transparent}
QScrollBar:vertical{background:#111a22;width:11px;margin:2px}
QScrollBar::handle:vertical{background:#344a5c;border-radius:5px;min-height:24px}
QScrollBar::handle:vertical:hover{background:#45677f}
QScrollBar:horizontal{background:transparent;height:0px;margin:0px}
QScrollBar::handle:horizontal{background:transparent;min-width:0px}
QScrollBar::add-line,QScrollBar::sub-line{width:0;height:0}
QGroupBox{border:1px solid #304352;border-radius:7px;margin-top:10px;padding:8px;font-weight:600;background:#141e28}
QGroupBox::title{subcontrol-origin:margin;left:10px;padding:0 5px;color:#8fc9e5}
QCheckBox,QRadioButton{spacing:7px;color:#dce6ef}
QCheckBox::indicator,QRadioButton::indicator{width:14px;height:14px}
QCheckBox::indicator:unchecked,QRadioButton::indicator:unchecked{background:#192530;border:1px solid #52687a;border-radius:3px}
QCheckBox::indicator:checked,QRadioButton::indicator:checked{background:#0787b8;border:1px solid #20b5e5;border-radius:3px}
QProgressBar{background:#192530;color:#e6eef5;border:1px solid #344858;border-radius:4px;text-align:center}
QProgressBar::chunk{background:#0787b8;border-radius:3px}
QStatusBar{background:#0b1219;color:#9eafbf;border-top:1px solid #263644}
QToolTip{background:#202e3a;color:#edf5fb;border:1px solid #4b6578;padding:4px}
QMenu{background:#17232e;color:#e4edf5;border:1px solid #344858}
QMenu::item:selected{background:#075d83}
QTextEdit,QPlainTextEdit{background:#121b24;color:#dce6ef;border:1px solid #344858;border-radius:5px;selection-background-color:#087eae}
"""


def configure_frequency_plot(canvas, axes, readout):
    """Apply the Awave-style plot and an interactive frequency/level cursor."""
    old_cid = getattr(canvas, "_frequency_cursor_cid", None)
    if old_cid is not None:
        canvas.mpl_disconnect(old_cid)

    axes.set_facecolor("#111a23")
    axes.figure.set_facecolor("#111a23")
    axes.set_xscale("log")
    axes.set_xlim(20.0, 20000.0)
    axes.xaxis.set_major_locator(LogLocator(base=10.0, subs=(1.0, 2.0, 5.0)))
    axes.xaxis.set_major_formatter(FuncFormatter(
        lambda value, _position: (
            f"{value / 1000:g}k" if value >= 1000
            else f"{value:g}" if value >= 20 else ""
        )
    ))
    axes.xaxis.set_minor_locator(LogLocator(base=10.0, subs=tuple(range(3, 10))))
    axes.yaxis.set_major_locator(MultipleLocator(5.0))
    axes.tick_params(axis="both", colors="#a9bdcc", labelsize=9)
    for spine in axes.spines.values():
        spine.set_color("#344858")
        spine.set_linewidth(0.8)
    axes.grid(True, which="major", color="#344858", linewidth=0.75, alpha=0.9)
    axes.grid(True, which="minor", color="#253541", linewidth=0.45, alpha=0.9)
    axes.set_axisbelow(True)
    axes.xaxis.label.set_color("#a9bdcc")
    axes.yaxis.label.set_color("#a9bdcc")
    axes.title.set_color("#e0eaf2")

    vertical = axes.axvline(20, color="#8aa0b2", linewidth=0.8, linestyle="--", alpha=0.9, visible=False)
    horizontal = axes.axhline(0, color="#68798b", linewidth=0.8, linestyle="--", alpha=0.9, visible=False)
    marker, = axes.plot([], [], marker="o", markersize=5, markerfacecolor="#111a23",
                        markeredgecolor="#18a4d6", markeredgewidth=1.5, linestyle="None",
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

    old_scroll_cid = getattr(canvas, "_frequency_scroll_cid", None)
    if old_scroll_cid is not None:
        canvas.mpl_disconnect(old_scroll_cid)

    def on_scroll(event):
        if event.inaxes is not axes or event.xdata is None or event.ydata is None:
            return
        factor = 0.8 if event.button == "up" else 1.25
        x0, x1 = axes.get_xlim()
        y0, y1 = axes.get_ylim()
        x_center = max(float(event.xdata), 1e-9)
        log_x0, log_x1 = np.log10(max(x0, 1e-9)), np.log10(max(x1, 1e-9))
        log_center = np.log10(x_center)
        axes.set_xlim(
            10 ** (log_center - (log_center - log_x0) * factor),
            10 ** (log_center + (log_x1 - log_center) * factor),
        )
        y_center = float(event.ydata)
        axes.set_ylim(
            y_center - (y_center - y0) * factor,
            y_center + (y1 - y_center) * factor,
        )
        canvas.draw_idle()

    canvas._frequency_scroll_cid = canvas.mpl_connect("scroll_event", on_scroll)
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


class SweepWorker(QThread):
    result_ready = Signal(object)
    failed = Signal(str)

    def __init__(self, input_device, output_device, sample_rate, stimulus,
                 output_directory, speaker_id, step_name):
        super().__init__()
        import threading
        self.cancel_event = threading.Event()
        self.input_device = int(input_device)
        self.output_device = int(output_device)
        self.sample_rate = int(sample_rate)
        self.stimulus = stimulus
        self.output_directory = Path(output_directory)
        self.speaker_id = str(speaker_id)
        self.step_name = str(step_name)

    def cancel(self):
        self.cancel_event.set()

    def run(self):
        try:
            import json
            self.output_directory.mkdir(parents=True, exist_ok=True)
            recording, wav_path = capture_sweep(
                self.input_device, self.output_device, self.stimulus,
                cancel_event=self.cancel_event,
                output_directory=self.output_directory,
            )
            analysis = analyze_sweep_recording(recording, self.stimulus)
            frequency_csv = self.output_directory / "frequency_response.csv"
            impulse_csv = self.output_directory / "impulse_response.csv"
            np.savetxt(
                frequency_csv,
                np.column_stack((
                    analysis.frequencies_hz, analysis.magnitude_db,
                    analysis.phase_rad, analysis.group_delay_ms,
                )),
                delimiter=",",
                header="frequency_hz,magnitude_db,phase_rad,group_delay_ms",
                comments="",
            )
            np.savetxt(
                impulse_csv,
                np.column_stack((analysis.impulse_time_seconds, analysis.impulse_response)),
                delimiter=",", header="time_seconds,amplitude", comments="",
            )
            np.savez_compressed(
                self.output_directory / "sweep_analysis.npz",
                frequencies_hz=analysis.frequencies_hz,
                magnitude_db=analysis.magnitude_db,
                phase_rad=analysis.phase_rad,
                group_delay_ms=analysis.group_delay_ms,
                impulse_response=analysis.impulse_response,
                impulse_time_seconds=analysis.impulse_time_seconds,
            )
            metadata = {
                "speaker_id": self.speaker_id,
                "step_name": self.step_name,
                "sample_rate": self.sample_rate,
                "sweep_channel": self.stimulus.sweep_channel,
                "reference_channel": self.stimulus.reference_channel,
                "arrival_delay_ms": analysis.arrival_delay_ms,
                "clock_drift_ppm": analysis.clock_drift_ppm,
                "marker_first_sample": analysis.timing_markers.first_sample,
                "marker_second_sample": analysis.timing_markers.second_sample,
                "marker_expected_separation_samples": analysis.timing_markers.expected_separation_samples,
                "marker_observed_separation_samples": analysis.timing_markers.observed_separation_samples,
                "marker_correlation_first": analysis.timing_markers.correlation_first,
                "marker_correlation_second": analysis.timing_markers.correlation_second,
                "wav_file": str(wav_path),
                "frequency_response_file": str(frequency_csv),
                "impulse_response_file": str(impulse_csv),
            }
            metadata_path = self.output_directory / "metadata.json"
            metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
            self.result_ready.emit({
                "metadata": metadata,
                "analysis": analysis,
                "folder": str(self.output_directory),
                "metadata_file": str(metadata_path),
            })
        except Exception as exc:
            self.failed.emit(str(exc))


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AwaveSQ — настройка автомобильной аудиосистемы")
        self.resize(1180, 760)
        # ThinkPad T14 and high-DPI Windows layouts: permit a smaller logical
        # work area; each workflow page already scrolls vertically.
        self.setMinimumSize(640, 440)
        self.devices = []
        self.output_devices = []
        self.calibrations = {}
        self.mmm_worker = None
        self.sweep_worker = None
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
        self.advanced_eq_solution = None
        self.crossover_solution = None
        self.sweep_sum_response = None
        self.sweep_sum_responses = {}
        self.target_level_confirmed = False
        self.recommended_target_level = None
        self.project_data = get_current_project()
        self.target_profiles = (self.project_data or {}).get(
            "target_profiles", {"global": None, "driver_types": {}}
        )
        if not isinstance(self.target_profiles, dict):
            self.target_profiles = {}
        self.selected_speaker_id = None
        self.selected_speaker_name = ""
        self.speaker_workflows = {}
        self.level_alignment_applied = False
        self.nav_buttons = []
        self.capture_lock_active = False
        self.dsp_paste_worker = None
        self.validation_report = None
        self.validation_payload = None
        self.validation_iterations = []
        self.validation_requested = False
        self.validation_repeat_requested = False
        self.validation_repeatable = False
        self.validation_repeatability_p95_db = None

        root = QWidget()
        outer = QHBoxLayout(root)
        outer.setContentsMargins(6, 6, 6, 6)
        outer.setSpacing(6)
        side = QFrame()
        side.setObjectName("side")
        side.setMinimumWidth(142)
        side.setMaximumWidth(205)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(12, 14, 12, 12)
        sl.setSpacing(6)
        brand = QLabel("AwaveSQ")
        brand.setStyleSheet("font-size:21pt;font-weight:750;color:#55caff")
        sl.addWidget(brand)
        sl.addWidget(QLabel("CAR AUDIO WORKSPACE"))
        self.nav_layout = QVBoxLayout()
        self.nav_layout.setContentsMargins(0, 12, 0, 8)
        self.nav_layout.setSpacing(5)
        sl.addLayout(self.nav_layout)
        assistant_group = QGroupBox("TUNING ASSISTANT")
        assistant_layout = QVBoxLayout(assistant_group)
        assistant_layout.setContentsMargins(8, 8, 8, 8)
        self.assistant_status = QLabel("Проверка готовности проекта…")
        self.assistant_status.setWordWrap(True)
        self.assistant_status.setStyleSheet("font-size:8pt;color:#c5d5e2")
        assistant_layout.addWidget(self.assistant_status)
        self.assistant_action = QPushButton("Проверить следующий шаг")
        self.assistant_action.setProperty("role", "primary")
        self.assistant_action.clicked.connect(self._run_assistant_action)
        assistant_layout.addWidget(self.assistant_action)
        sl.addWidget(assistant_group)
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
        side_scroll.setMinimumWidth(142)
        side_scroll.setMaximumWidth(205)
        side_scroll.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        side_scroll.setWidget(side)
        outer.addWidget(side_scroll)

        workspace = QWidget()
        workspace_layout = QVBoxLayout(workspace)
        workspace_layout.setContentsMargins(0, 0, 0, 0)
        workspace_layout.setSpacing(5)
        self.tabs = QTabWidget()
        self.tabs.tabBar().hide()
        self.tabs.setDocumentMode(True)
        self.tabs.setMinimumWidth(0)
        self.tabs.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.tabs.currentChanged.connect(self._sync_navigation_selection)
        self._build_frequency_panel()
        self.workspace_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.workspace_splitter.setChildrenCollapsible(False)
        self.workspace_splitter.setHandleWidth(5)
        self.workspace_splitter.addWidget(self.tabs)
        self.workspace_splitter.addWidget(self.frequency_panel)
        self.workspace_splitter.setStretchFactor(0, 6)
        self.workspace_splitter.setStretchFactor(1, 4)
        self.workspace_splitter.setSizes([600, 400])
        workspace_layout.addWidget(self.workspace_splitter, 1)
        outer.addWidget(workspace, 1)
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
        # Restore the active project's per-speaker states and target profiles
        # on startup, not only after the user manually opens a project.
        if self.project_data:
            self._reset_project_workflow()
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
            self.setMinimumSize(min(640, available.width()), min(440, available.height()))
            self.resize(width, height)
            self.move(
                available.x() + max(0, (available.width() - width) // 2),
                available.y() + max(0, (available.height() - height) // 2),
            )

    def _build_frequency_panel(self):
        """Create one persistent frequency-response plot shared by all workflow stages."""
        self.frequency_panel = QFrame()
        self.frequency_panel.setObjectName("frequencyPanel")
        panel_layout = QVBoxLayout(self.frequency_panel)
        panel_layout.setContentsMargins(7, 7, 7, 7)
        panel_layout.setSpacing(4)
        heading = QLabel("СВОДНАЯ АЧХ — ТЕКУЩИЙ ДИНАМИК")
        heading.setStyleSheet("font-size:11pt;font-weight:700")
        panel_layout.addWidget(heading)
        self.frequency_stage_status = QLabel("Ожидается исходное измерение")
        self.frequency_stage_status.setWordWrap(True)
        panel_layout.addWidget(self.frequency_stage_status)
        self.frequency_figure = Figure(figsize=(5.2, 4.0), tight_layout=True)
        self.frequency_canvas = FigureCanvasQTAgg(self.frequency_figure)
        self.frequency_axes = self.frequency_figure.add_subplot(111)
        self.frequency_axes.set_xscale("log")
        self.frequency_axes.set_xlim(20, 20000)
        self.frequency_axes.set_xlabel("Частота, Hz")
        self.frequency_axes.set_ylabel("SPL / уровень, dB")
        self.frequency_readout = QLabel("Курсор: наведите на график")
        self.frequency_readout.setStyleSheet(
            "padding:4px 6px;background:#17232e;color:#c9d9e5;border:1px solid #344858;"
            "border-radius:4px;font-family:Arial;font-size:8pt"
        )
        panel_layout.addWidget(self.frequency_readout)
        configure_frequency_plot(self.frequency_canvas, self.frequency_axes, self.frequency_readout)
        self.frequency_canvas.setMinimumWidth(0)
        self.frequency_canvas.setMinimumHeight(190)
        self.frequency_canvas.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        toolbar = NavigationToolbar2QT(self.frequency_canvas, self.frequency_panel)
        toolbar.setObjectName("frequencyToolbar")
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(16, 16))
        toolbar.setStyleSheet(
            "QToolBar{spacing:2px;padding:1px;border:0;background:transparent}"
            "QToolButton{padding:3px;min-width:24px;min-height:22px}"
        )
        panel_layout.addWidget(toolbar)
        panel_layout.addWidget(self.frequency_canvas, 1)
        legend = QLabel(
            '<span style="color:#e55353">━━ Исходная АЧХ</span> &nbsp; '
            '<span style="color:#d5a51f">━━ После кроссовера</span><br>'
            '<span style="color:#239b55">━━ После AutoEQ</span>'
        )
        legend.setStyleSheet("font-size:8pt;padding:2px")
        panel_layout.addWidget(legend)
        scale_note = QLabel(
            "X: Hz, логарифмическая шкала   •   Y: dB. "
            "Абсолютный dB SPL доступен только при абсолютной калибровке; "
            "MMM в текущем режиме нормируется по опорной полосе."
        )
        scale_note.setWordWrap(True)
        scale_note.setStyleSheet("font-size:8pt;color:#8fa4b5;padding:2px")
        panel_layout.addWidget(scale_note)
        self.frequency_panel.setMinimumWidth(0)
        self.frequency_panel.setMinimumHeight(250)
        self.frequency_panel.setMaximumWidth(16777215)
        self.frequency_panel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)

    def refresh_frequency_plot(self):
        """Overlay source, crossover and AutoEQ responses in the single shared plot."""
        if not hasattr(self, "frequency_axes"):
            return
        axes = self.frequency_axes
        axes.clear()
        configure_frequency_plot(self.frequency_canvas, axes, self.frequency_readout)
        plotted = 0
        if self.eq_measurement is not None:
            frequencies, response, _source = self.eq_measurement
            f = np.asarray(frequencies, dtype=float)
            y = np.asarray(response, dtype=float)
            mask = np.isfinite(f) & np.isfinite(y) & (f >= 20.0) & (f <= 20000.0)
            if np.count_nonzero(mask) >= 2:
                axes.semilogx(f[mask], y[mask], color="#e55353", linewidth=1.5,
                              label="Исходная АЧХ", zorder=3)
                plotted += 1
        if self.crossover_solution is not None:
            f = np.asarray(self.crossover_solution.frequencies_hz, dtype=float)
            y = np.asarray(self.crossover_solution.predicted_db, dtype=float)
            mask = np.isfinite(f) & np.isfinite(y) & (f >= 20.0) & (f <= 20000.0)
            if np.count_nonzero(mask) >= 2:
                axes.semilogx(f[mask], y[mask], color="#d5a51f", linewidth=1.65,
                              label="После кроссовера", zorder=4)
                plotted += 1
        if self.eq_solution is not None:
            f = np.asarray(self.eq_solution.frequencies_hz, dtype=float)
            plotted_response = (
                self.advanced_eq_solution.predicted_db
                if self.advanced_eq_solution is not None
                else self.eq_solution.predicted_db
            )
            y = np.asarray(plotted_response, dtype=float)
            mask = np.isfinite(f) & np.isfinite(y) & (f >= 20.0) & (f <= 20000.0)
            if np.count_nonzero(mask) >= 2:
                axes.semilogx(f[mask], y[mask], color="#239b55", linewidth=1.9,
                              label="После AutoEQ", zorder=5)
                plotted += 1
        sum_responses = getattr(self, "sweep_sum_responses", {})
        for pair_id, sum_response in sum_responses.items():
            f = np.asarray(sum_response.frequencies_hz, dtype=float)
            y = np.asarray(sum_response.magnitude_db, dtype=float)
            mask = np.isfinite(f) & np.isfinite(y) & (f >= 20.0) & (f <= 20000.0)
            if np.count_nonzero(mask) >= 2:
                axes.semilogx(
                    f[mask], y[mask], linewidth=1.8,
                    label=f"Сумма {pair_id}", zorder=6,
                )
                plotted += 1
        axes.set_xscale("log")
        axes.set_xlim(20.0, 20000.0)
        axes.set_xlabel("Частота, Hz")
        axes.set_ylabel("SPL / уровень, dB")
        axes.grid(True, which="major", alpha=0.35)
        axes.grid(True, which="minor", alpha=0.12)
        if plotted:
            axes.legend(loc="best", fontsize=8, framealpha=0.85)
        else:
            axes.text(0.5, 0.5, "Выполните MMM или импортируйте REW",
                      transform=axes.transAxes, ha="center", va="center",
                      color="#697887", fontsize=10)
        if self.eq_solution is not None:
            stage = "Этапы завершены: исходная → кроссовер → AutoEQ"
        elif self.crossover_solution is not None:
            stage = "Этап 2/3: исходная АЧХ + результат кроссовера"
        elif self.eq_measurement is not None:
            stage = "Этап 1/3: исходная измеренная АЧХ"
        else:
            stage = "Ожидается исходное измерение"
        self.frequency_stage_status.setText(stage)
        self.frequency_canvas.draw_idle()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not hasattr(self, "workspace_splitter"):
            return
        # Below this width the plot moves under the workflow instead of
        # squeezing controls into unreadable columns or forcing horizontal scroll.
        workspace_width = max(0, self.width() - 215)
        compact = workspace_width < 900
        orientation = Qt.Orientation.Vertical if compact else Qt.Orientation.Horizontal
        if self.workspace_splitter.orientation() != orientation:
            self.workspace_splitter.setOrientation(orientation)
            if compact:
                self.workspace_splitter.setSizes([max(360, int(self.height() * 0.62)),
                                                  max(240, int(self.height() * 0.38))])
            else:
                self.workspace_splitter.setSizes([int(workspace_width * 0.60),
                                                  int(workspace_width * 0.40)])

    def addtab(self, title, widget):
        page_layout = widget.layout()
        if page_layout is not None:
            page_layout.setContentsMargins(8, 6, 8, 6)
            page_layout.setSpacing(4)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(0)
        widget.setMinimumWidth(0)
        widget.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setWidget(widget)
        self.tabs.addTab(scroll, title)

    def _build_navigation(self):
        # Keep these page indexes synchronized with addtab() order in __init__.
        items = [
            ("01", "Проект", 0),
            ("02", "Автомобиль и динамики", 1),
            ("03", "Микрофон", 2),
            ("04", "Исходные измерения", 3),
            ("05", "Целевая кривая и кроссовер", 4),
            ("06", "AutoEQ и перенос в DSP", 5),
            ("07", "Контроль после AutoEQ", 6),
            ("08", "Выравнивание уровня", 7),
            ("09", "Сведение полос (Sweep)", 8),
        ]
        if self.tabs.count() != len(items):
            raise RuntimeError(
                f"Ошибка конфигурации навигации: страниц {self.tabs.count()}, "
                f"элементов навигации {len(items)}. Проверьте порядок addtab()."
            )
        if [item[2] for item in items] != list(range(self.tabs.count())):
            raise RuntimeError("Индексы навигации не совпадают с порядком страниц.")
        for number, label, page_index in items:
            button = QPushButton(f"{number}   {label}")
            button.setCheckable(True)
            button.setMinimumHeight(34)
            button.setProperty("nav", "true")
            button.clicked.connect(
                lambda checked=False, idx=page_index: self._navigate_to(idx)
            )
            self.nav_layout.addWidget(button)
            self.nav_buttons.append((page_index, button, number, label))
        self._refresh_navigation()
    def _can_enter_stage(self, index):
        """Gate each visible workflow page using the actual QTabWidget index."""
        if index == 0:
            return True, ""
        if not self.project_data:
            return False, "Сначала создайте или откройте проект."
        if index == 1:
            return True, ""
        if not self.selected_speaker_id:
            return False, "Сначала выберите динамик на схеме автомобиля."
        if index in (2, 3):
            return True, ""
        if index == 4:
            if self.eq_measurement is None:
                return False, "Сначала выполните MMM или импортируйте REW-файл."
            return True, ""
        if index == 5:
            if not self.target_level_confirmed or self.crossover_solution is None:
                return False, "Сначала подтвердите уровень целевой кривой и рассчитайте акустический кроссовер."
            return True, ""
        if index == 6:
            if self.eq_solution is None:
                return False, "Сначала выполните AutoEQ и подготовьте полный набор PEQ."
            return True, ""
        if index == 7:
            if (
                self.eq_solution is None
                or self.validation_report is None
                or not self.validation_report.passed
                or not self.validation_repeatable
            ):
                return False, "Сначала подтвердите соответствие АЧХ и повторяемость контрольных MMM-измерений."
            return True, ""
        if index == 8:
            if self.eq_solution is None or not self.level_alignment_applied:
                return False, "Сначала завершите контроль AutoEQ и примените согласование уровней динамиков."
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
            4: bool(self.target_level_confirmed and self.crossover_solution is not None),
            5: bool(self.eq_solution is not None),
            6: bool(self.validation_report is not None and self.validation_report.passed and self.validation_repeatable),
            7: bool(self.eq_solution is not None and getattr(self, "level_alignment_applied", False)),
            8: bool(
                hasattr(self, "sweep_completed_steps")
                and len(self.sweep_completed_steps) == len(getattr(self, "sweep_steps", []))
                and len(getattr(self, "sweep_steps", [])) > 0
            ),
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
        self._refresh_tuning_assistant()
    def _tuning_assistant_snapshot(self):
        orientation = self.orientation.currentText() if hasattr(self, "orientation") else ""
        calibration = getattr(self, "calibrations", {}).get(orientation)
        payload = getattr(self, "last_mmm_payload", None)
        result = payload[0] if isinstance(payload, tuple) and payload else None
        quality = {}
        if result is not None:
            quality = {
                "clipped": bool(getattr(result, "input_peak", 0.0) >= 0.999),
                "routing_valid": not bool(getattr(result, "callback_warnings", ())),
                "absolute_spl_available": False,
            }
            if calibration is not None:
                low, high = calibration.frequency_range
                quality["calibration_coverage_valid"] = bool(low <= 20.0 and high >= 20000.0)
        sweep_steps = getattr(self, "sweep_steps", [])
        completed_steps = getattr(self, "sweep_completed_steps", set())
        return {
            "project_exists": bool(getattr(self, "project_data", None)),
            "speaker_selected": bool(getattr(self, "selected_speaker_id", None)),
            "microphone_selected": (
                hasattr(self, "mic") and self.mic.currentData() is not None
            ),
            "calibration_valid": calibration is not None,
            "measurement_ready": getattr(self, "eq_measurement", None) is not None,
            "measurement_quality": quality,
            "target_and_crossover_ready": bool(
                getattr(self, "target_level_confirmed", False)
                and getattr(self, "crossover_solution", None) is not None
            ),
            "autoeq_ready": getattr(self, "eq_solution", None) is not None,
            "post_eq_validation_passed": bool(
                getattr(getattr(self, "validation_report", None), "passed", False)
            ),
            "validation_repeatable": bool(getattr(self, "validation_repeatable", False)),
            "level_alignment_ready": bool(getattr(self, "level_alignment_applied", False)),
            "sweep_integration_ready": bool(
                sweep_steps and len(completed_steps) == len(sweep_steps)
            ),
        }

    def _refresh_tuning_assistant(self):
        if not hasattr(self, "assistant_status"):
            return
        try:
            self.tuning_advice = evaluate_tuning_workflow(
                self._tuning_assistant_snapshot()
            )
            advice = self.tuning_advice
            self.assistant_status.setText(
                f"<b>{advice.title}</b><br>{advice.message}"
                + (f"<br><br><span style='color:#e2b66f'>{advice.blockers[0]}</span>"
                   if advice.blockers else "")
                + (f"<br><span style='color:#9eafbf'>{advice.warnings[0]}</span>"
                   if advice.warnings else "")
            )
            self.assistant_action.setText(advice.action_label)
            self.assistant_action.setEnabled(advice.page_index is not None)
            self.assistant_action.setToolTip(
                "Перейти к рекомендованному этапу" if advice.page_index is not None
                else advice.message
            )
        except Exception as exc:
            self.assistant_status.setText(f"Помощник временно недоступен: {exc}")
            self.assistant_action.setEnabled(False)

    def _run_assistant_action(self):
        advice = getattr(self, "tuning_advice", None)
        if advice is None:
            self._refresh_tuning_assistant()
            advice = getattr(self, "tuning_advice", None)
        if advice is None or advice.page_index is None:
            return
        allowed, reason = self._can_enter_stage(advice.page_index)
        if not allowed:
            self.statusBar().showMessage(reason or advice.message)
            return
        self.tabs.setCurrentIndex(advice.page_index)
        self._sync_navigation_selection(advice.page_index)
        self.statusBar().showMessage(advice.message)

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
        self.mmm_start.setEnabled(False)
        self.mmm_start.setText("MMM выполняется…")
        self.mmm_stop.setEnabled(True)
        for control in (self.mic, self.rate, self.channels, self.orientation, self.mmm_output, self.mmm_record_samples, self.mmm_averages, self.mmm_driver_type, self.mmm_protocol_confirm, self.mmm_mute_confirm, self.rew_import_button):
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
            add_measurement(measurement_project, {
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
        for control in (self.mic, self.rate, self.channels, self.orientation, self.mmm_output, self.mmm_record_samples, self.mmm_averages, self.mmm_driver_type, self.mmm_protocol_confirm, self.mmm_mute_confirm, self.rew_import_button):
            control.setEnabled(True)
        self.mmm_protocol_confirm.setChecked(False)
        self.mmm_mute_confirm.setChecked(False)
        if worker is not None:
            worker.deleteLater()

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
                advanced_solution = optimize_shelves_then_peq(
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
                solution = optimize_peq(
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
                write_project_manifest(project_dir, manifest)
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
            result = calculate_common_level_matches(measurements)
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
                reference_phase = phase_at_frequency(reference, frequency)
                measured_phase = phase_at_frequency(measured, frequency)
                arrival_difference = (
                    measured.arrival_delay_ms - reference.arrival_delay_ms
                )
                alignment = calculate_phase_alignment(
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
            result = rank_phase_candidates(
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
                result = coherent_sum_crossover_pair(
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
            stimulus = build_sweep_stimulus(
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
                        self.sweep_analysis_by_speaker[step["speaker_id"]] = load_sweep_analysis(analysis_folder)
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

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setOrganizationName("AwaveSQ")
    app.setApplicationName("AwaveSQ")
    win = Window()
    win.show()
    sys.exit(app.exec())
