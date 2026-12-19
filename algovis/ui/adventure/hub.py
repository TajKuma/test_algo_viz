"""Carte de l'aventure : choix du monde et des niveaux, profil du joueur."""

from __future__ import annotations

from typing import Dict, List

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout, QWidget

from algovis.game.levels import WORLDS, levels_of
from algovis.game.model import CHOOSE, MISSION, PREDICT
from algovis.game.progress import MAX_XP, RANKS, Progress, rank_bounds, rank_index
from algovis.ui.adventure.parts import Card, draw_stars, rounded
from algovis.ui.widgets import make_button

KIND_COLOR = {MISSION: "#22d3ee", CHOOSE: "#a78bfa", PREDICT: "#f472b6"}
BOSS_COLOR = "#fb4d6d"
FINAL_COLOR = "#fbbf24"


def _font(base: QFont, px: int, bold: bool = False) -> QFont:
    f = QFont(base)
    f.setPixelSize(px)
    f.setBold(bold)
    return f


class WorldCard(Card):
    def __init__(self, world, progress: Progress) -> None:
        super().__init__()
        self.world, self.progress = world, progress
        self.selected = False
        self.setFixedHeight(104)

    def refresh(self) -> None:
        self.enabled_card = self.progress.world_unlocked(self.world.number)
        self.update()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.world
        color = QColor(w.color)
        unlocked = self.progress.world_unlocked(w.number)
        rect = QRectF(self.rect()).adjusted(1, 1 - 3 * self.hover, -1, -1 - 3 * self.hover)
        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        top = QColor(color)
        top.setAlpha(60 if unlocked else 14)
        grad.setColorAt(0, top)
        grad.setColorAt(1, QColor("#131626"))
        p.setPen(QPen(color if self.selected else QColor("#2b3148"), 2 if self.selected else 1))
        p.setBrush(grad)
        p.drawRoundedRect(rect, 14, 14)
        # glyphe
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color.red(), color.green(), color.blue(), 200 if unlocked else 60))
        g = QRectF(rect.left() + 16, rect.top() + 18, 44, 44)
        p.drawRoundedRect(g, 12, 12)
        p.setPen(QColor("#0b0e17"))
        p.setFont(_font(self.font(), 22, True))
        p.drawText(g, Qt.AlignCenter, str(w.number) if unlocked else "🔒")
        text_x = rect.left() + 72
        p.setPen(QColor("#e8ebf4") if unlocked else QColor("#8c94ab"))
        p.setFont(_font(self.font(), 15, True))
        p.drawText(QRectF(text_x, rect.top() + 12, rect.width() - 84, 22), Qt.AlignLeft | Qt.AlignVCenter, w.name)
        p.setPen(QColor("#8c94ab"))
        p.setFont(_font(self.font(), 11))
        p.drawText(QRectF(text_x, rect.top() + 36, rect.width() - 84, 34), Qt.AlignLeft | Qt.TextWordWrap, w.tagline)
        have = self.progress.world_stars(w.number)
        total = 3 * len(levels_of(w.number))
        p.setFont(_font(self.font(), 12, True))
        if unlocked:
            p.setPen(QColor("#fbbf24"))
            p.drawText(QRectF(text_x, rect.bottom() - 26, 200, 18), Qt.AlignLeft, f"★ {have} / {total}")
        else:
            p.setPen(QColor("#8c94ab"))
            p.drawText(QRectF(text_x, rect.bottom() - 26, rect.width() - 84, 18), Qt.AlignLeft, self.progress.world_lock_reason(w.number))


def _crown(painter: QPainter, rect: QRectF, color: QColor) -> None:
    """Petite couronne : l'icône des boss."""
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    pts = [(0.12, 0.78), (0.06, 0.28), (0.3, 0.52), (0.5, 0.18), (0.7, 0.52), (0.94, 0.28), (0.88, 0.78)]
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QPolygonF
    painter.setPen(Qt.NoPen)
    painter.setBrush(color)
    painter.drawPolygon(QPolygonF([QPointF(x + w * a, y + h * b) for a, b in pts]))
    painter.drawRoundedRect(QRectF(x + w * 0.12, y + h * 0.8, w * 0.76, h * 0.12), 2, 2)


class LevelCard(Card):
    def __init__(self, level, progress: Progress) -> None:
        super().__init__()
        self.level, self.progress = level, progress
        self.setFixedHeight(128)

    def refresh(self) -> None:
        self.enabled_card = self.progress.level_unlocked(self.level.id)
        self.update()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        lv = self.level
        unlocked = self.progress.level_unlocked(lv.id)
        stars = self.progress.stars(lv.id)
        boss = bool(lv.boss)
        kc = QColor(FINAL_COLOR if lv.final else BOSS_COLOR if boss else KIND_COLOR[lv.kind])
        rect = QRectF(self.rect()).adjusted(1, 1 - 4 * self.hover, -1, -1 - 4 * self.hover)
        if boss:
            glow = QLinearGradient(rect.topLeft(), rect.bottomRight())
            glow.setColorAt(0, QColor(kc.red(), kc.green(), kc.blue(), 70 if unlocked else 22))
            glow.setColorAt(1, QColor("#10131f"))
            p.setBrush(glow)
        else:
            p.setBrush(QColor("#171b2e") if unlocked else QColor("#10131f"))
        border = kc if (boss and unlocked) else QColor("#3a3f78") if self.hover > 0.5 and unlocked else QColor("#2b3148")
        p.setPen(QPen(border, 2 if boss else 1.5))
        p.drawRoundedRect(rect, 14, 14)
        badge = QRectF(rect.left() + 14, rect.top() + 14, 34, 34)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(kc.red(), kc.green(), kc.blue(), 210 if unlocked else 50))
        p.drawRoundedRect(badge, 10, 10)
        if not unlocked:
            p.setPen(QColor("#0b0e17"))
            p.setFont(_font(self.font(), 15, True))
            p.drawText(badge, Qt.AlignCenter, "🔒")
        elif boss:
            _crown(p, badge.adjusted(6, 7, -6, -7), QColor("#0b0e17"))
        else:
            p.setPen(QColor("#0b0e17"))
            p.setFont(_font(self.font(), 17, True))
            p.drawText(badge, Qt.AlignCenter, str(lv.index))
        p.setPen(kc if unlocked else QColor("#4b5270"))
        p.setFont(_font(self.font(), 10, True))
        p.drawText(QRectF(rect.left() + 58, rect.top() + 16, rect.width() - 70, 14), Qt.AlignLeft, lv.tag)
        p.setPen(QColor("#e8ebf4") if unlocked else QColor("#6b7390"))
        p.setFont(_font(self.font(), 13 if boss else 14, True))
        p.drawText(QRectF(rect.left() + 58, rect.top() + 30, rect.width() - 66, 40), Qt.AlignLeft | Qt.TextWordWrap, lv.title)
        draw_stars(p, QRectF(rect.left() + 12, rect.bottom() - 40, 96, 28), stars)


class HubScreen(QWidget):
    levelChosen = Signal(str)
    worldChanged = Signal(int)

    def __init__(self, progress: Progress) -> None:
        super().__init__()
        self.progress = progress
        self.world = 1
        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 6, 4, 0)
        outer.setSpacing(14)

        head = QHBoxLayout()
        titles = QVBoxLayout()
        kicker = QLabel("CAMPAGNE")
        kicker.setObjectName("kicker")
        title = QLabel("Les routes de Volt")
        title.setObjectName("advTitle")
        sub = QLabel("Guidez Volt à travers quatre mondes. Chaque monde se termine par un boss qui réévalue ce que vous avez appris ; les étoiles mesurent votre compréhension.")
        sub.setObjectName("body")
        sub.setWordWrap(True)
        titles.addWidget(kicker)
        titles.addWidget(title)
        titles.addWidget(sub)
        head.addLayout(titles, 1)
        head.addWidget(self._build_profile())
        outer.addLayout(head)

        self.world_cards: List[WorldCard] = []
        strip = QHBoxLayout()
        strip.setSpacing(12)
        for w in WORLDS:
            card = WorldCard(w, progress)
            card.clicked.connect(lambda n=w.number: self.select_world(n))
            self.world_cards.append(card)
            strip.addWidget(card)
        outer.addLayout(strip)

        self.world_title = QLabel()
        self.world_title.setObjectName("advH2")
        self.world_sub = QLabel()
        self.world_sub.setObjectName("body")
        outer.addWidget(self.world_title)
        outer.addWidget(self.world_sub)

        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(12)
        outer.addWidget(self.grid_host)
        outer.addStretch(1)

        foot = QHBoxLayout()
        self.reset_btn = make_button("Réinitialiser la progression")
        self.reset_btn.setObjectName("ghost")
        self.reset_btn.clicked.connect(self._confirm_reset)
        foot.addStretch(1)
        foot.addWidget(self.reset_btn)
        outer.addLayout(foot)
        self.level_cards: List[LevelCard] = []
        self.refresh()

    def _build_profile(self) -> QFrame:
        box = QFrame()
        box.setObjectName("panel")
        box.setFixedWidth(290)
        lay = QVBoxLayout(box)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(6)
        self.lbl_rank = QLabel()
        self.lbl_rank.setObjectName("kicker")
        self.lbl_level = QLabel()
        self.lbl_level.setObjectName("advH3")
        self.lbl_stars = QLabel()
        self.lbl_stars.setObjectName("stats")
        self.xp_bar = QProgressBar()
        self.xp_bar.setTextVisible(False)
        self.lbl_xp = QLabel()
        self.lbl_xp.setObjectName("muted")
        lay.addWidget(self.lbl_rank)
        lay.addWidget(self.lbl_level)
        lay.addWidget(self.xp_bar)
        lay.addWidget(self.lbl_xp)
        lay.addWidget(self.lbl_stars)
        return box

    # ----------------------------------------------------------------- vues
    def refresh(self) -> None:
        pr = self.progress
        lo, hi = rank_bounds(pr.xp)
        self.lbl_level.setText(f"{pr.rank}")
        self.lbl_rank.setText(f"RANG {rank_index(pr.xp) + 1} / {len(RANKS)}")
        if hi is None:
            self.xp_bar.setRange(0, 1)
            self.xp_bar.setValue(1)
            self.lbl_xp.setText(f"{pr.xp:,} XP · rang maximal".replace(",", " "))
        else:
            self.xp_bar.setRange(0, hi - lo)
            self.xp_bar.setValue(pr.xp - lo)
            self.lbl_xp.setText(f"{pr.xp:,} / {hi:,} XP pour « {RANKS[rank_index(pr.xp) + 1][1]} »".replace(",", " "))
        total = 3 * sum(len(levels_of(w.number)) for w in WORLDS)
        self.lbl_stars.setText(f"★ {pr.total_stars} / {total} étoiles")
        for card in self.world_cards:
            card.selected = card.world.number == self.world
            card.refresh()
        self._fill_levels()

    def _fill_levels(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        w = WORLDS[self.world - 1]
        self.world_title.setText(f"Monde {w.number} · {w.name}")
        self.world_sub.setText(w.tagline)
        self.level_cards = []
        for i, lv in enumerate(levels_of(self.world)):
            card = LevelCard(lv, self.progress)
            card.refresh()
            card.clicked.connect(lambda lid=lv.id: self.levelChosen.emit(lid))
            self.level_cards.append(card)
            self.grid.addWidget(card, i // 5, i % 5)
        for col in range(5):
            self.grid.setColumnStretch(col, 1)

    def select_world(self, number: int) -> None:
        if not self.progress.world_unlocked(number):
            return
        self.world = number
        self.refresh()
        self.worldChanged.emit(number)

    def _confirm_reset(self) -> None:
        if self.reset_btn.text().startswith("Confirmer"):
            self.progress.reset()
            self.reset_btn.setText("Réinitialiser la progression")
            self.world = 1
            self.refresh()
        else:
            self.reset_btn.setText("Confirmer : tout effacer ?")
