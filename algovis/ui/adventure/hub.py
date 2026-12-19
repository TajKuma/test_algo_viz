"""Carte de l'aventure : choix du monde et des niveaux, profil du joueur."""

from __future__ import annotations

from typing import Dict, List

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout, QWidget

from algovis.ui.adventure.volt import draw_volt

from algovis.game.daily import daily_level, today
from algovis.game.levels import WORLDS, levels_of
from algovis.game.model import CHOOSE, MISSION, PREDICT
from algovis.game.progress import COINS_DAILY, COINS_DAILY_STAR, Progress, next_title, title_index, TITLES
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


class _VoltPortrait(QWidget):
    """Volt avec son apparence actuelle, en tête du profil."""

    def __init__(self, progress: Progress) -> None:
        super().__init__()
        self.progress = progress
        self.setFixedSize(72, 72)

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        draw_volt(p, QPointF(36, 36), 58, self.progress.skin, 1.0, "idle")


class HubScreen(QWidget):
    levelChosen = Signal(str)
    worldChanged = Signal(int)
    shopRequested = Signal()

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
        self.today = today()
        outer.addWidget(self._build_daily())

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
        box.setFixedWidth(340)
        lay = QVBoxLayout(box)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(5)
        top = QHBoxLayout()
        self.volt = _VoltPortrait(self.progress)
        who = QVBoxLayout()
        who.setSpacing(2)
        self.lbl_rank = QLabel("PROFIL")
        self.lbl_rank.setObjectName("kicker")
        self.lbl_level = QLabel()
        self.lbl_level.setObjectName("advH3")
        self.lbl_coins = QLabel()
        self.lbl_coins.setObjectName("stats")
        self.lbl_coins.setTextFormat(Qt.RichText)
        who.addWidget(self.lbl_rank)
        who.addWidget(self.lbl_level)
        who.addWidget(self.lbl_coins)
        top.addWidget(self.volt)
        top.addLayout(who, 1)
        lay.addLayout(top)
        self.lbl_parcels = QLabel()
        self.lbl_parcels.setObjectName("stats")
        self.lbl_parcels.setTextFormat(Qt.RichText)
        self.title_bar = QProgressBar()
        self.title_bar.setTextVisible(False)
        self.lbl_goal = QLabel()
        self.lbl_goal.setObjectName("muted")
        self.lbl_goal.setWordWrap(True)
        self.lbl_stars = QLabel()
        self.lbl_stars.setObjectName("stats")
        lay.addWidget(self.lbl_parcels)
        lay.addWidget(self.title_bar)
        lay.addWidget(self.lbl_goal)
        lay.addWidget(self.lbl_stars)
        self.btn_shop = make_button("Boutique de Volt")
        self.btn_shop.setObjectName("btnShop")
        self.btn_shop.clicked.connect(self.shopRequested)
        lay.addWidget(self.btn_shop)
        return box

    def _build_daily(self) -> QFrame:
        box = QFrame()
        box.setObjectName("dailyBox")
        lay = QHBoxLayout(box)
        lay.setContentsMargins(18, 12, 18, 12)
        lay.setSpacing(14)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.lbl_daily_kicker = QLabel("COLIS DU JOUR")
        self.lbl_daily_kicker.setObjectName("dailyKicker")
        self.lbl_daily_title = QLabel()
        self.lbl_daily_title.setObjectName("advH3")
        self.lbl_daily_info = QLabel()
        self.lbl_daily_info.setObjectName("body")
        self.lbl_daily_info.setTextFormat(Qt.RichText)
        self.lbl_daily_info.setWordWrap(True)
        col.addWidget(self.lbl_daily_kicker)
        col.addWidget(self.lbl_daily_title)
        col.addWidget(self.lbl_daily_info)
        self.btn_daily = make_button("Livrer le colis du jour")
        self.btn_daily.setObjectName("btnDaily")
        self.btn_daily.clicked.connect(lambda: self.levelChosen.emit(daily_level(self.today).id))
        lay.addLayout(col, 1)
        lay.addWidget(self.btn_daily)
        return box

    # ----------------------------------------------------------------- vues
    def refresh(self) -> None:
        pr = self.progress
        self.lbl_level.setText(pr.title)
        self.lbl_coins.setText(f"<span style='color:#fbbf24'>●</span> <b>{pr.coins}</b> pièces")
        self.lbl_parcels.setText(
            f"<b style='color:#34d399'>{pr.delivered}</b> colis livrés · "
            f"<b style='color:#fb4d6d'>{pr.lost}</b> perdus")
        nxt = next_title(pr.delivered)
        if nxt is None:
            self.title_bar.setRange(0, 1)
            self.title_bar.setValue(1)
            self.lbl_goal.setText("Titre maximal atteint.")
        else:
            lo = TITLES[title_index(pr.delivered)][0]
            hi = pr.delivered + nxt[0]
            self.title_bar.setRange(0, hi - lo)
            self.title_bar.setValue(pr.delivered - lo)
            self.lbl_goal.setText(f"Encore {nxt[0]} colis livré{'s' if nxt[0] > 1 else ''} pour devenir « {nxt[1]} ».")
        total = 3 * sum(len(levels_of(w.number)) for w in WORLDS)
        self.lbl_stars.setText(f"★ {pr.total_stars} / {total} étoiles")
        self.volt.update()
        self._refresh_daily()
        for card in self.world_cards:
            card.selected = card.world.number == self.world
            card.refresh()
        self._fill_levels()

    def _refresh_daily(self) -> None:
        lv = daily_level(self.today)
        rec = self.progress.daily_record(self.today)
        streak = self.progress.streak(self.today)
        self.lbl_daily_title.setText(lv.title.removeprefix("Colis du jour : "))
        info = [f"Nouveau terrain chaque jour. Prime de {COINS_DAILY} pièces à la première livraison, +{COINS_DAILY_STAR} par étoile."]
        if rec.stars:
            info = [f"Livré aujourd'hui : <span style='color:#fbbf24'>{'★' * rec.stars}{'☆' * (3 - rec.stars)}</span> — améliorez votre score pour gagner encore des pièces."]
        if streak:
            info.append(f"Série : <b>{streak}</b> jour{'s' if streak > 1 else ''} de suite.")
        self.lbl_daily_info.setText("<br>".join(info))
        self.btn_daily.setText("Rejouer le colis du jour" if rec.stars else "Livrer le colis du jour")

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
