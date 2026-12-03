"""Visual design tokens and Qt stylesheet for the AwaveSQ dark workspace."""

DARK_THEME = r"""
* { font-family: "Segoe UI", "Arial", sans-serif; }
QMainWindow, QWidget { background: #0b1118; color: #e6edf5; font-size: 9pt; }
QMainWindow { background: #080e14; }
QFrame#sidebar { background: #0d151e; border: 1px solid #1d2b38; border-radius: 12px; }
QFrame#brandMark { background: #102b3b; border: 1px solid #1d607d; border-radius: 10px; }
QFrame#topbar { background: #0e1721; border: 1px solid #1d2b38; border-radius: 12px; }
QFrame#workspaceCard, QFrame#frequencyPanel, QFrame#card {
    background: #101b26; border: 1px solid #223343; border-radius: 12px;
}
QFrame#frequencyPanel { padding: 2px; }
QLabel { background: transparent; color: #dce6ef; }
QLabel#eyebrow { color: #7f9aaf; font-size: 8pt; font-weight: 700; letter-spacing: 1px; }
QLabel#pageTitle { color: #f3f7fb; font-size: 17pt; font-weight: 700; }
QLabel#muted { color: #8da1b3; }
QLabel#metricValue { color: #f1f6fa; font-size: 14pt; font-weight: 700; }
QPushButton {
    background: #172635; color: #dbe8f2; border: 1px solid #2a4052;
    border-radius: 8px; padding: 8px 11px; font-weight: 600; min-height: 22px;
}
QPushButton:hover { background: #20374a; border-color: #3b7899; }
QPushButton:pressed { background: #102b3c; border-color: #36b5e7; }
QPushButton:focus { border: 1px solid #39b9e8; }
QPushButton:disabled { background: #121b24; color: #627587; border-color: #1d2a35; }
QPushButton[role="primary"] {
    background: #087da8; color: #ffffff; border: 1px solid #18a4d5;
}
QPushButton[role="primary"]:hover { background: #0996c8; }
QPushButton[nav="true"] {
    text-align: left; background: transparent; color: #9eb0c0;
    border: 1px solid transparent; border-radius: 8px; padding: 10px 12px;
    min-height: 24px; font-weight: 600;
}
QPushButton[nav="true"]:hover { background: #142432; color: #e7f2f8; }
QPushButton[nav="true"]:checked {
    background: #102c3c; color: #65d1fa; border: 1px solid #20516a;
}
QPushButton[quiet="true"] { background: transparent; border-color: #293b4a; color: #a9bac8; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTableWidget, QTabWidget::pane {
    background: #0d1822; color: #e0eaf2; border: 1px solid #2a3c4c;
    border-radius: 7px; padding: 6px; selection-background-color: #14516d;
}
QComboBox QAbstractItemView { background: #101b26; color: #e0eaf2; selection-background-color: #14516d; }
QGroupBox { border: 1px solid #263a4b; border-radius: 9px; margin-top: 12px; padding: 10px; font-weight: 700; color: #a8c0d2; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: #0b141d; width: 9px; margin: 2px; border-radius: 4px; }
QScrollBar::handle:vertical { background: #30495d; min-height: 28px; border-radius: 4px; }
QScrollBar::handle:vertical:hover { background: #42677f; }
QSplitter::handle { background: #1a2a37; }
QStatusBar { background: #0c151e; color: #8da1b3; border-top: 1px solid #1d2b38; }
QToolBar { background: transparent; border: none; spacing: 3px; }
QToolButton { background: #172635; color: #c9d8e4; border: 1px solid #2a4052; border-radius: 6px; padding: 4px; }
QToolButton:hover { background: #20374a; }
"""
