"""Offscreen Qt startup/render smoke test; no audio hardware is touched."""
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QFont, QRawFont
from PySide6.QtWidgets import QApplication, QFrame, QLabel

from main import Window


def test_main_window_constructs_and_renders_offscreen(monkeypatch):
    app = QApplication.instance() or QApplication([])
    qt_font = QRawFont.fromFont(QFont("Arial"))
    assert qt_font.supportsCharacter(ord("А"))
    assert qt_font.supportsCharacter(ord("я"))
    from matplotlib import font_manager
    from matplotlib.ft2font import FT2Font
    mpl_font = FT2Font(font_manager.findfont("DejaVu Sans"))
    glyphs = mpl_font.get_charmap()
    assert ord("А") in glyphs and ord("я") in glyphs
    # Keep this a GUI smoke test: device discovery and physical audio are
    # tested separately and must not make CI depend on a sound device.
    monkeypatch.setattr(Window, "refresh_devices", lambda self: None)
    window = Window()
    try:
        assert window.findChild(QFrame, "sidebar") is not None
        assert window.findChild(QFrame, "topbar") is not None
        assert window.findChild(QLabel, "pageTitle") is not None
        assert window.tabs.count() == 9
        assert len(window.nav_buttons) == 9
        window.show()
        app.processEvents()
        image = window.grab()
        assert not image.isNull()
        assert image.width() >= 640
        assert image.height() >= 440
        output = Path("artifacts") / "awavesq-ui-smoke.png"
        output.parent.mkdir(parents=True, exist_ok=True)
        assert image.save(str(output), "PNG")
        assert output.stat().st_size > 10000
    finally:
        window.close()
        app.processEvents()
