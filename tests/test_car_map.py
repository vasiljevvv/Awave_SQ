import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from awavesq.car_map import CarSpeakerMap


def test_default_vehicle_map_has_expected_speaker_positions():
    assert set(CarSpeakerMap.SPEAKERS) == {"wide_l", "wide_r", "mid_l", "mid_r", "rear_l", "rear_r", "sub"}
    assert CarSpeakerMap.SPEAKERS["wide_l"][0] == "Широкополосник — левый"
    assert CarSpeakerMap.SPEAKERS["wide_r"][0] == "Широкополосник — правый"
    assert CarSpeakerMap.SPEAKERS["mid_l"][0] == "Мидбас — левый"
    assert CarSpeakerMap.SPEAKERS["mid_r"][0] == "Мидбас — правый"
    assert CarSpeakerMap.SPEAKERS["sub"][0] == "Сабвуфер"


def test_left_and_right_speaker_markers_are_mirrored():
    speakers = CarSpeakerMap.SPEAKERS
    assert speakers["wide_l"][1] < speakers["wide_r"][1]
    assert speakers["mid_l"][1] < speakers["mid_r"][1]
    assert speakers["sub"][1] == 0.5



def test_car_map_paint_event_renders_without_python_override_error():
    app = QApplication.instance() or QApplication([])
    widget = CarSpeakerMap()
    widget.resize(420, 620)
    widget.show()
    app.processEvents()
    image = QImage(420, 620, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    try:
        widget.render(painter)
    finally:
        painter.end()
    assert not image.isNull()
    assert set(widget._points) == set(CarSpeakerMap.SPEAKERS)
    widget.close()
