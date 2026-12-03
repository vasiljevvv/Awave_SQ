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