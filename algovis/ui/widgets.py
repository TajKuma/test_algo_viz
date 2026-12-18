"""Petites fabriques de widgets partagées par les onglets."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget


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
