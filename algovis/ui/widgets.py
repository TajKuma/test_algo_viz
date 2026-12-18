"""Petits widgets partagés par les onglets."""

from __future__ import annotations

from typing import Iterable, Optional, Sequence, Tuple

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from algovis.ui import theme


def make_button(text: str, primary: bool = False, tooltip: str = "") -> QPushButton:
    button = QPushButton(text)
    if primary:
        button.setObjectName("primary")
    if tooltip:
        button.setToolTip(tooltip)
    button.setFocusPolicy(Qt.NoFocus)  # la barre d'espace reste réservée au raccourci
    button.setCursor(Qt.PointingHandCursor)
    return button


def make_slider(minimum: int, maximum: int, value: int) -> QSlider:
    slider = QSlider(Qt.Horizontal)
    slider.setRange(minimum, maximum)
    slider.setValue(value)
    slider.setMinimumWidth(140)
    slider.setFocusPolicy(Qt.NoFocus)
    return slider


def make_card() -> QFrame:
    card = QFrame()
    card.setObjectName("card")
    return card


def labeled(caption: str, widget: QWidget) -> QWidget:
    """Petit libellé en capitales au-dessus d'un contrôle."""
    box = QWidget()
    box.setObjectName("row")
    layout = QVBoxLayout(box)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(4)
    label = QLabel(caption.upper())
    label.setObjectName("caption")
    layout.addWidget(label)
    layout.addWidget(widget)
    return box


def fmt_int(value: int) -> str:
    """12345 -> « 12 345 »."""
    return f"{value:,}".replace(",", " ")


def fmt_seconds(value: float) -> str:
    """37.5 -> « 37,5 s »."""
    return f"{value:.1f}".replace(".", ",") + " s"


# --------------------------------------------------------------------------- #
# Sélecteur de vitesse
# --------------------------------------------------------------------------- #
class SpeedSelector(QWidget):
    """Rangée de boutons exclusifs : ×0,5  ×1  ×2  ×5  ×10  ×100."""

    PRESETS: Tuple[float, ...] = (0.5, 1.0, 2.0, 5.0, 10.0, 100.0)
    changed = Signal(float)

    def __init__(self, default: float = 1.0) -> None:
        super().__init__()
        self.setObjectName("row")
        self._value = default
        self._buttons: dict[float, QPushButton] = {}
        group = QButtonGroup(self)
        group.setExclusive(True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        for preset in self.PRESETS:
            label = "×" + f"{preset:g}".replace(".", ",")
            button = QPushButton(label)
            button.setObjectName("speed")
            button.setCheckable(True)
            button.setFocusPolicy(Qt.NoFocus)
            button.setCursor(Qt.PointingHandCursor)
            button.setToolTip(f"Vitesse {label}")
            button.clicked.connect(lambda _checked=False, p=preset: self.set_value(p))
            group.addButton(button)
            layout.addWidget(button)
            self._buttons[preset] = button
        self._buttons[default].setChecked(True)

    @property
    def value(self) -> float:
        return self._value

    def set_value(self, value: float) -> None:
        if value not in self._buttons:
            raise ValueError(f"vitesse inconnue : {value}")
        self._buttons[value].setChecked(True)
        if value != self._value:
            self._value = value
            self.changed.emit(value)


# --------------------------------------------------------------------------- #
# Tuiles de statistiques
# --------------------------------------------------------------------------- #
class StatTile(QFrame):
    """Un chiffre bien visible, une légende et, en option, une jauge de progression."""

    def __init__(self, title: str, with_bar: bool = False) -> None:
        super().__init__()
        self.setObjectName("tile")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 9, 14, 10)
        layout.setSpacing(1)
        self._title = QLabel(title.upper())
        self._title.setObjectName("caption")
        self._value = QLabel("—")
        self._value.setObjectName("tileValue")
        self._sub = QLabel("")
        self._sub.setObjectName("tileSub")
        layout.addWidget(self._title)
        layout.addWidget(self._value)
        layout.addWidget(self._sub)
        self._bar: Optional[QProgressBar] = None
        if with_bar:
            self._bar = QProgressBar()
            self._bar.setRange(0, 1000)
            self._bar.setTextVisible(False)
            layout.addSpacing(3)
            layout.addWidget(self._bar)

    def set(
        self,
        value: str,
        sub: str = "",
        progress: Optional[float] = None,
        color: Optional[str] = None,
    ) -> None:
        self._value.setText(value)
        self._value.setStyleSheet(f"color: {color};" if color else "")
        self._sub.setText(sub)
        if self._bar is not None:
            self._bar.setValue(int(1000 * max(0.0, min(1.0, progress or 0.0))))

    @property
    def value_text(self) -> str:
        return self._value.text()

    @property
    def sub_text(self) -> str:
        return self._sub.text()


def stats_row(tiles: Iterable[StatTile]) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(10)
    for tile in tiles:
        row.addWidget(tile, 1)
    return row


# --------------------------------------------------------------------------- #
# Classement
# --------------------------------------------------------------------------- #
_MEDALS = (theme.WARN, "#c0c7d6", "#cd7f32")  # or, argent, bronze


def ranking_html(items: Sequence[Tuple[str, str]], empty_hint: str, limit: int = 4) -> str:
    """Rend une ligne de classement : « 1. A* (180 s) · 2. Dijkstra (180 s) … »."""
    if not items:
        return f"<span style='color:{theme.MUTED}'>{empty_hint}</span>"
    parts = []
    for rank, (name, detail) in enumerate(items[:limit]):
        color = _MEDALS[rank] if rank < len(_MEDALS) else theme.MUTED
        parts.append(
            f"<b style='color:{color}'>{rank + 1}.</b> {name} "
            f"<span style='color:{theme.MUTED}'>({detail})</span>"
        )
    hidden = len(items) - limit
    if hidden > 0:
        parts.append(f"<span style='color:{theme.MUTED}'>+{hidden}</span>")
    return "Classement :&nbsp; " + " &nbsp;·&nbsp; ".join(parts)
