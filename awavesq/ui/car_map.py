from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen,
)
from PySide6.QtWidgets import QWidget


class CarSpeakerMap(QWidget):
    """Interactive, detailed top-view vehicle model with selectable speaker locations.

    The body is deliberately drawn as a recognizable passenger-car silhouette
    rather than a rectangular placeholder. Hotspots are positioned relative to
    the vehicle geometry so the model scales cleanly with the widget.
    """

    speakerSelected = Signal(str)

    SPEAKERS = {
        "wide_l": ("Широкополосник — левый", 0.365, 0.205),
        "wide_r": ("Широкополосник — правый", 0.635, 0.205),
        "mid_l": ("Мидбас — левый", 0.205, 0.405),
        "mid_r": ("Мидбас — правый", 0.795, 0.405),
        "rear_l": ("Тыловой динамик — левый (положение условное)", 0.205, 0.690),
        "rear_r": ("Тыловой динамик — правый (положение условное)", 0.795, 0.690),
        "sub": ("Сабвуфер", 0.500, 0.835),
    }

    SHORT_LABELS = {
        "wide_l": "ШИРИК L", "wide_r": "ШИРИК R",
        "mid_l": "МИДБАС L", "mid_r": "МИДБАС R",
        "rear_l": "ТЫЛ L", "rear_r": "ТЫЛ R", "sub": "САБВУФЕР",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(360, 500)
        self.setMaximumWidth(620)
        self.setMouseTracking(True)
        self.setToolTip("Нажмите на маркер динамика, чтобы выбрать его.")
        self.selected_id: str | None = None
        self.hovered_id: str | None = None
        self._points: dict[str, tuple[QPointF, float]] = {}

    def set_selected(self, speaker_id: str | None):
        self.selected_id = speaker_id if speaker_id in self.SPEAKERS else None
        self.update()

    def _layout(self) -> QRectF:
        w, h = float(self.width()), float(self.height())
        # Leave room for labels on both sides and for the front/rear captions.
        car_w = min(w * 0.70, h * 0.43)
        car_h = min(h * 0.86, car_w * 2.08)
        return QRectF((w - car_w) / 2.0, (h - car_h) / 2.0 + 5.0, car_w, car_h)

    @staticmethod
    def _rounded_path(points: list[QPointF]) -> QPainterPath:
        path = QPainterPath()
        path.moveTo(points[0])
        for point in points[1:]:
            path.lineTo(point)
        path.closeSubpath()
        return path

    def _draw_wheel(self, p: QPainter, x: float, y: float, width: float, height: float):
        tire = QRectF(x, y, width, height)
        p.setPen(QPen(QColor("#05090e"), 1.4))
        p.setBrush(QColor("#090e14"))
        p.drawRoundedRect(tire, width * .28, width * .28)
        inner = tire.adjusted(width * .20, height * .10, -width * .20, -height * .10)
        p.setPen(QPen(QColor("#536273"), 1.0))
        p.setBrush(QColor("#273544"))
        p.drawRoundedRect(inner, width * .22, width * .22)
        p.setPen(QPen(QColor("#8493a3"), .8))
        p.drawLine(
            QPointF(inner.center().x(), inner.top() + 2),
            QPointF(inner.center().x(), inner.bottom() - 2),
        )

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.fillRect(self.rect(), QColor("#101821"))

        bounds = self._layout()
        x, y, cw, ch = bounds.x(), bounds.y(), bounds.width(), bounds.height()

        # Subtle floor/grid gives the car a clear visual frame without competing
        # with the selected speaker markers.
        p.setPen(QPen(QColor(102, 132, 158, 28), 1, Qt.PenStyle.DotLine))
        for gx in range(1, 8):
            xx = self.width() * gx / 8
            p.drawLine(QPointF(xx, 18), QPointF(xx, self.height() - 18))
        for gy in range(1, 10):
            yy = self.height() * gy / 10
            p.drawLine(QPointF(8, yy), QPointF(self.width() - 8, yy))

        # Wheels are behind the body shell.
        wheel_w, wheel_h = cw * .115, ch * .135
        for wy in (y + ch * .235, y + ch * .655):
            self._draw_wheel(p, x - wheel_w * .34, wy, wheel_w, wheel_h)
            self._draw_wheel(p, x + cw - wheel_w * .66, wy, wheel_w, wheel_h)

        # A tapered hatchback/sedan body with shoulders, hood and rear quarter.
        body_points = [
            QPointF(x + cw*.50, y),
            QPointF(x + cw*.73, y + ch*.035),
            QPointF(x + cw*.88, y + ch*.115),
            QPointF(x + cw*.96, y + ch*.245),
            QPointF(x + cw*.985, y + ch*.405),
            QPointF(x + cw*.96, y + ch*.675),
            QPointF(x + cw*.88, y + ch*.855),
            QPointF(x + cw*.72, y + ch*.965),
            QPointF(x + cw*.50, y + ch),
            QPointF(x + cw*.28, y + ch*.965),
            QPointF(x + cw*.12, y + ch*.855),
            QPointF(x + cw*.04, y + ch*.675),
            QPointF(x + cw*.015, y + ch*.405),
            QPointF(x + cw*.04, y + ch*.245),
            QPointF(x + cw*.12, y + ch*.115),
            QPointF(x + cw*.27, y + ch*.035),
        ]
        body = self._rounded_path(body_points)
        body_gradient = QLinearGradient(x, y, x + cw, y + ch)
        body_gradient.setColorAt(0.0, QColor("#8294a7"))
        body_gradient.setColorAt(.22, QColor("#405367"))
        body_gradient.setColorAt(.52, QColor("#263646"))
        body_gradient.setColorAt(.80, QColor("#3b4e61"))
        body_gradient.setColorAt(1.0, QColor("#7a8da0"))
        p.setPen(QPen(QColor("#b8c8d7"), 2.0))
        p.setBrush(QBrush(body_gradient))
        p.drawPath(body)

        # Outer shoulder / stamped body line.
        shoulder = QPainterPath()
        shoulder.moveTo(x + cw*.105, y + ch*.19)
        shoulder.cubicTo(x + cw*.045, y + ch*.38, x + cw*.06, y + ch*.70, x + cw*.15, y + ch*.84)
        shoulder.moveTo(x + cw*.895, y + ch*.19)
        shoulder.cubicTo(x + cw*.955, y + ch*.38, x + cw*.94, y + ch*.70, x + cw*.85, y + ch*.84)
        p.setPen(QPen(QColor(205, 221, 235, 105), 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(shoulder)

        # Front bumper, headlights and bonnet.
        p.setPen(QPen(QColor("#c6d3df"), 1.0))
        p.setBrush(QColor("#253443"))
        p.drawRoundedRect(QRectF(x + cw*.27, y + ch*.018, cw*.46, ch*.045), cw*.06, ch*.025)
        for side in (0, 1):
            hx = x + cw*(.13 if side == 0 else .72)
            p.setPen(QPen(QColor("#dce8f1"), .8))
            p.setBrush(QColor("#d5e5ee"))
            p.drawRoundedRect(QRectF(hx, y + ch*.075, cw*.15, ch*.035), 5, 5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#f3d9a1"))
            p.drawRoundedRect(QRectF(hx + cw*.018, y + ch*.082, cw*.10, ch*.012), 3, 3)
        p.setPen(QPen(QColor("#9aabba"), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(x + cw*.18, y + ch*.075, cw*.64, ch*.18), 5*16, 170*16)

        # Windscreen and rear glass: curved trapezoids make orientation obvious.
        wind = self._rounded_path([
            QPointF(x + cw*.245, y + ch*.155), QPointF(x + cw*.755, y + ch*.155),
            QPointF(x + cw*.835, y + ch*.325), QPointF(x + cw*.165, y + ch*.325),
        ])
        p.setPen(QPen(QColor("#a8c0d2"), 1.5))
        glass_gradient = QLinearGradient(x, y + ch*.15, x + cw, y + ch*.33)
        glass_gradient.setColorAt(0, QColor("#132c3d"))
        glass_gradient.setColorAt(.5, QColor("#38566a"))
        glass_gradient.setColorAt(1, QColor("#152b3c"))
        p.setBrush(QBrush(glass_gradient))
        p.drawPath(wind)
        p.setPen(QPen(QColor(218, 237, 248, 90), 1.0))
        p.drawLine(QPointF(x + cw*.28, y + ch*.18), QPointF(x + cw*.72, y + ch*.18))

        # Cabin roof and side windows.
        roof = QRectF(x + cw*.205, y + ch*.335, cw*.59, ch*.39)
        p.setPen(QPen(QColor("#9aafc0"), 1.5))
        roof_gradient = QLinearGradient(roof.topLeft(), roof.bottomRight())
        roof_gradient.setColorAt(0, QColor("#526a7d"))
        roof_gradient.setColorAt(.5, QColor("#31485b"))
        roof_gradient.setColorAt(1, QColor("#1d3040"))
        p.setBrush(QBrush(roof_gradient))
        p.drawRoundedRect(roof, cw*.11, cw*.11)

        # Side windows and pillars.
        p.setPen(QPen(QColor("#9eb6c8"), 1.0))
        p.setBrush(QColor("#183143"))
        p.drawRoundedRect(QRectF(x + cw*.075, y + ch*.335, cw*.12, ch*.385), cw*.035, cw*.035)
        p.drawRoundedRect(QRectF(x + cw*.805, y + ch*.335, cw*.12, ch*.385), cw*.035, cw*.035)
        p.setPen(QPen(QColor("#8299ab"), 1.2))
        p.drawLine(QPointF(x + cw*.20, y + ch*.335), QPointF(x + cw*.20, y + ch*.725))
        p.drawLine(QPointF(x + cw*.80, y + ch*.335), QPointF(x + cw*.80, y + ch*.725))

        # Seats, headrests and center console, clearly visible through the roof.
        p.setPen(QPen(QColor("#899bad"), 1.0))
        p.setBrush(QColor("#273b4d"))
        for sx in (x + cw*.285, x + cw*.545):
            p.drawRoundedRect(QRectF(sx, y + ch*.39, cw*.17, ch*.135), cw*.035, cw*.035)
            p.drawRoundedRect(QRectF(sx + cw*.025, y + ch*.355, cw*.12, ch*.065), cw*.025, cw*.025)
            p.drawRoundedRect(QRectF(sx, y + ch*.555, cw*.17, ch*.125), cw*.035, cw*.035)
        p.setPen(QPen(QColor("#a1b3c2"), 1.0))
        p.setBrush(QColor("#182a39"))
        p.drawRoundedRect(QRectF(x + cw*.465, y + ch*.365, cw*.07, ch*.34), cw*.025, cw*.025)
        # Steering wheel on the left side in this top-view illustration.
        p.setPen(QPen(QColor("#c1d0dc"), 2.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(x + cw*.37, y + ch*.345), cw*.045, cw*.025)

        # Rear bench, parcel shelf and tail lamps.
        p.setPen(QPen(QColor("#91a4b5"), 1.0))
        p.setBrush(QColor("#293d4e"))
        p.drawRoundedRect(QRectF(x + cw*.25, y + ch*.735, cw*.50, ch*.09), cw*.035, cw*.035)
        p.setPen(QPen(QColor("#e4c2b7"), 1.0))
        p.setBrush(QColor("#b45d5b"))
        p.drawRoundedRect(QRectF(x + cw*.12, y + ch*.91, cw*.17, ch*.035), 4, 4)
        p.drawRoundedRect(QRectF(x + cw*.71, y + ch*.91, cw*.17, ch*.035), 4, 4)
        p.setPen(QPen(QColor("#c0ccd7"), 1.0))
        p.setBrush(QColor("#263848"))
        p.drawRoundedRect(QRectF(x + cw*.30, y + ch*.965, cw*.40, ch*.022), 4, 4)

        # Mirrors, door handles and front/rear labels.
        p.setPen(QPen(QColor("#b9c9d6"), 1.0))
        p.setBrush(QColor("#667d90"))
        p.drawRoundedRect(QRectF(x - cw*.065, y + ch*.235, cw*.13, ch*.052), cw*.04, cw*.04)
        p.drawRoundedRect(QRectF(x + cw*.935, y + ch*.235, cw*.13, ch*.052), cw*.04, cw*.04)
        p.setPen(QPen(QColor("#d8e5ee"), .9))
        p.setBrush(QColor("#9fb1bf"))
        for yy in (y + ch*.435, y + ch*.665):
            p.drawRoundedRect(QRectF(x + cw*.035, yy, cw*.045, ch*.018), 2, 2)
            p.drawRoundedRect(QRectF(x + cw*.92, yy, cw*.045, ch*.018), 2, 2)

        p.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
        p.setPen(QColor("#d9e7f2"))
        p.drawText(QRectF(x, y - 18, cw, 16), Qt.AlignmentFlag.AlignCenter, "ПЕРЕД")
        p.drawText(QRectF(x, y + ch + 3, cw, 16), Qt.AlignmentFlag.AlignCenter, "ЗАДНЯЯ ЧАСТЬ")

        # Clickable speaker locations. Each marker has a compact speaker glyph,
        # hover state and a larger hit target; labels remain outside the body.
        self._points = {}
        for sid, (label, nx, ny) in self.SPEAKERS.items():
            cx, cy = x + cw*nx, y + ch*ny
            center = QPointF(cx, cy)
            radius = max(10.0, min(cw, ch) * .026)
            self._points[sid] = (center, radius + 12.0)
            selected = sid == self.selected_id
            hovered = sid == self.hovered_id
            accent = QColor("#62e0ff") if selected else QColor("#ffcf72") if hovered else QColor("#36b8ed")
            outer = radius + (7 if selected or hovered else 4)
            p.setPen(QPen(QColor(190, 239, 255, 220) if selected else QColor(113, 207, 240, 190), 1.6))
            p.setBrush(QColor(13, 35, 51, 225))
            p.drawEllipse(center, outer, outer)
            p.setPen(QPen(accent, 1.5))
            p.setBrush(QColor(17, 74, 101, 235))
            p.drawEllipse(center, radius, radius)
            p.setPen(QPen(accent, 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(center, radius*.52, radius*.52)
            p.drawLine(QPointF(cx-radius*.35, cy), QPointF(cx+radius*.35, cy))
            p.drawLine(QPointF(cx, cy-radius*.35), QPointF(cx, cy+radius*.35))

            short = self.SHORT_LABELS[sid]
            p.setFont(QFont("Segoe UI", 7, QFont.Weight.Bold))
            p.setPen(QColor("#eaf5fb"))
            if sid.endswith("_l"):
                rect = QRectF(4, cy - 11, max(52, x - 15), 22)
                align = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            elif sid.endswith("_r"):
                rect = QRectF(x + cw + 13, cy - 11, max(52, self.width() - x - cw - 17), 22)
                align = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            else:
                rect = QRectF(self.width()*.28, cy + radius + 7, self.width()*.44, 18)
                align = Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter
            p.drawText(rect, align, short)

        p.end()

    def mouseMoveEvent(self, event):
        point = event.position()
        hovered = None
        for sid, (center, hit_radius) in self._points.items():
            if (point - center).manhattanLength() <= hit_radius * 1.25:
                hovered = sid
                break
        if hovered != self.hovered_id:
            self.hovered_id = hovered
            self.setCursor(Qt.CursorShape.PointingHandCursor if hovered else Qt.CursorShape.ArrowCursor)
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self.hovered_id = None
        self.unsetCursor()
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(event)
        point = event.position()
        for sid, (center, hit_radius) in self._points.items():
            if (point - center).manhattanLength() <= hit_radius * 1.25:
                self.set_selected(sid)
                self.speakerSelected.emit(sid)
                return
        super().mousePressEvent(event)
