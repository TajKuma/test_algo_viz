"""Fenêtre principale."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QMainWindow, QTabWidget, QVBoxLayout, QWidget

from algovis import __version__
from algovis.ui.pathfinding_tab import PathfindingTab
from algovis.ui.sorting_tab import SortingTab


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"AlgoVis {__version__} — visualiseur d'algorithmes")
        self.resize(1200, 800)
        self.setMinimumSize(900, 640)

        title = QLabel("AlgoVis")
        title.setObjectName("title")
        subtitle = QLabel("Regardez les algorithmes réfléchir : tris et recherche de chemin, en direct.")
        subtitle.setObjectName("subtitle")

        self.sorting_tab = SortingTab()
        self.pathfinding_tab = PathfindingTab()
        self.tabs = QTabWidget()
        self.tabs.addTab(self.sorting_tab, "Algorithmes de tri")
        self.tabs.addTab(self.pathfinding_tab, "Recherche de chemin")
        self.tabs.currentChanged.connect(self._pause_all)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(22, 16, 22, 16)
        layout.setSpacing(2)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(self.tabs, 1)
        self.setCentralWidget(central)

    def _pause_all(self, _index: int = 0) -> None:
        self.sorting_tab.pause()
        self.pathfinding_tab.pause()
