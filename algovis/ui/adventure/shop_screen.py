"""Boutique : on dépense les pièces des colis livrés pour personnaliser Volt."""

from __future__ import annotations

from typing import Dict, Optional

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from algovis.game import shop
from algovis.game.progress import Progress
from algovis.ui.adventure.parts import Card
from algovis.ui.adventure.volt import draw_volt
from algovis.ui.widgets import make_button


COLUMNS = 4


def _swatch(item: shop.Item) -> QColor:
    return QColor(item.colors[0]) if item.colors else QColor("#2b3148")


class ItemCard(Card):
    def __init__(self, item: shop.Item, progress: Progress) -> None:
        super().__init__()
        self.item, self.progress = item, progress
        self.setFixedHeight(86)

    def state(self) -> str:
        if self.progress.loadout.get(self.item.slot) == self.item.id:
            return "equipped"
        return "owned" if self.item.id in self.progress.owned else "locked"

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        state = self.state()
        affordable = self.progress.coins >= self.item.price
        rect = QRectF(self.rect()).adjusted(1, 1 - 3 * self.hover, -1, -1 - 3 * self.hover)
        p.setBrush(QColor("#171b2e"))
        p.setPen(QPen(QColor("#34d399") if state == "equipped" else QColor("#3a3f78") if self.hover > 0.5 else QColor("#2b3148"),
                      2 if state == "equipped" else 1.4))
        p.drawRoundedRect(rect, 12, 12)
        sw = QRectF(rect.left() + 12, rect.top() + 12, 32, 32)
        p.setPen(Qt.NoPen)
        if self.item.slot == shop.HAT and self.item.id == "hat_none":
            p.setPen(QPen(QColor("#6b7390"), 2))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(sw)
            p.drawLine(sw.bottomLeft(), sw.topRight())
        else:
            p.setBrush(_swatch(self.item))
            p.drawEllipse(sw)
        font = QFont(self.font())
        font.setPixelSize(13)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor("#e8ebf4"))
        p.drawText(QRectF(rect.left() + 54, rect.top() + 12, rect.width() - 60, 20), Qt.AlignLeft | Qt.AlignVCenter, self.item.name)
        font.setPixelSize(11)
        p.setFont(font)
        if state == "equipped":
            label, color = "ÉQUIPÉ", QColor("#34d399")
        elif state == "owned":
            label, color = "POSSÉDÉ · équiper", QColor("#22d3ee")
        else:
            label, color = f"{self.item.price} pièces", QColor("#fbbf24") if affordable else QColor("#6b7390")
        p.setPen(color)
        p.drawText(QRectF(rect.left() + 54, rect.top() + 32, rect.width() - 60, 18), Qt.AlignLeft | Qt.AlignVCenter, label)
        if state == "locked":
            p.setPen(QColor("#8c94ab") if affordable else QColor("#4b5270"))
            p.drawText(QRectF(rect.left() + 12, rect.bottom() - 26, rect.width() - 24, 18), Qt.AlignLeft | Qt.AlignVCenter,
                       "Cliquer pour acheter" if affordable else "Pas assez de pièces")


class ShopPreview(QWidget):
    """Grand portrait de Volt qui se balance doucement ; montre l'objet survolé avant achat."""

    def __init__(self, progress: Progress) -> None:
        super().__init__()
        self.progress = progress
        self.skin = progress.skin
        self.t = 0.0
        self.setMinimumSize(300, 300)
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def _tick(self) -> None:
        self.t += 0.033
        self.update()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        grad.setColorAt(0, QColor("#1b2140"))
        grad.setColorAt(1, QColor("#0f1220"))
        p.setPen(QPen(QColor("#2b3148"), 1))
        p.setBrush(grad)
        p.drawRoundedRect(rect, 18, 18)
        size = min(rect.width(), rect.height()) * 0.55
        direction = 1.0 if int(self.t / 3) % 2 == 0 else -1.0
        draw_volt(p, QPointF(rect.center().x(), rect.center().y() + size * 0.05), size, self.skin, direction, "idle", self.t)


class ShopScreen(QWidget):
    backToMap = Signal()
    purchased = Signal(str)

    def __init__(self, progress: Progress) -> None:
        super().__init__()
        self.progress = progress
        self.cards: Dict[str, ItemCard] = {}
        root = QHBoxLayout(self)
        root.setContentsMargins(4, 6, 4, 0)
        root.setSpacing(18)

        left = QVBoxLayout()
        self.btn_back = make_button("← Carte")
        self.btn_back.setObjectName("ghost")
        self.btn_back.clicked.connect(self.backToMap)
        kicker = QLabel("BOUTIQUE")
        kicker.setObjectName("kicker")
        title = QLabel("Personnalisez Volt")
        title.setObjectName("advTitle")
        self.lbl_coins = QLabel()
        self.lbl_coins.setObjectName("advH3")
        self.lbl_coins.setTextFormat(Qt.RichText)
        self.preview = ShopPreview(progress)
        self.lbl_hint = QLabel("Chaque colis livré rapporte des pièces. Le colis du jour en rapporte plus.")
        self.lbl_hint.setObjectName("muted")
        self.lbl_hint.setWordWrap(True)
        self.lbl_msg = QLabel()
        self.lbl_msg.setObjectName("body")
        left.addWidget(self.btn_back, 0, Qt.AlignLeft)
        left.addWidget(kicker)
        left.addWidget(title)
        left.addWidget(self.lbl_coins)
        left.addWidget(self.preview, 1)
        left.addWidget(self.lbl_msg)
        left.addWidget(self.lbl_hint)
        root.addLayout(left, 2)

        right = QVBoxLayout()
        right.setSpacing(8)
        for slot in shop.SLOTS:
            cap = QLabel(shop.SLOT_LABELS[slot].upper())
            cap.setObjectName("caption")
            right.addWidget(cap)
            row = QGridLayout()
            row.setSpacing(8)
            for n, item in enumerate(shop.items_of(slot)):
                card = ItemCard(item, progress)
                card.clicked.connect(lambda i=item.id: self.choose(i))
                card.installEventFilter(self)
                self.cards[item.id] = card
                row.addWidget(card, n // COLUMNS, n % COLUMNS)
            for col in range(COLUMNS):
                row.setColumnStretch(col, 1)
            right.addLayout(row)
        right.addStretch(1)
        root.addLayout(right, 3)
        self.refresh()

    def eventFilter(self, obj, event):  # aperçu au survol
        if isinstance(obj, ItemCard):
            if event.type() == event.Type.Enter:
                self.preview.skin = shop.preview_skin(self.progress.loadout, obj.item.id)
            elif event.type() == event.Type.Leave:
                self.preview.skin = self.progress.skin
        return super().eventFilter(obj, event)

    def refresh(self) -> None:
        self.lbl_coins.setText(f"<span style='color:#fbbf24'>●</span> {self.progress.coins} pièces")
        self.preview.skin = self.progress.skin
        for card in self.cards.values():
            card.update()

    def choose(self, item_id: str) -> None:
        """Clic sur un objet : l'équipe s'il est possédé, l'achète sinon."""
        item = shop.BY_ID[item_id]
        if item_id in self.progress.owned:
            self.progress.equip(item_id)
            self.lbl_msg.setText(f"{item.name} équipé.")
        elif self.progress.buy(item_id):
            self.lbl_msg.setText(f"<b>{item.name}</b> acheté et équipé !")
            self.purchased.emit(item_id)
        else:
            self.lbl_msg.setText(f"Il vous manque {item.price - self.progress.coins} pièces pour {item.name}.")
        self.refresh()
