"""Terrains du mode Aventure et carte de jeu.

Chaque terrain a un coût de déplacement (en unités d'énergie) ou bloque le passage.
La carte se convertit en :class:`~algovis.algorithms.pathfinding.Grid` : les
algorithmes du laboratoire sont réutilisés tels quels.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from algovis.algorithms.pathfinding import Cell, Grid


@dataclass(frozen=True)
class Terrain:
    key: str
    name: str
    cost: Optional[int]  # None = infranchissable
    color: str
    blurb: str

    @property
    def passable(self) -> bool:
        return self.cost is not None


TERRAINS: Dict[str, Terrain] = {
    t.key: t
    for t in (
        Terrain("plain", "Prairie", 1, "#1d263b", "Terrain dégagé : 1 énergie par case."),
        Terrain("bridge", "Pont", 1, "#6b5a3e", "Passage sur la rivière : 1 énergie."),
        Terrain("forest", "Forêt", 2, "#173f3a", "Végétation dense : 2 énergie par case."),
        Terrain("sand", "Sable", 3, "#7a6a3a", "Sol mou : 3 énergie par case."),
        Terrain("mud", "Boue", 5, "#6a4326", "Enlisant : 5 énergie par case."),
        Terrain("hazard", "Zone dangereuse", 9, "#7b1d3c", "Champ instable : 9 énergie et un incident."),
        Terrain("water", "Eau", None, "#17366f", "Infranchissable."),
        Terrain("rock", "Roche", None, "#8c95b2", "Infranchissable."),
    )
}
HAZARD = "hazard"


@dataclass
class GameMap:
    """Terrain, départ, arrivée et étapes intermédiaires."""

    rows: int
    cols: int
    tiles: List[List[str]]
    start: Cell
    goal: Cell
    stops: List[Cell] = field(default_factory=list)

    @classmethod
    def blank(cls, rows: int, cols: int, start: Cell, goal: Cell) -> "GameMap":
        return cls(rows, cols, [["plain"] * cols for _ in range(rows)], start, goal)

    def terrain(self, cell: Cell) -> Terrain:
        return TERRAINS[self.tiles[cell[0]][cell[1]]]

    def set(self, cell: Cell, key: str) -> None:
        self.tiles[cell[0]][cell[1]] = key

    def in_bounds(self, cell: Cell) -> bool:
        return 0 <= cell[0] < self.rows and 0 <= cell[1] < self.cols

    def key_points(self) -> List[Cell]:
        return [self.start, *self.stops, self.goal]

    @property
    def has_variable_costs(self) -> bool:
        return any(
            TERRAINS[k].cost not in (None, 1) for row in self.tiles for k in row
        )

    def is_hazard(self, cell: Cell) -> bool:
        return self.tiles[cell[0]][cell[1]] == HAZARD

    def to_grid(self) -> Grid:
        grid = Grid(self.rows, self.cols)
        for r, row in enumerate(self.tiles):
            for c, key in enumerate(row):
                cost = TERRAINS[key].cost
                if cost is None:
                    grid.walls.add((r, c))
                elif cost != 1:
                    grid.weights[(r, c)] = cost
        return grid

    def count(self, key: str) -> int:
        return sum(row.count(key) for row in self.tiles)

    def legend(self) -> List[Terrain]:
        """Terrains réellement présents (pour la légende en jeu)."""
        present = {k for row in self.tiles for k in row}
        return [t for t in TERRAINS.values() if t.key in present and t.key != "bridge"]
