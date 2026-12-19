"""Modèle de données du mode Aventure : niveaux, objectifs, mondes."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple

from algovis.algorithms.pathfinding import Grid
from algovis.game.terrain import GameMap

MISSION, CHOOSE, PREDICT = "mission", "choose", "predict"


@dataclass(frozen=True)
class Secondary:
    """Objectif secondaire : un bonus d'expérience, sans effet sur les étoiles."""

    id: str
    kind: str  # max_explored | no_hazard | energy_left | algo
    value: Any
    text: str


@dataclass
class Level:
    id: str  # « 2-3 » : monde 2, niveau 3
    world: int
    index: int
    title: str
    kind: str
    brief: str  # l'histoire et l'objectif, en une ou deux phrases
    tip: str  # le conseil donné avant de jouer
    lesson: str  # ce qu'il faut retenir, rappelé à la fin
    map: GameMap
    allowed: Tuple[str, ...]
    energy: Optional[int] = None
    secondary: Tuple[Secondary, ...] = ()
    challenge: Optional[Dict[str, Any]] = None  # questions de choix / prédiction
    seed: int = 0
    _cache: Dict[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @property
    def grid(self) -> Grid:
        if "grid" not in self._cache:
            self._cache["grid"] = self.map.to_grid()
        return self._cache["grid"]

    @property
    def stops(self):
        return self.map.stops


@dataclass(frozen=True)
class World:
    number: int
    name: str
    tagline: str
    color: str
    glyph: str  # petit symbole dessiné sur la carte du monde
    unlock_stars: int  # étoiles cumulées nécessaires pour y entrer
