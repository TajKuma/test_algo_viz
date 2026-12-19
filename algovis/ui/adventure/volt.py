"""Volt, le robot-livreur : dessin partagé par le plateau de jeu, la boutique et l'écran de fin."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QRadialGradient

from algovis.game.shop import Skin, skin_of, DEFAULT_LOADOUT

DEFAULT_SKIN = skin_of(DEFAULT_LOADOUT)


def draw_volt(
    painter: QPainter,
    p: QPointF,
    u: float,
    skin: Skin = DEFAULT_SKIN,
    direction: float = 1.0,
    state: str = "run",
    pulse: float = 0.0,
) -> None:
    """Dessine Volt centré sur ``p`` ; ``u`` est sa taille en pixels, ``state`` : run | idle | arrived | stranded."""
    d = 1.0 if direction >= 0 else -1.0
    moving = state == "run"
    bob = math.sin(pulse * 14) * 0.03 * u if moving else 0.0
    cx, cy = p.x(), p.y() + bob
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(0, 0, 0, 90))  # ombre portée
    painter.drawEllipse(QPointF(p.x(), p.y() + 0.4 * u), 0.36 * u, 0.09 * u)

    for dx in (-0.2, 0.2):  # roues
        painter.setBrush(QColor("#1b2033"))
        painter.drawEllipse(QPointF(cx + dx * u, p.y() + 0.33 * u), 0.12 * u, 0.12 * u)
        painter.setBrush(QColor("#fbbf24"))
        painter.drawEllipse(QPointF(cx + dx * u, p.y() + 0.33 * u), 0.045 * u, 0.045 * u)

    # colis sur le dos (côté opposé au sens de la marche)
    pack = QRectF(cx - d * 0.52 * u - 0.15 * u, cy - 0.12 * u, 0.3 * u, 0.32 * u)
    painter.setBrush(QColor("#f59e0b"))
    painter.drawRoundedRect(pack, 0.04 * u, 0.04 * u)
    painter.setBrush(QColor("#b45309"))
    painter.drawRect(QRectF(pack.center().x() - 0.025 * u, pack.top(), 0.05 * u, pack.height()))

    body = QRectF(cx - 0.3 * u, cy - 0.12 * u, 0.6 * u, 0.46 * u)
    grad = QLinearGradient(body.topLeft(), body.bottomLeft())
    grad.setColorAt(0, QColor(skin.body_top))
    grad.setColorAt(1, QColor(skin.body_bottom))
    painter.setBrush(grad)
    painter.drawRoundedRect(body, 0.14 * u, 0.14 * u)
    painter.setBrush(QColor("#34d399") if state != "stranded" else QColor("#fb4d6d"))  # voyant de batterie
    painter.drawRoundedRect(QRectF(cx - 0.1 * u, cy + 0.08 * u, 0.2 * u, 0.07 * u), 0.03 * u, 0.03 * u)

    head = QRectF(cx - 0.27 * u, cy - 0.5 * u, 0.54 * u, 0.4 * u)
    painter.setBrush(QColor(skin.head))
    painter.drawRoundedRect(head, 0.14 * u, 0.14 * u)
    visor = head.adjusted(0.05 * u, 0.07 * u, -0.05 * u, -0.07 * u)
    painter.setBrush(QColor("#0e1018"))
    painter.drawRoundedRect(visor, 0.1 * u, 0.1 * u)

    eye = QColor("#fb4d6d") if state == "stranded" else QColor(skin.eye)
    shift = d * 0.035 * u
    for ex in (-0.1, 0.1):
        center = QPointF(cx + ex * u + shift, visor.center().y())
        glow = QRadialGradient(center, 0.13 * u)
        glow.setColorAt(0, QColor(eye.red(), eye.green(), eye.blue(), 150))
        glow.setColorAt(1, QColor(eye.red(), eye.green(), eye.blue(), 0))
        painter.setBrush(glow)
        painter.drawEllipse(center, 0.13 * u, 0.13 * u)
        painter.setBrush(eye)
        if state == "arrived":  # yeux rieurs
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(eye, max(1.5, 0.04 * u), Qt.SolidLine, Qt.RoundCap))
            painter.drawArc(QRectF(center.x() - 0.05 * u, center.y() - 0.03 * u, 0.1 * u, 0.08 * u), 0, 180 * 16)
            painter.setPen(Qt.NoPen)
        else:
            painter.drawEllipse(center, 0.045 * u, 0.055 * u)

    _antenna(painter, cx, head, u, skin, pulse)
    _hat(painter, cx, head, u, skin, d)
    painter.restore()


def _antenna(painter: QPainter, cx: float, head: QRectF, u: float, skin: Skin, pulse: float) -> None:
    if skin.hat in ("crown", "cap"):
        return  # l'accessoire occupe le dessus de la tête
    painter.setPen(QPen(QColor(skin.head), max(1.2, 0.03 * u)))
    painter.drawLine(QPointF(cx, head.top()), QPointF(cx, head.top() - 0.14 * u))
    painter.setPen(Qt.NoPen)
    tip = QColor("#fde047")
    tip.setAlpha(170 + int(80 * math.sin(pulse * 6)))
    painter.setBrush(tip)
    painter.drawEllipse(QPointF(cx, head.top() - 0.17 * u), 0.05 * u, 0.05 * u)


def _hat(painter: QPainter, cx: float, head: QRectF, u: float, skin: Skin, d: float) -> None:
    color = QColor(skin.hat_color)
    painter.setPen(Qt.NoPen)
    painter.setBrush(color)
    if skin.hat == "cap":
        painter.drawChord(QRectF(head.left() - 0.01 * u, head.top() - 0.17 * u, head.width() + 0.02 * u, 0.34 * u), 0, 180 * 16)
        brim_x = head.center().x() + d * 0.2 * u
        painter.drawRoundedRect(QRectF(min(brim_x, brim_x + d * 0.2 * u), head.top() - 0.015 * u, 0.2 * u, 0.05 * u), 0.025 * u, 0.025 * u)
    elif skin.hat == "crown":
        base_y, top_y = head.top() + 0.02 * u, head.top() - 0.2 * u
        left, right = head.left() + 0.04 * u, head.right() - 0.04 * u
        step = (right - left) / 4
        points = [QPointF(left, base_y)]
        for i in range(5):
            points.append(QPointF(left + i * step, top_y if i % 2 == 0 else base_y - 0.1 * u))
        points += [QPointF(right, base_y)]
        painter.drawPolygon(points)
        painter.setBrush(QColor("#fb4d6d"))
        painter.drawEllipse(QPointF(cx, base_y - 0.045 * u), 0.03 * u, 0.03 * u)
    elif skin.hat == "headphones":
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(color, max(1.6, 0.05 * u), Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(QRectF(head.left() - 0.02 * u, head.top() - 0.12 * u, head.width() + 0.04 * u, 0.4 * u), 0, 180 * 16)
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        for x in (head.left() - 0.02 * u, head.right() + 0.02 * u):
            painter.drawRoundedRect(QRectF(x - 0.05 * u, head.center().y() - 0.09 * u, 0.1 * u, 0.2 * u), 0.04 * u, 0.04 * u)
