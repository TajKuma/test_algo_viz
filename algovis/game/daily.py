"""Carte du jour : un colis à livrer de A à B, avec un terrain nouveau chaque jour.

La carte ne dépend que de la date : tous les joueurs ont le même colis le même jour, et les tests
peuvent la reconstruire. Elle est validée comme n'importe quel niveau : soluble, avec un terrain
à coûts variés (BFS et le glouton ne peuvent donc pas viser les trois étoiles) et un meilleur
algorithme qui atteint réellement les trois étoiles.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date
from typing import Callable, Dict, List, Tuple

from algovis.game import mapgen as gen
from algovis.game.levels import ALL5, ASTAR, CP, DIJKSTRA, EXP, OPT, Spec, _astar_clearly_cheaper, build_level
from algovis.game.model import MISSION, Level
from algovis.game.rules import Context, run_attempt, score_attempt
from algovis.game.terrain import GameMap

SIZES = ((15, 27), (17, 29), (19, 33), (21, 37))


@dataclass(frozen=True)
class Theme:
    name: str  # l'obstacle du jour
    story: str
    tip: str
    lesson: str
    build: Callable[[random.Random, int, int, int], GameMap]  # rng, lignes, colonnes, nombre d'étapes
    hazards: bool = False
    max_stops: int = 2


def _blank(rows: int, cols: int) -> GameMap:
    return GameMap.blank(rows, cols, (rows // 2, 2), (rows // 2, cols - 3))


def _stops(rng: random.Random, m: GameMap, count: int) -> None:
    cols = m.cols
    for i in range(count):
        lo = 6 + i * (cols - 14) // max(count, 1)
        m.stops.append(gen.free_cell(rng, m, (1, m.rows - 2), (lo, min(cols - 6, lo + (cols - 14) // max(count, 1)))))


def _swamp(rng, rows, cols, stops) -> GameMap:
    m = _blank(rows, cols)
    mid = (cols // 4, 3 * cols // 4)
    for _ in range(rng.randint(3, 5)):
        gen.blob(rng, m, "mud", rng.randint(14, 26), (rng.randrange(2, rows - 2), rng.randint(*mid)))
    for _ in range(2):
        gen.blob(rng, m, "sand", rng.randint(8, 16), (rng.randrange(1, rows - 1), rng.randint(*mid)))
    gen.scatter(rng, m, "rock", 3, (3, 6), margin=1)
    _stops(rng, m, stops)
    return m


def _river_theme(rng, rows, cols, stops) -> GameMap:
    m = _blank(rows, cols)
    gen.river(rng, m, col=cols // 2 - 1, bridges=rng.randint(2, 3))
    gen.scatter(rng, m, "forest", 4, (12, 22), margin=0)
    gen.scatter(rng, m, "rock", 3, (3, 6), margin=1)
    _stops(rng, m, min(stops, 1))
    return m


def _toxic(rng, rows, cols, stops) -> GameMap:
    m = _blank(rows, cols)
    for _ in range(rng.randint(3, 4)):
        gen.blob(rng, m, "hazard", rng.randint(16, 26), (rng.randrange(3, rows - 3), rng.randint(cols // 4, 3 * cols // 4)))
    gen.scatter(rng, m, "mud", 2, (8, 14), margin=1)
    gen.scatter(rng, m, "forest", 3, (12, 20), margin=1)
    gen.scatter(rng, m, "rock", 3, (3, 6), margin=1)
    _stops(rng, m, stops)
    return m


def _roadworks(rng, rows, cols, stops) -> GameMap:
    m = _blank(rows, cols)
    gen.scatter(rng, m, "rock", rng.randint(8, 12), (4, 9), margin=1)
    gen.scatter(rng, m, "sand", 4, (10, 16), margin=1)
    gen.scatter(rng, m, "mud", 2, (8, 12), margin=1)
    _stops(rng, m, stops)
    return m


def _jungle(rng, rows, cols, stops) -> GameMap:
    m = _blank(rows, cols)
    gen.scatter(rng, m, "forest", rng.randint(7, 10), (16, 30), margin=0)
    gen.scatter(rng, m, "mud", 3, (10, 16), margin=1)
    gen.scatter(rng, m, "rock", 4, (3, 7), margin=1)
    _stops(rng, m, stops)
    return m


def _muddy_maze(rng, rows, cols, stops) -> GameMap:
    m = _blank(rows, cols)
    m.start, m.goal = (1, 1), (rows - 2, cols - 2)
    gen.maze(rng, m, braid=0.1)
    m.stops = gen.free_in_maze(rng, m, 1) if stops else []
    for _ in range(rows // 2 + 3):
        gen.blob(rng, m, "mud", rng.randint(3, 6), (rng.randrange(1, rows - 1), rng.randrange(1, cols - 1)))
    gen.clear_points(m)
    return m


THEMES: Tuple[Theme, ...] = (
    Theme("Marais boueux", "Des pluies ont transformé le chemin en marécage.",
          "La boue coûte 5 : un détour de quelques cases vaut souvent mieux qu'un chemin direct.",
          "Quand les cases ont des coûts différents, seul Dijkstra (ou A*) garantit le moins cher.", _swamp),
    Theme("Rivière en crue", "Le pont principal est fermé : il faut trouver le bon passage.",
          "Seuls les ponts permettent de traverser l'eau. Comparez les passages possibles.",
          "Un obstacle infranchissable force un détour ; l'algorithme doit explorer tous les passages.", _river_theme, max_stops=1),
    Theme("Zone toxique", "Un nuage chimique recouvre une partie du quartier.",
          "Traverser une zone toxique coûte 9 : contournez-la sauf si le détour est énorme.",
          "Un coût très élevé n'interdit rien : l'algorithme optimal arbitre entre détour et traversée.", _toxic, hazards=True),
    Theme("Chantier", "Des travaux bloquent la moitié des rues.",
          "Beaucoup d'obstacles : le chemin direct est souvent barré.",
          "Les obstacles rendent les heuristiques gloutonnes imprévisibles ; Dijkstra et A* restent fiables.", _roadworks),
    Theme("Forêt dense", "Le raccourci passe par un bois épais.",
          "La forêt coûte 2 : elle ralentit sans bloquer.",
          "Un terrain à coût modéré se contourne rarement : il faut peser chaque option.", _jungle),
    Theme("Labyrinthe boueux", "Le client habite au fond d'un dédale de ruelles inondées.",
          "Dans un labyrinthe, la boue peut rendre un couloir plus long moins cher qu'un couloir court.",
          "Dans un labyrinthe à coûts, le chemin le plus court en pas n'est pas le moins cher.", _muddy_maze, max_stops=1),
)


def _spec(day: date) -> Spec:
    rng = random.Random(int(day.strftime("%Y%m%d")))
    theme = rng.choice(THEMES)
    rows, cols = rng.choice(SIZES)
    stops = rng.randint(0, theme.max_stops)
    slack = rng.choice((None, None, 10, 6))
    seed = rng.randrange(10**6)
    t3 = [OPT]
    if rng.random() < 0.4:
        t3.append(EXP)

    def build(r: random.Random) -> GameMap:
        return theme.build(r, rows, cols, stops)

    def validate(lv: Level) -> bool:
        if not lv.map.has_variable_costs:
            return False
        for algo in (DIJKSTRA, ASTAR):
            res = score_attempt(lv, run_attempt(lv, algo), Context(tried=frozenset(ALL5)))
            if res.stars == 3:
                break
        else:
            return False
        if EXP in t3 and not _astar_clearly_cheaper(lv, 1.25):
            return False
        return True

    tail = f" Étapes à passer : {stops}." if stops else ""
    energy = " Batterie limitée : ne gaspillez rien." if slack is not None else ""
    return Spec(
        "0-1", f"Colis du jour : {theme.name}", MISSION,
        f"{theme.story}{tail}{energy} Même colis pour tous aujourd'hui.",
        theme.tip, theme.lesson, ALL5, build, seed,
        energy_slack=slack, t2=(CP,), t3=tuple(t3), validate=validate,
    )


_CACHE: Dict[str, Level] = {}


def daily_level(day: date) -> Level:
    key = day.isoformat()
    if key not in _CACHE:
        level = build_level(_spec(day))
        level.id, level.world, level.index, level.daily = f"daily-{key}", 0, 0, key
        _CACHE[key] = level
    return _CACHE[key]


def today() -> date:
    return date.today()
