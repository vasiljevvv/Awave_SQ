import sys
import numpy as np
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QSize
from awavesq.ui.shell import build_main_shell
from awavesq.ui.frequency_plot import configure_frequency_plot
from awavesq.ui.workers import MmmWorker, SweepWorker
from awavesq.ui.project_controller import ProjectControllerMixin
from awavesq.ui.speaker_controller import SpeakerControllerMixin
from awavesq.ui.level_alignment_controller import LevelAlignmentControllerMixin
from awavesq.ui.phase_controller import PhaseControllerMixin
from awavesq.ui.measurement_controller import MeasurementControllerMixin
from awavesq.ui.eq_controller import EqControllerMixin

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


class Window(EqControllerMixin, MeasurementControllerMixin, PhaseControllerMixin, LevelAlignmentControllerMixin, SpeakerControllerMixin, ProjectControllerMixin, QMainWindow):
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

        build_main_shell(self)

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
        self.frequency_axes.set_ylabel("Относительный уровень, dB")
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
            "График показывает относительный уровень в dB, а не абсолютный dB SPL. "
            "Абсолютный SPL можно указывать только для данных с подтверждённой абсолютной калибровкой."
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
        axes.set_ylabel("Относительный уровень, dB")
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

    def _update_workspace_heading(self, index):
        if not hasattr(self, "workspace_heading") or index < 0:
            return
        title = self.tabs.tabText(index).strip()
        # Tab labels carry their own ordering prefix (e.g. "01 Проект").
        # Keep the workspace heading readable without repeating that number.
        import re
        title = re.sub(r"^\d{1,2}\s*[·.)-]?\s*", "", title)
        self.workspace_heading.setText(f"Этап {index + 1:02d} · {title}")

    def _navigate_to(self, index):
        allowed, reason = self._can_enter_stage(index)
        if not allowed:
            self.statusBar().showMessage(reason)
            return
        self.tabs.setCurrentIndex(index)
        self._sync_navigation_selection(index)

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

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setOrganizationName("AwaveSQ")
    app.setApplicationName("AwaveSQ")
    win = Window()
    win.show()
    sys.exit(app.exec())
