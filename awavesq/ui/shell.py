"""Modern dark application shell. Workflow logic remains in the application window."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy,
    QSplitter, QTabWidget, QVBoxLayout, QWidget, QStatusBar,
)

from awavesq.ui.theme import DARK_THEME


def _label(text: str, object_name: str = "") -> QLabel:
    widget = QLabel(text)
    if object_name:
        widget.setObjectName(object_name)
    return widget


def build_main_shell(window) -> None:
    """Build the new workspace shell and expose compatibility references.

    Existing workflow pages and their signal handlers remain owned by Window;
    this function only composes the navigation, header, tab stack and plot dock.
    """
    window.setStyleSheet(DARK_THEME)

    root = QWidget()
    outer = QHBoxLayout(root)
    outer.setContentsMargins(12, 12, 12, 10)
    outer.setSpacing(12)

    sidebar = QFrame()
    sidebar.setObjectName("sidebar")
    sidebar.setMinimumWidth(204)
    sidebar.setMaximumWidth(236)
    side_layout = QVBoxLayout(sidebar)
    side_layout.setContentsMargins(13, 14, 13, 14)
    side_layout.setSpacing(9)

    brand_row = QHBoxLayout()
    mark = QFrame()
    mark.setObjectName("brandMark")
    mark.setFixedSize(42, 42)
    mark_layout = QVBoxLayout(mark)
    mark_layout.setContentsMargins(0, 0, 0, 0)
    mark_layout.addWidget(_label("A", "pageTitle"), 0, Qt.AlignmentFlag.AlignCenter)
    brand_text = QVBoxLayout()
    brand_text.setSpacing(0)
    brand_text.addWidget(_label("AWAVE", "eyebrow"))
    brand_text.addWidget(_label("SQ Studio", "pageTitle"))
    brand_row.addWidget(mark)
    brand_row.addLayout(brand_text, 1)
    side_layout.addLayout(brand_row)

    side_layout.addSpacing(9)
    side_layout.addWidget(_label("РАЗДЕЛЫ", "eyebrow"))
    window.nav_layout = QVBoxLayout()
    window.nav_layout.setContentsMargins(0, 2, 0, 0)
    window.nav_layout.setSpacing(4)
    side_layout.addLayout(window.nav_layout)

    side_layout.addSpacing(8)
    side_layout.addWidget(_label("ПОМОЩНИК", "eyebrow"))
    assistant = QFrame()
    assistant.setObjectName("workspaceCard")
    assistant_layout = QVBoxLayout(assistant)
    assistant_layout.setContentsMargins(11, 11, 11, 11)
    assistant_layout.setSpacing(8)
    window.assistant_status = _label("Проверка готовности проекта…", "muted")
    window.assistant_status.setWordWrap(True)
    assistant_layout.addWidget(window.assistant_status)
    window.assistant_action = QPushButton("Проверить следующий шаг")
    window.assistant_action.setProperty("role", "primary")
    window.assistant_action.clicked.connect(window._run_assistant_action)
    assistant_layout.addWidget(window.assistant_action)
    side_layout.addWidget(assistant)
    side_layout.addStretch(1)

    project_card = QFrame()
    project_card.setObjectName("workspaceCard")
    project_layout = QVBoxLayout(project_card)
    project_layout.setContentsMargins(10, 10, 10, 10)
    project_layout.setSpacing(5)
    project_layout.addWidget(_label("ТЕКУЩИЙ ПРОЕКТ", "eyebrow"))
    window.project_brief = _label("Проект не выбран", "muted")
    window.project_brief.setWordWrap(True)
    project_layout.addWidget(window.project_brief)
    side_layout.addWidget(project_card)
    side_layout.addWidget(_label("AWAVESQ  •  ВЕРСИЯ 0.9.2", "muted"))

    side_scroll = QScrollArea()
    side_scroll.setWidgetResizable(True)
    side_scroll.setFrameShape(QFrame.Shape.NoFrame)
    side_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    side_scroll.setWidget(sidebar)
    side_scroll.setMinimumWidth(204)
    side_scroll.setMaximumWidth(236)
    side_scroll.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
    outer.addWidget(side_scroll)

    workspace = QWidget()
    workspace_layout = QVBoxLayout(workspace)
    workspace_layout.setContentsMargins(0, 0, 0, 0)
    workspace_layout.setSpacing(10)

    topbar = QFrame()
    topbar.setObjectName("topbar")
    top_layout = QHBoxLayout(topbar)
    top_layout.setContentsMargins(16, 11, 16, 11)
    title_stack = QVBoxLayout()
    title_stack.setSpacing(2)
    title_stack.addWidget(_label("ИЗМЕРЕНИЕ И НАСТРОЙКА АВТОЗВУКА", "eyebrow"))
    window.workspace_heading = _label("Этап 01 · Проект", "pageTitle")
    title_stack.addWidget(window.workspace_heading)
    top_layout.addLayout(title_stack, 1)
    window.header_project = _label("Проект не выбран", "muted")
    window.header_project.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    top_layout.addWidget(window.header_project)
    window.plot_dock_toggle = QPushButton("Скрыть график")
    window.plot_dock_toggle.setProperty("quiet", "true")
    window.plot_dock_toggle.setCheckable(True)
    window.plot_dock_toggle.setChecked(False)
    window.plot_dock_toggle.setToolTip("Свернуть или вернуть панель графика АЧХ")
    top_layout.addWidget(window.plot_dock_toggle)
    workspace_layout.addWidget(topbar)

    window.tabs = QTabWidget()
    window.tabs.tabBar().hide()
    window.tabs.setDocumentMode(True)
    window.tabs.setMinimumWidth(0)
    window.tabs.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
    window.tabs.currentChanged.connect(window._update_workspace_heading)

    window._build_frequency_panel()
    window.workspace_splitter = QSplitter(Qt.Orientation.Horizontal)
    window.workspace_splitter.setChildrenCollapsible(False)
    window.workspace_splitter.setHandleWidth(7)
    window.workspace_splitter.addWidget(window.tabs)
    window.workspace_splitter.addWidget(window.frequency_panel)
    window.workspace_splitter.setStretchFactor(0, 6)
    window.workspace_splitter.setStretchFactor(1, 5)
    window.workspace_splitter.setSizes([650, 540])
    workspace_layout.addWidget(window.workspace_splitter, 1)
    window.plot_dock_toggle.toggled.connect(
        lambda hidden: (
            window.frequency_panel.setVisible(not hidden),
            window.plot_dock_toggle.setText("Показать график" if hidden else "Скрыть график"),
        )
    )

    outer.addWidget(workspace, 1)
    window.setCentralWidget(root)
    window.setStatusBar(QStatusBar())
    window.nav_buttons = []
