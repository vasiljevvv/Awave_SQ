"""AwaveSQ Qt application composition root.

Workflow behavior lives in focused UI controller mixins; numerical algorithms
and persistence services are implemented in independent awavesq modules.
"""
import sys

import numpy as np
import matplotlib
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QApplication, QFrame, QLabel, QMainWindow, QPushButton, QScrollArea,
    QSizePolicy, QTabWidget, QVBoxLayout,
)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure

matplotlib.rcParams["font.family"] = "DejaVu Sans"
matplotlib.rcParams["axes.unicode_minus"] = False

from awavesq.infrastructure.bootstrap import build_calibration_service, build_export_service, build_measurement_service, build_project_service
from awavesq.application.tuning_assistant import evaluate_tuning_workflow
from awavesq.ui.shell import build_main_shell
from awavesq.ui.frequency_plot import configure_frequency_plot
from awavesq.ui.project_controller import ProjectControllerMixin
from awavesq.ui.speaker_controller import SpeakerControllerMixin
from awavesq.ui.level_alignment_controller import LevelAlignmentControllerMixin
from awavesq.ui.phase_controller import PhaseControllerMixin
from awavesq.ui.measurement_controller import MeasurementControllerMixin
from awavesq.ui.eq_controller import EqControllerMixin
from awavesq.ui.validation_controller import ValidationControllerMixin


class Window(ValidationControllerMixin, EqControllerMixin, MeasurementControllerMixin, PhaseControllerMixin, LevelAlignmentControllerMixin, SpeakerControllerMixin, ProjectControllerMixin, QMainWindow):
    def __init__(self):
        super().__init__()
        self.measurement_service = build_measurement_service()
        self.project_service = build_project_service()
        self.calibration_service = build_calibration_service()
        self.export_service = build_export_service()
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
        self.project_data = self.project_service.get_current_project()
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


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setOrganizationName("AwaveSQ")
    app.setApplicationName("AwaveSQ")
    win = Window()
    win.show()
    sys.exit(app.exec())
