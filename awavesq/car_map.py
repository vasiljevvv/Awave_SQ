from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget


class CarSpeakerMap(QWidget):
    """Clickable top-view schematic with front stage, configurable rear fill and subwoofer."""

    speakerSelected = Signal(str)

    SPEAKERS = {
        "wide_l": ("Широкополосник — левый", 0.325, 0.205),
        "wide_r": ("Широкополосник — правый", 0.675, 0.205),
        "mid_l": ("Мидбас — левый", 0.205, 0.405),
        "mid_r": ("Мидбас — правый", 0.795, 0.405),
        "rear_l": ("Тыловой динамик — левый (положение условное)", 0.205, 0.690),
        "rear_r": ("Тыловой динамик — правый (положение условное)", 0.795, 0.690),
        "sub": ("Сабвуфер", 0.500, 0.835),
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(330, 470)
        self.setMaximumWidth(540)
        self.setMouseTracking(True)
        self.selected_id = None
        self._points = {}

    def set_selected(self, speaker_id: str | None):
        self.selected_id = speaker_id if speaker_id in self.SPEAKERS else None
        self.update()

    def _layout(self):
        w, h = self.width(), self.height()
        car_w = min(w * 0.60, h * 0.50)
        car_h = min(h * 0.91, car_w * 2.05)
        x = (w - car_w) / 2
        y = (h - car_h) / 2
        return QRectF(x, y, car_w, car_h)

    def paintEvent(self, event):
        # Speaker marker positions are normalized to the widget dimensions.
        # Define both dimensions here; _layout() has its own local variables.
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#101720"))
        bounds = self._layout()
        x, y, cw, ch = bounds.x(), bounds.y(), bounds.width(), bounds.height()

        # Vehicle body, glass and cabin.
        body_path = QPainterPath()
        body_path.addRoundedRect(bounds, cw * 0.20, cw * 0.20)
        body_grad = QLinearGradient(x, y, x + cw, y + ch)
        body_grad.setColorAt(0.0, QColor("#68798b"))
        body_grad.setColorAt(0.48, QColor("#202c39"))
        body_grad.setColorAt(1.0, QColor("#526477"))
        p.setPen(QPen(QColor("#aab8c7"), 2))
        p.setBrush(QBrush(body_grad))
        p.drawPath(body_path)

        glass = QRectF(x + cw * .12, y + ch * .105, cw * .76, ch * .77)
        p.setPen(QPen(QColor("#91a4b8"), 1.2))
        p.setBrush(QColor("#182532"))
        p.drawRoundedRect(glass, cw * .13, cw * .13)

        # Front windscreen and dashboard.
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#293b4d"))
        p.drawRoundedRect(QRectF(x + cw*.16, y + ch*.11, cw*.68, ch*.14), cw*.08, cw*.08)
        p.setBrush(QColor("#0c1722"))
        p.drawRoundedRect(QRectF(x + cw*.20, y + ch*.245, cw*.60, ch*.055), 7, 7)

        # Seats and centre console.
        seat_pen = QPen(QColor("#536577"), 1.2)
        p.setPen(seat_pen)
        p.setBrush(QColor("#263746"))
        for sx in (x + cw*.20, x + cw*.56):
            p.drawRoundedRect(QRectF(sx, y + ch*.34, cw*.24, ch*.22), 12, 12)
            p.drawRoundedRect(QRectF(sx + cw*.015, y + ch*.29, cw*.21, ch*.09), 10, 10)
            p.drawRoundedRect(QRectF(sx, y + ch*.62, cw*.24, ch*.16), 10, 10)
        p.setPen(QPen(QColor("#718294"), 1))
        p.setBrush(QColor("#1a2632"))
        p.drawRoundedRect(QRectF(x + cw*.43, y + ch*.31, cw*.14, ch*.42), 8, 8)
        # Steering wheel, on the left side in this top-view orientation.
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#91a2b3"), 3))
        p.drawEllipse(QPointF(x + cw*.32, y + ch*.31), cw*.075, cw*.075)
        # Rear bench and luggage area.
        p.setBrush(QColor("#243543"))
        p.setPen(QPen(QColor("#718294"), 1.2))
        p.drawRoundedRect(QRectF(x + cw*.15, y + ch*.79, cw*.70, ch*.065), 8, 8)
        p.setPen(QPen(QColor("#65798d"), 1))
        p.drawLine(QPointF(x + cw*.13, y + ch*.865), QPointF(x + cw*.87, y + ch*.865))

        # Mirrors and front/rear orientation.
        p.setBrush(QColor("#526477"))
        p.setPen(QPen(QColor("#aab8c7"), 1))
        p.drawRoundedRect(QRectF(x - cw*.055, y + ch*.22, cw*.11, ch*.055), 5, 5)
        p.drawRoundedRect(QRectF(x + cw*.945, y + ch*.22, cw*.11, ch*.055), 5, 5)
        p.setPen(QPen(QColor("#dce6ef"), 1))
        p.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
        p.drawText(QRectF(x, y + 3, cw, 18), Qt.AlignmentFlag.AlignCenter, "ПЕРЕД АВТОМОБИЛЯ")

        self._points = {}
        for sid, (label, nx, ny) in self.SPEAKERS.items():
            cx, cy = w * nx, h * ny
            radius = max(11.0, min(w, h) * .027)
            self._points[sid] = (QPointF(cx, cy), radius + 10)
            selected = sid == self.selected_id
            color = QColor("#48caff") if selected else QColor("#1d9fe4")
            p.setPen(QPen(QColor("#9be8ff") if selected else QColor("#4cc8ff"), 2.2))
            p.setBrush(QColor(25, 143, 213, 65))
            p.drawEllipse(QPointF(cx, cy), radius + 8, radius + 8)
            p.setBrush(QColor("#09253a"))
            p.drawEllipse(QPointF(cx, cy), radius, radius)
            p.setBrush(color)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(cx, cy), radius * .42, radius * .42)

            # Label sits outside the body where possible.
            short_label = {
                "wide_l": "Ширик L", "wide_r": "Ширик R",
                "mid_l": "Мидбас L", "mid_r": "Мидбас R",
                "rear_l": "Тыл L", "rear_r": "Тыл R", "sub": "Сабвуфер",
            }[sid]
            if sid.endswith("_l"):
                label_rect = QRectF(3, cy - 13, max(62, x - 10), 26)
                alignment = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            elif sid.endswith("_r"):
                label_rect = QRectF(x + cw + 8, cy - 13, max(62, w - (x + cw + 10)), 26)
                alignment = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            else:
                label_rect = QRectF(w*.25, cy + radius + 7, w*.50, 22)
                alignment = Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter
            p.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
            p.setPen(QColor("#eaf5ff"))
            p.drawText(label_rect, alignment, short_label)

        p.end()

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(event)
        point = event.position()
        for sid, (center, hit_radius) in self._points.items():
            if (point - center).manhattanLength() <= hit_radius * 1.4:
                self.set_selected(sid)
                self.speakerSelected.emit(sid)
                return
        super().mousePressEvent(event)
