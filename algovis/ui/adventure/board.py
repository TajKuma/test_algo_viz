"""Plateau de jeu : dessine la carte, l'exploration, le chemin et le coureur."""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QSizePolicy, QWidget

from algovis.algorithms.pathfinding import Cell
from algovis.game.model import Level
from algovis.game.terrain import TERRAINS

BG = QColor("#0b0e17")
VISITED = QColor("#22d3ee")
FRONTIER = QColor("#f472b6")
PATH = QColor("#fde047")
STOP = QColor("#a78bfa")
OVERLAY_COLORS = ("#22d3ee", "#f472b6", "#fbbf24")


class Board(QWidget):
    """Carte du niveau. Ne contient aucune règle : on lui donne ce qu'il faut afficher."""

    cellClicked = Signal(tuple)

    def __init__(self) -> None:
        super().__init__()
        self.level: Optional[Level] = None
        self.visited: Dict[Cell, int] = {}
        self.frontier: set = set()
        self.explored = 0
        self.path: List[Cell] = []
        self.runner: Optional[Tuple[float, float]] = None
        self.order: List[Cell] = []  # étapes déjà choisies par le joueur
        self.overlays: List[Tuple[List[Cell], str, str]] = []  # (chemin, couleur, lettre)
        self.trail: List[Cell] = []
        self.pulse = 0.0
        self.setMinimumSize(420, 300)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMouseTracking(True)

    # ------------------------------------------------------------------ état
    def set_level(self, level: Level) -> None:
        self.level = level
        self.clear_run()
        self.order = []
        self.overlays = []
        self.update()

    def clear_run(self) -> None:
        self.visited, self.frontier, self.explored = {}, set(), 0
        self.path, self.trail, self.runner = [], [], None
        self.update()

    # -------------------------------------------------------------- géométrie
    def _metrics(self) -> Tuple[float, float, float]:
        lv = self.level
        size = min((self.width() - 16) / lv.map.cols, (self.height() - 16) / lv.map.rows)
        ox = (self.width() - size * lv.map.cols) / 2
        oy = (self.height() - size * lv.map.rows) / 2
        return size, ox, oy

    def cell_at(self, pos: QPointF) -> Optional[Cell]:
        if self.level is None:
            return None
        size, ox, oy = self._metrics()
        c, r = int((pos.x() - ox) // size), int((pos.y() - oy) // size)
        cell = (r, c)
        return cell if self.level.map.in_bounds(cell) and pos.x() >= ox and pos.y() >= oy else None

    def cell_center(self, cell: Tuple[float, float]) -> QPointF:
        size, ox, oy = self._metrics()
        return QPointF(ox + (cell[1] + 0.5) * size, oy + (cell[0] + 0.5) * size)

    def mousePressEvent(self, event) -> None:
        cell = self.cell_at(event.position())
        if cell is not None:
            self.cellClicked.emit(cell)

    # ---------------------------------------------------------------- dessin
    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), BG)
        lv = self.level
        if lv is None:
            return
        size, ox, oy = self._metrics()
        m = lv.map
        gap = 0.6 if size > 14 else 0.3

        for r in range(m.rows):
            for c in range(m.cols):
                key = m.tiles[r][c]
                rect = QRectF(ox + c * size + gap, oy + r * size + gap, size - 2 * gap, size - 2 * gap)
                self._paint_tile(painter, rect, key, r, c, size)

        # Exploration : les cases récentes sont plus vives.
        if self.visited:
            total = max(self.explored, 1)
            for (r, c), n in self.visited.items():
                age = (total - n) / total
                color = QColor(VISITED)
                color.setAlpha(int(70 + 90 * (1 - age) ** 2))
                rect = QRectF(ox + c * size + gap, oy + r * size + gap, size - 2 * gap, size - 2 * gap)
                painter.fillRect(rect, color)
            # tête de recherche
            head = max(self.visited, key=self.visited.get)
            painter.setPen(QPen(QColor("#ffffff"), 1.5))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(QRectF(ox + head[1] * size + 1, oy + head[0] * size + 1, size - 2, size - 2), 3, 3)
        if self.frontier:
            painter.setPen(QPen(FRONTIER, max(1.2, size / 12)))
            painter.setBrush(Qt.NoBrush)
            for r, c in self.frontier:
                painter.drawRoundedRect(QRectF(ox + c * size + 2, oy + r * size + 2, size - 4, size - 4), 3, 3)

        for cells, color, _label in self.overlays:
            self._paint_path(painter, cells, QColor(color), size, 0.55)
        if self.path:
            self._paint_path(painter, self.path, PATH, size, 1.0)

        self._paint_points(painter, size)
        if self.runner is not None:
            self._paint_runner(painter, size)
        painter.end()

    def _paint_tile(self, painter: QPainter, rect: QRectF, key: str, r: int, c: int, size: float) -> None:
        t = TERRAINS[key]
        base = QColor(t.color)
        if key == "plain" and (r + c) % 2:
            base = base.lighter(104)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(base))
        radius = size * 0.16 if key in ("rock", "water", "bridge") else size * 0.08
        painter.drawRoundedRect(rect, radius, radius)
        if size < 10:
            return
        pen = QPen(base.lighter(150), max(1.0, size / 16))
        painter.setPen(pen)
        if key == "water":
            y = rect.center().y()
            painter.drawArc(QRectF(rect.left() + size * 0.1, y - size * 0.18, size * 0.4, size * 0.36), 0, 180 * 16)
            painter.drawArc(QRectF(rect.left() + size * 0.5, y - size * 0.18, size * 0.4, size * 0.36), 180 * 16, 180 * 16)
        elif key == "bridge":
            for i in (0.25, 0.5, 0.75):
                painter.drawLine(QPointF(rect.left(), rect.top() + rect.height() * i), QPointF(rect.right(), rect.top() + rect.height() * i))
        elif key == "forest":
            painter.setBrush(QColor("#2fa37a"))
            painter.setPen(Qt.NoPen)
            for dx in (0.3, 0.7):
                cx = rect.left() + rect.width() * dx
                painter.drawPolygon([QPointF(cx, rect.top() + rect.height() * 0.2), QPointF(cx - size * 0.17, rect.bottom() - size * 0.2), QPointF(cx + size * 0.17, rect.bottom() - size * 0.2)])
        elif key in ("mud", "sand"):
            painter.setPen(Qt.NoPen)
            painter.setBrush(base.lighter(135))
            for dx, dy in ((0.3, 0.35), (0.65, 0.6), (0.4, 0.75)):
                painter.drawEllipse(QPointF(rect.left() + rect.width() * dx, rect.top() + rect.height() * dy), size * 0.07, size * 0.07)
        elif key == "hazard":
            painter.setPen(QPen(QColor("#ffd1dc"), max(1.4, size / 11)))
            painter.drawLine(QPointF(rect.left() + size * 0.25, rect.bottom() - size * 0.25), QPointF(rect.right() - size * 0.25, rect.top() + size * 0.25))
            painter.drawLine(QPointF(rect.left() + size * 0.25, rect.top() + size * 0.25), QPointF(rect.right() - size * 0.25, rect.bottom() - size * 0.25))
        elif key == "rock":
            painter.setPen(Qt.NoPen)
            painter.setBrush(base.darker(130))
            painter.drawPolygon([QPointF(rect.left() + size * 0.2, rect.bottom() - size * 0.2), QPointF(rect.center().x(), rect.top() + size * 0.22), QPointF(rect.right() - size * 0.2, rect.bottom() - size * 0.2)])

    def _paint_path(self, painter: QPainter, cells: Sequence[Cell], color: QColor, size: float, alpha: float) -> None:
        if len(cells) < 2:
            return
        glow = QColor(color)
        glow.setAlphaF(0.25 * alpha)
        painter.setBrush(Qt.NoBrush)
        for width, col in ((size * 0.55, glow), (max(2.0, size * 0.22), QColor(color.red(), color.green(), color.blue(), int(255 * alpha)))):
            pen = QPen(col, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(pen)
            for a, b in zip(cells, cells[1:]):
                painter.drawLine(self.cell_center(a), self.cell_center(b))

    def _paint_points(self, painter: QPainter, size: float) -> None:
        m = self.level.map
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(9, int(size * 0.55)))
        painter.setFont(font)
        radius = size * 0.38

        def badge(cell: Cell, color: QColor, text: str, ring: bool = False) -> None:
            p = self.cell_center(cell)
            halo = QRadialGradient(p, size * 0.9)
            glow = QColor(color)
            glow.setAlpha(110 + int(40 * math.sin(self.pulse * 2)))
            halo.setColorAt(0, glow)
            halo.setColorAt(1, QColor(color.red(), color.green(), color.blue(), 0))
            painter.setPen(Qt.NoPen)
            painter.setBrush(halo)
            painter.drawEllipse(p, size * 0.9, size * 0.9)
            painter.setBrush(color)
            painter.setPen(QPen(QColor("#ffffff"), 1.6) if ring else Qt.NoPen)
            painter.drawEllipse(p, radius, radius)
            painter.setPen(QColor("#0b0e17"))
            painter.drawText(QRectF(p.x() - size / 2, p.y() - size / 2, size, size), Qt.AlignCenter, text)

        badge(m.start, QColor("#34d399"), "A")
        badge(m.goal, QColor("#fb4d6d"), "B")
        for i, cell in enumerate(m.stops):
            chosen = cell in self.order
            label = str(self.order.index(cell) + 1) if chosen else "•"
            badge(cell, STOP if not chosen else QColor("#c4b5fd"), label, ring=chosen)
        for cells, color, letter in self.overlays:
            if cells:
                p = self.cell_center(cells[len(cells) // 2])
                painter.setBrush(QColor(color))
                painter.setPen(Qt.NoPen)
                painter.drawEllipse(p, radius * 0.9, radius * 0.9)
                painter.setPen(QColor("#0b0e17"))
                painter.drawText(QRectF(p.x() - size / 2, p.y() - size / 2, size, size), Qt.AlignCenter, letter)

    def _paint_runner(self, painter: QPainter, size: float) -> None:
        p = self.cell_center(self.runner)
        halo = QRadialGradient(p, size)
        halo.setColorAt(0, QColor(255, 255, 255, 160))
        halo.setColorAt(1, QColor(255, 255, 255, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(p, size, size)
        painter.setBrush(QColor("#ffffff"))
        painter.drawRoundedRect(QRectF(p.x() - size * 0.3, p.y() - size * 0.3, size * 0.6, size * 0.6), size * 0.14, size * 0.14)
        painter.setBrush(QColor("#7c5cff"))
        painter.drawEllipse(QPointF(p.x() - size * 0.1, p.y() - size * 0.05), size * 0.07, size * 0.07)
        painter.drawEllipse(QPointF(p.x() + size * 0.1, p.y() - size * 0.05), size * 0.07, size * 0.07)
