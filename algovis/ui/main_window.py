"""Fenêtre principale."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from algovis import __version__
from algovis.sound import SoundEngine
from algovis.ui.pathfinding_tab import PathfindingTab
from algovis.ui.sorting_tab import SortingTab
from algovis.ui.widgets import make_slider


class MainWindow(QMainWindow):
    def __init__(self, sound: Optional[SoundEngine] = None) -> None:
        super().__init__()
        self.setWindowTitle(f"AlgoVis {__version__} — visualiseur d'algorithmes")
        self.resize(1240, 860)
        self.setMinimumSize(1000, 740)
        self.sound = sound if sound is not None else SoundEngine(self)

        title = QLabel("AlgoVis")
        title.setObjectName("title")
        subtitle = QLabel("Regardez les algorithmes réfléchir : tris et recherche de chemin, en direct.")
        subtitle.setObjectName("subtitle")
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(title)
        titles.addWidget(subtitle)

        header = QHBoxLayout()
        header.addLayout(titles)
        header.addStretch(1)
        header.addWidget(self._build_sound_controls())

        self.sorting_tab = SortingTab(sound=self.sound)
        self.pathfinding_tab = PathfindingTab(sound=self.sound)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.sorting_tab, "Algorithmes de tri")
        self.tabs.addTab(self.pathfinding_tab, "Recherche de chemin")
        self.tabs.currentChanged.connect(self._pause_all)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(22, 16, 22, 16)
        layout.setSpacing(2)
        layout.addLayout(header)
        layout.addWidget(self.tabs, 1)
        self.setCentralWidget(central)

    def _build_sound_controls(self) -> QWidget:
        box = QWidget()
        row = QHBoxLayout(box)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)

        self.btn_sound = QPushButton("♪  Son")
        self.btn_sound.setObjectName("toggle")
        self.btn_sound.setCheckable(True)
        self.btn_sound.setFocusPolicy(Qt.NoFocus)
        self.btn_sound.setCursor(Qt.PointingHandCursor)
        self.volume_slider = make_slider(0, 100, round(self.sound.volume * 100))
        self.volume_slider.setMinimumWidth(100)
        self.volume_slider.setMaximumWidth(110)
        self.volume_slider.setToolTip("Volume")

        if self.sound.available:
            self.btn_sound.setChecked(not self.sound.muted)
            self.btn_sound.setToolTip("Activer / couper le son (M)")
            self.btn_sound.toggled.connect(self._on_sound_toggled)
            self.volume_slider.valueChanged.connect(lambda v: self.sound.set_volume(v / 100))
            QShortcut(QKeySequence(Qt.Key_M), self, activated=self.btn_sound.toggle)
        else:
            self.btn_sound.setEnabled(False)
            self.volume_slider.setEnabled(False)
            self.btn_sound.setToolTip("Aucune sortie audio détectée")

        row.addWidget(self.btn_sound)
        row.addWidget(self.volume_slider)
        return box

    def _on_sound_toggled(self, on: bool) -> None:
        self.sound.set_muted(not on)
        if on:
            self.sound.play("bell", 0.5)  # petit retour sonore à l'activation

    def _pause_all(self, _index: int = 0) -> None:
        self.sorting_tab.pause()
        self.pathfinding_tab.pause()
