"""Petits widgets partagés par les onglets."""

from __future__ import annotations

from typing import Iterable, Optional, Sequence, Tuple

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from algovis.animation import SPEED_DEFAULT, SPEED_MAX, SPEED_MIN, format_rate, speed_to_rate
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
# Curseur de vitesse
# --------------------------------------------------------------------------- #
class SpeedControl(QWidget):
    """Curseur de vitesse continu (échelle exponentielle) avec cadence affichée en direct."""

    changed = Signal(int)

    def __init__(self, default: int = SPEED_DEFAULT) -> None:
        super().__init__()
        self.setObjectName("row")
        self.slider = make_slider(SPEED_MIN, SPEED_MAX, default)
        self.slider.setMinimumWidth(170)
        self.slider.setToolTip("Vitesse d'exécution (échelle exponentielle)")
        self.label = QLabel()
        self.label.setObjectName("stats")
        self.label.setMinimumWidth(78)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(QLabel("🐢"))
        layout.addWidget(self.slider)
        layout.addWidget(QLabel("🐇"))
        layout.addWidget(self.label)
        self.slider.valueChanged.connect(self._on_changed)
        self._refresh()

    @property
    def value(self) -> int:
        """Cran du curseur (1..100)."""
        return self.slider.value()

    @property
    def rate(self) -> float:
        """Opérations par seconde réelle."""
        return speed_to_rate(self.value)

    def set_value(self, value: int) -> None:
        if not SPEED_MIN <= value <= SPEED_MAX:
            raise ValueError(f"vitesse hors limites : {value}")
        self.slider.setValue(int(value))

    def _on_changed(self, value: int) -> None:
        self._refresh()
        self.changed.emit(value)

    def _refresh(self) -> None:
        self.label.setText(format_rate(self.rate))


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
