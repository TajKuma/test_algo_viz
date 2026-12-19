"""Éléments d'interface réutilisables du mode Aventure : étoiles, jauge d'énergie, cartes."""

from __future__ import annotations

import math
from typing import Callable, Optional

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

GOLD = QColor("#fbbf24")
EMPTY = QColor("#2b3148")


def star_polygon(center: QPointF, radius: float) -> QPolygonF:
    points = []
    for i in range(10):
        r = radius if i % 2 == 0 else radius * 0.46
        angle = -math.pi / 2 + i * math.pi / 5
        points.append(QPointF(center.x() + r * math.cos(angle), center.y() + r * math.sin(angle)))
    return QPolygonF(points)


def draw_stars(painter: QPainter, rect: QRectF, earned: int, total: int = 3, scale: Optional[list] = None) -> None:
    """Dessine ``total`` étoiles dans ``rect`` ; les ``earned`` premières sont dorées (``scale`` : taille animée)."""
    size = min(rect.height(), rect.width() / total)
    x0 = rect.center().x() - size * total / 2
    painter.setPen(Qt.NoPen)
    for i in range(total):
        k = scale[i] if scale else 1.0
        center = QPointF(x0 + size * (i + 0.5), rect.center().y())
        if i < earned:
            painter.setBrush(GOLD)
            painter.drawPolygon(star_polygon(center, size * 0.46 * k))
        else:
            painter.setBrush(EMPTY)
            painter.drawPolygon(star_polygon(center, size * 0.42))


class StarsWidget(QWidget):
    """Trois étoiles qui apparaissent l'une après l'autre (avec un petit rebond)."""

    starShown = Signal(int)

    def __init__(self, size: int = 56) -> None:
        super().__init__()
        self.earned = 0
        self._scale = [1.0, 1.0, 1.0]  # 0 = pas encore apparue
        self._current = -1
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self.setFixedSize(size * 3 + 10, size + 6)

    @property
    def animating(self) -> bool:
        return self._timer.isActive()

    def show_earned(self, earned: int, animate: bool = True) -> None:
        self.earned = earned
        self._timer.stop()
        if animate and earned:
            self._scale = [0.0, 0.0, 0.0]
            self._current, self._phase = 0, 0.0
            self.starShown.emit(0)
            self._timer.start()
        else:
            self._scale = [1.0, 1.0, 1.0]
        self.update()

    def _tick(self) -> None:
        self._phase += 0.07
        t = min(self._phase, 1.0)
        self._scale[self._current] = max(0.01, 1.0 + 0.5 * math.sin(math.pi * t)) if t < 1 else 1.0
        if t >= 1.0:
            self._current += 1
            self._phase = 0.0
            if self._current >= self.earned:
                self._timer.stop()
            else:
                self.starShown.emit(self._current)
        self.update()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        # Une étoile gagnée mais pas encore révélée reste vide (échelle 0 -> dessinée comme vide).
        shown = sum(1 for i in range(self.earned) if self._scale[i] > 0)
        scale = [s if s > 0 else 1.0 for s in self._scale]
        draw_stars(p, QRectF(self.rect()), shown if shown else 0, 3, scale)


class EnergyBar(QWidget):
    """Jauge d'énergie du coureur ; « ∞ » quand la réserve est illimitée."""

    def __init__(self) -> None:
        super().__init__()
        self.maximum: Optional[int] = None
        self.value = 0.0
        self.spent = 0.0
        self.setFixedHeight(34)
        self.setMinimumWidth(160)

    def configure(self, maximum: Optional[int]) -> None:
        self.maximum = maximum
        self.value = float(maximum or 0)
        self.spent = 0.0
        self.update()

    def set_value(self, value: float) -> None:
        self.value = max(0.0, value)
        self.update()

    def set_spent(self, spent: float) -> None:
        self.spent = spent
        self.update()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        bar = QRectF(0, 18, self.width(), 10)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#2b3148"))
        p.drawRoundedRect(bar, 5, 5)
        font = QFont(self.font())
        font.setPixelSize(11)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor("#8c94ab"))
        if self.maximum is None:
            p.drawText(QRectF(0, 0, self.width(), 16), Qt.AlignLeft, f"ÉNERGIE  ∞   ·   dépensée : {int(self.spent)}")
            grad = QLinearGradient(0, 0, self.width(), 0)
            grad.setColorAt(0, QColor("#7c5cff"))
            grad.setColorAt(1, QColor("#22d3ee"))
            p.setPen(Qt.NoPen)
            p.setBrush(grad)
            p.setOpacity(0.35)
            p.drawRoundedRect(bar, 5, 5)
            return
        ratio = self.value / self.maximum if self.maximum else 0
        p.drawText(QRectF(0, 0, self.width(), 16), Qt.AlignLeft, f"ÉNERGIE  {int(round(self.value))} / {self.maximum}")
        color = QColor("#34d399") if ratio > 0.4 else QColor("#fbbf24") if ratio > 0.15 else QColor("#fb4d6d")
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        p.drawRoundedRect(QRectF(0, 18, max(10.0, self.width() * ratio), 10), 5, 5)


class Card(QWidget):
    """Base des cartes cliquables : survol animé et signal ``clicked``."""

    clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.hover = 0.0
        self.enabled_card = True
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._anim)
        self._target = 0.0

    def _anim(self) -> None:
        self.hover += (self._target - self.hover) * 0.3
        if abs(self._target - self.hover) < 0.02:
            self.hover = self._target
            self._timer.stop()
        self.update()

    def enterEvent(self, _e) -> None:
        self._target = 1.0 if self.enabled_card else 0.0
        self._timer.start()
        if self.enabled_card:
            self.setCursor(Qt.PointingHandCursor)

    def leaveEvent(self, _e) -> None:
        self._target = 0.0
        self._timer.start()

    def mouseReleaseEvent(self, e) -> None:
        if e.button() == Qt.LeftButton and self.enabled_card and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()


def rounded(rect: QRectF, radius: float) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    return path
