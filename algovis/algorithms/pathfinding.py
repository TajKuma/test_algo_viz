"""Algorithmes de recherche de chemin sur une grille.

Comme pour les tris, chaque algorithme est un générateur qui émet des
:class:`Event` : case ajoutée à la frontière, case explorée, puis, à la fin, les
cases du chemin trouvé (du départ vers l'arrivée). Aucune dépendance graphique.
"""

from __future__ import annotations

import heapq
import itertools
import random
from collections import deque
from dataclasses import dataclass
from typing import Callable, Dict, Iterable, Iterator, List, Optional, Set, Tuple

Cell = Tuple[int, int]

MUD_COST = 5  # coût d'une case de « boue » (une case normale coûte 1)

FRONTIER = "frontier"  # case découverte, à explorer plus tard
VISIT = "visit"  # case explorée
PATH = "path"  # case appartenant au chemin final


@dataclass(frozen=True)
class Event:
    kind: str
    cell: Cell


class Grid:
    """Grille rectangulaire avec murs et cases à coût variable."""

    def __init__(self, rows: int, cols: int) -> None:
        self.rows = rows
        self.cols = cols
        self.walls: Set[Cell] = set()
        self.weights: Dict[Cell, int] = {}

    def in_bounds(self, cell: Cell) -> bool:
        r, c = cell
        return 0 <= r < self.rows and 0 <= c < self.cols

    def cost(self, cell: Cell) -> int:
        return self.weights.get(cell, 1)

    def neighbors(self, cell: Cell) -> List[Cell]:
        r, c = cell
        result = []
        for dr, dc in ((-1, 0), (0, 1), (1, 0), (0, -1)):
            nxt = (r + dr, c + dc)
            if self.in_bounds(nxt) and nxt not in self.walls:
                result.append(nxt)
        return result

    def clear(self) -> None:
        self.walls.clear()
        self.weights.clear()


def manhattan(a: Cell, b: Cell) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def path_cost(grid: Grid, path: Iterable[Cell]) -> int:
    """Coût total d'un chemin (la case de départ ne compte pas)."""
    cells = list(path)
    return sum(grid.cost(c) for c in cells[1:])


def _build_path(prev: Dict[Cell, Optional[Cell]], goal: Cell) -> Iterator[Event]:
    cells: List[Cell] = []
    current: Optional[Cell] = goal
    while current is not None:
        cells.append(current)
        current = prev[current]
    for cell in reversed(cells):
        yield Event(PATH, cell)


# --------------------------------------------------------------------------- #
# Algorithmes
# --------------------------------------------------------------------------- #
def bfs(grid: Grid, start: Cell, goal: Cell) -> Iterator[Event]:
    """Parcours en largeur : plus court chemin en *nombre de pas* (ignore les coûts)."""
    prev: Dict[Cell, Optional[Cell]] = {start: None}
    queue = deque([start])
    yield Event(FRONTIER, start)
    while queue:
        current = queue.popleft()
        yield Event(VISIT, current)
        if current == goal:
            yield from _build_path(prev, goal)
            return
        for nxt in grid.neighbors(current):
            if nxt not in prev:
                prev[nxt] = current
                queue.append(nxt)
                yield Event(FRONTIER, nxt)


def dfs(grid: Grid, start: Cell, goal: Cell) -> Iterator[Event]:
    """Parcours en profondeur : trouve un chemin, rarement le meilleur."""
    prev: Dict[Cell, Optional[Cell]] = {}
    visited: Set[Cell] = set()
    stack: List[Tuple[Cell, Optional[Cell]]] = [(start, None)]
    yield Event(FRONTIER, start)
    while stack:
        current, parent = stack.pop()
        if current in visited:
            continue
        visited.add(current)
        prev[current] = parent
        yield Event(VISIT, current)
        if current == goal:
            yield from _build_path(prev, goal)
            return
        for nxt in reversed(grid.neighbors(current)):
            if nxt not in visited:
                stack.append((nxt, current))
                yield Event(FRONTIER, nxt)


def _weighted_search(
    grid: Grid, start: Cell, goal: Cell, heuristic: Callable[[Cell], int]
) -> Iterator[Event]:
    """Socle commun à Dijkstra (heuristique nulle) et A*."""
    counter = itertools.count()  # départage les égalités de façon déterministe
    best: Dict[Cell, int] = {start: 0}
    prev: Dict[Cell, Optional[Cell]] = {start: None}
    closed: Set[Cell] = set()
    heap = [(heuristic(start), heuristic(start), next(counter), start)]
    yield Event(FRONTIER, start)
    while heap:
        _, _, _, current = heapq.heappop(heap)
        if current in closed:
            continue
        closed.add(current)
        yield Event(VISIT, current)
        if current == goal:
            yield from _build_path(prev, goal)
            return
        for nxt in grid.neighbors(current):
            if nxt in closed:
                continue
            new_cost = best[current] + grid.cost(nxt)
            if new_cost < best.get(nxt, float("inf")):
                best[nxt] = new_cost
                prev[nxt] = current
                h = heuristic(nxt)
                heapq.heappush(heap, (new_cost + h, h, next(counter), nxt))
                yield Event(FRONTIER, nxt)


def dijkstra(grid: Grid, start: Cell, goal: Cell) -> Iterator[Event]:
    """Dijkstra : chemin de coût minimal, explore dans toutes les directions."""
    return _weighted_search(grid, start, goal, lambda _cell: 0)


def astar(grid: Grid, start: Cell, goal: Cell) -> Iterator[Event]:
    """A* : Dijkstra guidé par la distance de Manhattan vers l'arrivée."""
    return _weighted_search(grid, start, goal, lambda cell: manhattan(cell, goal))


def greedy(grid: Grid, start: Cell, goal: Cell) -> Iterator[Event]:
    """Meilleur d'abord glouton : très rapide, mais pas toujours optimal."""
    counter = itertools.count()
    prev: Dict[Cell, Optional[Cell]] = {start: None}
    closed: Set[Cell] = set()
    heap = [(manhattan(start, goal), next(counter), start)]
    yield Event(FRONTIER, start)
    while heap:
        _, _, current = heapq.heappop(heap)
        if current in closed:
            continue
        closed.add(current)
        yield Event(VISIT, current)
        if current == goal:
            yield from _build_path(prev, goal)
            return
        for nxt in grid.neighbors(current):
            if nxt not in prev:
                prev[nxt] = current
                heapq.heappush(heap, (manhattan(nxt, goal), next(counter), nxt))
                yield Event(FRONTIER, nxt)


# --------------------------------------------------------------------------- #
# Catalogue utilisé par l'interface
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class PathAlgorithm:
    name: str
    func: Callable[[Grid, Cell, Cell], Iterator[Event]]
    blurb: str


ALGORITHMS: Dict[str, PathAlgorithm] = {
    algo.name: algo
    for algo in (
        PathAlgorithm(
            "A*",
            astar,
            "Optimal et guidé par une heuristique : le meilleur compromis en général.",
        ),
        PathAlgorithm(
            "Dijkstra",
            dijkstra,
            "Optimal même avec des coûts variables (boue), mais explore dans toutes les directions.",
        ),
        PathAlgorithm(
            "BFS (largeur)",
            bfs,
            "Plus court en nombre de pas, mais ignore le coût de la boue.",
        ),
        PathAlgorithm(
            "DFS (profondeur)",
            dfs,
            "Trouve un chemin, souvent très long et tortueux : aucune garantie d'optimalité.",
        ),
        PathAlgorithm(
            "Glouton (best-first)",
            greedy,
            "Fonce vers l'arrivée : rapide, mais facilement piégé par les obstacles.",
        ),
    )
}


# --------------------------------------------------------------------------- #
# Générateurs de terrains
# --------------------------------------------------------------------------- #
def maze_endpoints(rows: int, cols: int) -> Tuple[Cell, Cell]:
    """Départ et arrivée garantis libres dans un labyrinthe généré par ``generate_maze``."""
    last_row = rows - 2 if (rows - 2) % 2 == 1 else rows - 3
    last_col = cols - 2 if (cols - 2) % 2 == 1 else cols - 3
    return (1, 1), (last_row, last_col)


def generate_maze(
    rows: int, cols: int, seed: Optional[int] = None, braid: float = 0.06
) -> Set[Cell]:
    """Labyrinthe par « recursive backtracker ».

    ``braid`` retire une fraction de murs internes pour créer plusieurs chemins
    possibles (sinon la solution serait unique et tous les algorithmes se valent).
    Retourne l'ensemble des cases-murs.
    """
    rng = random.Random(seed)
    walls: Set[Cell] = {(r, c) for r in range(rows) for c in range(cols)}
    origin = (1, 1)
    walls.discard(origin)
    stack = [origin]
    while stack:
        r, c = stack[-1]
        options = []
        for dr, dc in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            nr, nc = r + dr, c + dc
            if 1 <= nr < rows - 1 and 1 <= nc < cols - 1 and (nr, nc) in walls:
                options.append((nr, nc, dr, dc))
        if options:
            nr, nc, dr, dc = rng.choice(options)
            walls.discard((nr, nc))
            walls.discard((r + dr // 2, c + dc // 2))
            stack.append((nr, nc))
        else:
            stack.pop()

    for r in range(1, rows - 1):
        for c in range(1, cols - 1):
            if (r + c) % 2 == 1 and (r, c) in walls and rng.random() < braid:
                walls.discard((r, c))
    return walls


def random_walls(
    rows: int,
    cols: int,
    density: float = 0.27,
    avoid: Iterable[Cell] = (),
    seed: Optional[int] = None,
) -> Set[Cell]:
    rng = random.Random(seed)
    banned = set(avoid)
    return {
        (r, c)
        for r in range(rows)
        for c in range(cols)
        if (r, c) not in banned and rng.random() < density
    }


def random_mud(
    rows: int,
    cols: int,
    walls: Set[Cell],
    patches: int = 7,
    seed: Optional[int] = None,
) -> Dict[Cell, int]:
    """Taches de boue (coût ``MUD_COST``) posées sur des cases libres."""
    rng = random.Random(seed)
    weights: Dict[Cell, int] = {}
    for _ in range(patches):
        cr, cc = rng.randrange(rows), rng.randrange(cols)
        radius = rng.randint(1, 3)
        for r in range(cr - radius, cr + radius + 1):
            for c in range(cc - radius, cc + radius + 1):
                cell = (r, c)
                if 0 <= r < rows and 0 <= c < cols and cell not in walls:
                    if manhattan(cell, (cr, cc)) <= radius:
                        weights[cell] = MUD_COST
    return weights
