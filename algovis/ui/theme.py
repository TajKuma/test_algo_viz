"""Palette de couleurs et feuille de style (thème sombre)."""

from __future__ import annotations

from string import Template

from PySide6.QtGui import QColor

BG = "#0e1018"
PANEL = "#161925"
PANEL_ALT = "#1e2232"
BORDER = "#2b3148"
TEXT = "#e8ebf4"
MUTED = "#8c94ab"

ACCENT = "#7c5cff"
ACCENT_2 = "#22d3ee"
OK = "#34d399"
WARN = "#fbbf24"
DANGER = "#fb4d6d"

# Couleurs de la grille de pathfinding
CELL_FREE = "#1c2133"
CELL_WALL = "#b4bdd6"
CELL_MUD = "#7a5230"
CELL_FRONTIER = "#f472b6"
CELL_PATH = "#fde047"


def lerp(c1: QColor, c2: QColor, t: float) -> QColor:
    """Interpolation linéaire entre deux couleurs (t entre 0 et 1)."""
    t = max(0.0, min(1.0, t))
    return QColor.fromRgbF(
        c1.redF() + (c2.redF() - c1.redF()) * t,
        c1.greenF() + (c2.greenF() - c1.greenF()) * t,
        c1.blueF() + (c2.blueF() - c1.blueF()) * t,
    )


_QSS = Template(
    """
QWidget { background: $BG; color: $TEXT; font-size: 13px;
          font-family: "Segoe UI", "Inter", "Helvetica Neue", Arial, sans-serif; }
QLabel { background: transparent; }
QLabel#title { font-size: 26px; font-weight: 700; }
QLabel#subtitle { color: $MUTED; font-size: 13px; }
QLabel#muted { color: $MUTED; }
QLabel#caption { color: $MUTED; font-size: 11px; font-weight: 600; }
QLabel#stats { color: $TEXT; font-size: 13px; font-weight: 600; }

QFrame#card { background: $PANEL; border: 1px solid $BORDER; border-radius: 12px; }
QFrame#card QLabel, QFrame#card QWidget#row { background: transparent; }

QPushButton { background: $PANEL_ALT; border: 1px solid $BORDER; border-radius: 8px;
              padding: 8px 14px; }
QPushButton:hover { border-color: $ACCENT; }
QPushButton:pressed { background: $BORDER; }
QPushButton:disabled { color: $MUTED; }
QPushButton#primary { background: $ACCENT; border-color: $ACCENT; color: white; font-weight: 600;
                      min-width: 86px; }
QPushButton#primary:hover { background: #8f74ff; border-color: #8f74ff; }

QComboBox { background: $PANEL_ALT; border: 1px solid $BORDER; border-radius: 8px;
            padding: 7px 12px; min-width: 170px; }
QComboBox:hover { border-color: $ACCENT; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: $PANEL; border: 1px solid $BORDER;
                              selection-background-color: $ACCENT; outline: none; }

QPushButton#speed { padding: 7px 0; min-width: 40px; border-radius: 6px; color: $MUTED; font-weight: 600; }
QPushButton#speed:hover { color: $TEXT; }
QPushButton#speed:checked { background: $ACCENT; border-color: $ACCENT; color: white; }
QPushButton#toggle { padding: 7px 14px; color: $MUTED; }
QPushButton#toggle:checked { background: $ACCENT; border-color: $ACCENT; color: white; font-weight: 600; }

QFrame#tile { background: $PANEL; border: 1px solid $BORDER; border-radius: 10px; }
QFrame#tile QLabel { background: transparent; }
QLabel#tileValue { font-size: 22px; font-weight: 700; }
QLabel#tileSub { color: $MUTED; font-size: 11px; }
QProgressBar { background: $BORDER; border: none; border-radius: 2px; max-height: 4px; min-height: 4px; }
QProgressBar::chunk { background: $ACCENT_2; border-radius: 2px; }

QSlider::groove:horizontal { height: 6px; background: $BORDER; border-radius: 3px; }
QSlider::sub-page:horizontal { background: $ACCENT; border-radius: 3px; }
QSlider::handle:horizontal { background: white; width: 16px; margin: -5px 0; border-radius: 8px; }

QTabWidget::pane { border: none; }
QTabBar { background: transparent; }
QTabBar::tab { background: transparent; color: $MUTED; padding: 10px 20px; font-weight: 600;
               border-bottom: 2px solid transparent; margin-right: 4px; }
QTabBar::tab:selected { color: $TEXT; border-bottom: 2px solid $ACCENT; }
QTabBar::tab:hover { color: $TEXT; }

QToolTip { background: $PANEL_ALT; color: $TEXT; border: 1px solid $BORDER; padding: 4px; }
"""
)

STYLESHEET = _QSS.substitute(
    BG=BG,
    PANEL=PANEL,
    PANEL_ALT=PANEL_ALT,
    BORDER=BORDER,
    TEXT=TEXT,
    MUTED=MUTED,
    ACCENT=ACCENT,
    ACCENT_2=ACCENT_2,
)
