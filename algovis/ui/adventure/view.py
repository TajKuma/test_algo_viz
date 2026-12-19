"""Mode Aventure : assemble la carte des mondes et l'écran de mission."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QScrollArea, QStackedWidget

from algovis.game.levels import get_level
from algovis.game.progress import Progress
from algovis.sound import SoundEngine
from algovis.ui.adventure.hub import HubScreen
from algovis.ui.adventure.play import PlayScreen

WORLD_KEYS = {1: 0, 2: 3, 3: 5, 4: -2}  # une tonalité par monde (demi-tons)


class AdventureView(QStackedWidget):
    def __init__(self, progress: Optional[Progress] = None, sound: Optional[SoundEngine] = None) -> None:
        super().__init__()
        self.progress = progress if progress is not None else Progress()
        self.sound = sound
        self.hub = HubScreen(self.progress)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.hub)
        self.scroll = scroll
        self.play = PlayScreen(self.progress, sound)
        self.addWidget(scroll)
        self.addWidget(self.play)
        self.hub.levelChosen.connect(self.open_level)
        self.play.backToMap.connect(self.show_map)
        self.play.levelRequested.connect(self.open_level)
        self.play.progressChanged.connect(self.hub.refresh)

    def open_level(self, level_id: str) -> None:
        if not self.progress.level_unlocked(level_id):
            return
        lv = get_level(level_id)
        if self.sound:
            self.sound.set_key(WORLD_KEYS.get(lv.world, 0))
            self.sound.jingle("click")
        self.hub.world = lv.world
        self.play.load(level_id)
        self.setCurrentWidget(self.play)

    def show_map(self) -> None:
        self.play.stop()
        if self.sound:
            self.sound.set_key(0)
        self.hub.refresh()
        self.setCurrentWidget(self.scroll)

    def leave(self) -> None:
        """Appelé quand on repasse au laboratoire : tout s'arrête, la tonalité revient à la normale."""
        self.play.stop()
        if self.sound:
            self.sound.set_key(0)
