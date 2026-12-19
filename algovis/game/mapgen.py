"""Générateurs de terrains pour le mode Aventure : des cartes variées, pas seulement des labyrinthes."""

from __future__ import annotations

import random
from typing import Iterable, List, Optional, Sequence, Set, Tuple

from algovis.algorithms.pathfinding import Cell, generate_maze, maze_endpoints
from algovis.game.terrain import GameMap

_NEIGHBORS = ((-1, 0), (0, 1), (1, 0), (0, -1))


def protected(m: GameMap, radius: int = 1) -> Set[Cell]:
    """Cases autour des points clés : on n'y pose jamais d'obstacle."""
    cells: Set[Cell] = set()
    for r0, c0 in m.key_points():
        for dr in range(-radius, radius + 1):
            for dc in range(-radius, radius + 1):
                cells.add((r0 + dr, c0 + dc))
    return cells


def blob(
    rng: random.Random,
    m: GameMap,
    key: str,
    size: int,
    center: Optional[Cell] = None,
    replace: Sequence[str] = ("plain",),
    keep_clear: Iterable[Cell] = (),
) -> List[Cell]:
    """Tache organique : croissance aléatoire à partir d'un centre."""
    banned = protected(m) | set(keep_clear)
    if center is None:
        center = (rng.randrange(m.rows), rng.randrange(m.cols))
    cells: List[Cell] = []
    if center not in banned and m.in_bounds(center) and m.terrain(center).key in replace:
        m.set(center, key)
        cells.append(center)
    attempts = 0
    while cells and len(cells) < size and attempts < size * 30:
        attempts += 1
        r, c = rng.choice(cells)
        dr, dc = rng.choice(_NEIGHBORS)
        nxt = (r + dr, c + dc)
        if m.in_bounds(nxt) and nxt not in banned and m.terrain(nxt).key in replace:
            m.set(nxt, key)
            cells.append(nxt)
    return cells


def scatter(
    rng: random.Random,
    m: GameMap,
    key: str,
    count: int,
    size: Tuple[int, int],
    replace: Sequence[str] = ("plain",),
    keep_clear: Iterable[Cell] = (),
    margin: int = 0,
) -> None:
    """Pose ``count`` taches de taille aléatoire ; ``margin`` éloigne les centres des bords."""
    for _ in range(count):
        center = (rng.randrange(margin, m.rows - margin), rng.randrange(margin, m.cols - margin))
        blob(rng, m, key, rng.randint(*size), center, replace, keep_clear)


def river(
    rng: random.Random,
    m: GameMap,
    col: int,
    bridges: int,
    width: int = 2,
    wobble: float = 0.35,
) -> List[int]:
    """Rivière verticale sinueuse avec ``bridges`` ponts. Renvoie les lignes des ponts."""
    keep = protected(m)
    left = col
    offsets: List[int] = []
    for _ in range(m.rows):
        offsets.append(left)
        if rng.random() < wobble:
            left = max(2, min(m.cols - width - 3, left + rng.choice((-1, 1))))
    step = m.rows / bridges
    bridge_rows = sorted({int(step * (i + 0.5) + rng.randint(-1, 1)) % m.rows for i in range(bridges)})
    for r, left in enumerate(offsets):
        for c in range(left, left + width):
            if (r, c) in keep:
                continue
            m.set((r, c), "bridge" if r in bridge_rows else "water")
    return bridge_rows


def hline(m: GameMap, row: int, c0: int, c1: int, key: str = "rock") -> None:
    for c in range(c0, c1 + 1):
        if m.in_bounds((row, c)):
            m.set((row, c), key)


def vline(m: GameMap, col: int, r0: int, r1: int, key: str = "rock") -> None:
    for r in range(r0, r1 + 1):
        if m.in_bounds((r, col)):
            m.set((r, col), key)


def clear_points(m: GameMap) -> None:
    """Garantit que départ, arrivée et étapes sont sur un terrain libre."""
    for cell in m.key_points():
        m.set(cell, "plain")


def free_cell(rng: random.Random, m: GameMap, rows: Tuple[int, int], cols: Tuple[int, int], tries: int = 200) -> Cell:
    """Case de prairie tirée dans une zone : sert à placer les étapes."""
    taken = set(m.key_points())
    for _ in range(tries):
        cell = (rng.randint(*rows), rng.randint(*cols))
        if m.in_bounds(cell) and cell not in taken and m.terrain(cell).key == "plain":
            return cell
    raise RuntimeError("aucune case libre dans la zone")


def maze(rng: random.Random, m: GameMap, braid: float = 0.08) -> None:
    """Remplit la carte avec un labyrinthe (dimensions impaires) et place départ/arrivée."""
    walls = generate_maze(m.rows, m.cols, seed=rng.randrange(10**9), braid=braid)
    for cell in walls:
        m.set(cell, "rock")
    m.start, m.goal = maze_endpoints(m.rows, m.cols)


def free_in_maze(rng: random.Random, m: GameMap, count: int) -> List[Cell]:
    """Cases de couloir réparties dans le labyrinthe, loin du départ et de l'arrivée."""
    if count <= 0:
        return []
    cells = [
        (r, c)
        for r in range(1, m.rows - 1)
        for c in range(1, m.cols - 1)
        if m.terrain((r, c)).passable and (r, c) not in (m.start, m.goal)
    ]
    rng.shuffle(cells)
    picked: List[Cell] = []
    for cell in cells:
        if all(abs(cell[0] - p[0]) + abs(cell[1] - p[1]) > 8 for p in [m.start, m.goal, *picked]):
            picked.append(cell)
            if len(picked) == count:
                break
    return picked
