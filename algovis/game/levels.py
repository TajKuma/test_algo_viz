"""Campagne : 4 mondes, 20 niveaux (missions, choix d'algorithme, prédictions).

Les cartes sont générées avec une graine fixe, puis **validées** : chaque niveau
doit réellement illustrer sa leçon (par exemple, BFS doit être battu par Dijkstra
sur le terrain boueux, le glouton doit tomber dans le piège en U). Si la graine
de base ne convient pas, on essaie la suivante : le résultat reste déterministe,
donc le même pour tout le monde et pour les tests.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

from algovis.game import mapgen as gen
from algovis.game.model import CHOOSE, MISSION, PREDICT, Level, Secondary, World
from algovis.game.rules import optimal_cost, optimal_plan, order_cost, run_attempt
from algovis.game.terrain import GameMap

BFS, DFS, GREEDY, DIJKSTRA, ASTAR = "BFS (largeur)", "DFS (profondeur)", "Glouton (best-first)", "Dijkstra", "A*"

WORLDS: Tuple[World, ...] = (
    World(1, "Vallée de l'Éveil", "Explorer, chercher, comprendre : les premiers pas.", "#22d3ee", "valley", 0),
    World(2, "Marais de Dijkstra", "Tous les pas ne se valent pas : l'énergie compte.", "#f59e0b", "marsh", 6),
    World(3, "Cimes de l'Heuristique", "Regarder vers l'arrivée pour explorer moins.", "#a78bfa", "peaks", 18),
    World(4, "Cité des Livraisons", "Tournées, zones dangereuses et réserves limitées.", "#f472b6", "city", 32),
)


# --------------------------------------------------------------------------- #
# Aides de validation
# --------------------------------------------------------------------------- #
def _cost(lv: Level, algo: str, order=None) -> int:
    return run_attempt(lv, algo, order).cost


def _explored(lv: Level, algo: str, order=None) -> int:
    return run_attempt(lv, algo, order).explored


def _opt(lv: Level) -> int:
    cost = optimal_cost(lv)
    assert cost is not None
    return cost


def _midpoint_explored(lv: Level) -> int:
    order = optimal_plan(lv)[1]
    return (_explored(lv, ASTAR, order) + _explored(lv, DIJKSTRA, order)) // 2


def _astar_clearly_cheaper(lv: Level, factor: float = 1.25) -> bool:
    order = optimal_plan(lv)[1]
    return _explored(lv, ASTAR, order) * factor < _explored(lv, DIJKSTRA, order)


def _explored_goal(lv: Level) -> Tuple[Secondary, ...]:
    n = _midpoint_explored(lv)
    return (Secondary("explore", "max_explored", n, f"Explorer au plus {n} cases"),)


def _near_optimal(extra: int) -> Callable[[Level], Tuple[Secondary, ...]]:
    def make(lv: Level) -> Tuple[Secondary, ...]:
        n = _opt(lv) + extra
        return (Secondary("near", "max_steps", n, f"Arriver en {n} pas ou moins"),)

    return make


def _energy_left(amount: int) -> Callable[[Level], Tuple[Secondary, ...]]:
    def make(lv: Level) -> Tuple[Secondary, ...]:
        return (Secondary("reserve", "energy_left", amount, f"Arriver avec au moins {amount} d'énergie"),)

    return make


def _no_hazard(lv: Level) -> Tuple[Secondary, ...]:
    return (Secondary("safe", "no_hazard", 0, "Ne traverser aucune zone dangereuse"),)


def _use(algo: str) -> Callable[[Level], Tuple[Secondary, ...]]:
    def make(lv: Level) -> Tuple[Secondary, ...]:
        return (Secondary("algo", "algo", algo, f"Réussir avec {algo}"),)

    return make


# --------------------------------------------------------------------------- #
# Constructeurs de cartes
# --------------------------------------------------------------------------- #
def _open_rocks(rows, cols, start, goal, rocks, size=(4, 9)):
    def build(rng: random.Random) -> GameMap:
        m = GameMap.blank(rows, cols, start, goal)
        gen.scatter(rng, m, "rock", rocks, size, margin=1)
        return m

    return build


def _b12(rng: random.Random) -> GameMap:
    m = GameMap.blank(15, 27, (7, 2), (7, 24))
    if rng.random() < 0.5:
        gen.vline(m, 13, 0, 11)
    else:
        gen.vline(m, 13, 3, 14)
    gen.scatter(rng, m, "rock", 4, (3, 6), margin=1)
    return m


def _b13(rng: random.Random) -> GameMap:
    m = GameMap.blank(15, 27, (7, 2), (7, 24))
    gen.river(rng, m, col=12, bridges=3)
    gen.scatter(rng, m, "rock", 4, (3, 6), margin=1)
    return m


def _b14(rng: random.Random) -> GameMap:
    m = GameMap.blank(15, 27, (1, 1), (13, 25))
    gen.maze(rng, m, braid=0.08)
    return m


def _mud_field(rows, cols, start, goal, mud, sand, forest=0, rocks=2):
    def build(rng: random.Random) -> GameMap:
        m = GameMap.blank(rows, cols, start, goal)
        mid = (cols // 4, 3 * cols // 4)
        for _ in range(mud):
            gen.blob(rng, m, "mud", rng.randint(14, 24), (rng.randrange(2, rows - 2), rng.randint(*mid)))
        for _ in range(sand):
            gen.blob(rng, m, "sand", rng.randint(8, 16), (rng.randrange(1, rows - 1), rng.randint(*mid)))
        gen.scatter(rng, m, "forest", forest, (14, 26), margin=1)
        gen.scatter(rng, m, "rock", rocks, (3, 6), margin=1)
        return m

    return build


def _b23(rng: random.Random) -> GameMap:
    m = GameMap.blank(17, 29, (8, 2), (8, 26))
    gen.scatter(rng, m, "forest", 9, (22, 38), margin=0)
    gen.scatter(rng, m, "sand", 3, (8, 14), margin=1)
    gen.scatter(rng, m, "mud", 2, (8, 14), margin=1)
    gen.scatter(rng, m, "rock", 3, (3, 6), margin=1)
    return m


def _rock_field(rng: random.Random) -> GameMap:
    """Beaucoup de roches : le chemin direct est barré, le glouton hésite entre plusieurs contournements."""
    m = GameMap.blank(17, 31, (8, 2), (8, 28))
    gen.scatter(rng, m, "rock", 15, (6, 12), margin=1)
    return m


def _mud_band(rng: random.Random) -> GameMap:
    """Un large ruban de boue en travers du chemin direct, avec des passages libres en haut et en bas."""
    m = GameMap.blank(17, 31, (8, 2), (8, 28))
    c0 = rng.randint(11, 14)
    width = rng.randint(4, 5)
    for r in range(2, 15):
        for c in range(c0, c0 + width):
            m.set((r, c), "mud")
    gen.scatter(rng, m, "rock", 4, (3, 5), margin=1)
    gen.scatter(rng, m, "forest", 2, (10, 16), margin=1)
    return m


def _b34(rng: random.Random) -> GameMap:
    m = GameMap.blank(21, 37, (10, 3), (10, 33))
    gen.scatter(rng, m, "forest", 8, (16, 30), margin=0)
    gen.scatter(rng, m, "mud", 4, (10, 16), margin=1)
    gen.scatter(rng, m, "sand", 4, (10, 16), margin=1)
    gen.scatter(rng, m, "rock", 7, (4, 9), margin=1)
    return m


def _b41(rng: random.Random) -> GameMap:
    m = GameMap.blank(15, 27, (7, 2), (7, 24))
    gen.scatter(rng, m, "forest", 5, (14, 24), margin=0)
    gen.scatter(rng, m, "rock", 3, (3, 6), margin=1)
    m.stops = [gen.free_cell(rng, m, (2, 12), (9, 17))]
    return m


def _b42(rng: random.Random) -> GameMap:
    m = GameMap.blank(17, 29, (8, 2), (8, 26))
    for _ in range(3):
        gen.blob(rng, m, "hazard", rng.randint(16, 26), (rng.randrange(3, 14), rng.randint(9, 19)))
    gen.scatter(rng, m, "forest", 2, (12, 20), margin=1)
    gen.scatter(rng, m, "rock", 4, (3, 6), margin=1)
    return m


def _b43(rng: random.Random) -> GameMap:
    m = GameMap.blank(19, 33, (9, 2), (9, 30))
    m.stops = [(rng.randint(2, 5), rng.randint(22, 27)), (rng.randint(13, 16), rng.randint(9, 14)), (rng.randint(2, 5), rng.randint(9, 14))]
    gen.scatter(rng, m, "forest", 5, (14, 26), margin=0)
    gen.scatter(rng, m, "mud", 2, (8, 12), margin=1)
    gen.scatter(rng, m, "rock", 5, (3, 7), margin=1)
    gen.clear_points(m)
    return m


def _b44(rng: random.Random) -> GameMap:
    m = GameMap.blank(15, 27, (1, 1), (13, 25))
    gen.maze(rng, m, braid=0.08)
    m.stops = gen.free_in_maze(rng, m, 1)
    for _ in range(9):
        gen.blob(rng, m, "mud", rng.randint(3, 6), (rng.randrange(1, 14), rng.randrange(1, 26)))
    gen.clear_points(m)
    return m


def _b45(rng: random.Random) -> GameMap:
    m = GameMap.blank(21, 37, (10, 3), (10, 33))
    m.stops = [(rng.randint(4, 8), rng.randint(24, 29)), (rng.randint(14, 17), rng.randint(14, 20)), (rng.randint(3, 6), rng.randint(10, 15))]
    for _ in range(3):
        gen.blob(rng, m, "hazard", rng.randint(16, 26), (rng.randrange(4, 17), rng.randint(10, 26)))
    gen.scatter(rng, m, "mud", 3, (8, 14), margin=1)
    gen.scatter(rng, m, "forest", 5, (14, 26), margin=0)
    gen.scatter(rng, m, "rock", 5, (4, 8), margin=1)
    gen.clear_points(m)
    return m


# --------------------------------------------------------------------------- #
# Spécifications
# --------------------------------------------------------------------------- #
@dataclass
class Spec:
    id: str
    title: str
    kind: str
    brief: str
    tip: str
    lesson: str
    allowed: Tuple[str, ...]
    build: Callable[[random.Random], GameMap]
    seed: int
    energy_slack: Optional[int] = None
    secondary: Callable[[Level], Tuple[Secondary, ...]] = lambda lv: ()
    validate: Callable[[Level], bool] = lambda lv: True
    challenge: Optional[dict] = None

    @property
    def world(self) -> int:
        return int(self.id.split("-")[0])

    @property
    def index(self) -> int:
        return int(self.id.split("-")[1])


ALL5 = (BFS, DFS, GREEDY, DIJKSTRA, ASTAR)

SPECS: Tuple[Spec, ...] = (
    # ------------------------------------------------------------------ monde 1
    Spec("1-1", "Premiers pas", MISSION,
         "Volt, votre robot-livreur, doit rejoindre la balise B. Lancez BFS : il explore la carte par vagues successives.",
         "BFS visite d'abord toutes les cases à 1 pas, puis à 2 pas, puis à 3 pas… comme une vague qui s'étend.",
         "BFS explore par couches de distance croissante : il trouve toujours le chemin le plus court en nombre de pas.",
         (BFS,), _open_rocks(13, 23, (6, 2), (6, 20), 7), 101),
    Spec("1-2", "Le détour", MISSION,
         "Une muraille coupe la vallée. Comparez deux façons de chercher : en largeur (BFS) ou en profondeur (DFS).",
         "Essayez les deux ! Les étoiles récompensent la qualité du chemin, pas la vitesse de l'algorithme.",
         "DFS trouve un chemin, pas forcément le meilleur : il fonce dans une direction jusqu'au bout avant de revenir. BFS garantit le plus court en pas.",
         (BFS, DFS), _b12, 111,
         secondary=_near_optimal(2), validate=lambda lv: _cost(lv, DFS) >= 1.3 * _opt(lv)),
    Spec("1-3", "La rivière", MISSION,
         "Une rivière traverse la vallée : seuls les ponts permettent de passer. Le glouton fait son entrée : il fonce droit vers la balise.",
         "Le glouton choisit toujours la case la plus proche de B à vol d'oiseau. Rapide… mais est-ce prudent ?",
         "Un algorithme guidé par la seule distance (le glouton) explore peu mais n'offre aucune garantie : ici, seul BFS assure le chemin le plus court.",
         (BFS, DFS, GREEDY), _b13, 121,
         secondary=_near_optimal(2), validate=lambda lv: _cost(lv, DFS) >= 1.2 * _opt(lv)),
    Spec("1-4", "Le gardien du labyrinthe", MISSION,
         "Le vieux gardien n'a laissé que très peu d'énergie à Volt : un chemin trop long, et c'est la panne.",
         "Chaque case coûte 1 énergie. Surveillez la jauge : si elle atteint zéro, Volt s'arrête.",
         "Le plus court chemin n'est pas un luxe : quand l'énergie est comptée, un algorithme sans garantie d'optimalité peut vous laisser en panne.",
         (BFS, DFS, GREEDY), _b14, 131, energy_slack=6,
         secondary=_energy_left(4), validate=lambda lv: _cost(lv, DFS) > lv.energy),
    Spec("1-5", "Quel guide choisir ?", CHOOSE,
         "Avant de partir, le guide du village vous pose une question sur ce que vous venez d'apprendre.",
         "Pensez à ce que chaque algorithme garantit — et à ce qu'il ne garantit pas.",
         "Sur un terrain où toutes les cases coûtent 1, BFS garantit le plus court chemin. DFS et le glouton peuvent très bien trouver un chemin plus long.",
         (BFS, DFS, GREEDY), _open_rocks(15, 27, (7, 2), (7, 24), 9), 141,
         challenge={"prompt": "Toutes les cases coûtent 1 et il faut le chemin le plus court garanti. Quel algorithme choisir ?",
                    "options": [DFS, GREEDY, BFS], "correct": [BFS], "criterion": "min_steps"}),
    # ------------------------------------------------------------------ monde 2
    Spec("2-1", "Terrain boueux", MISSION,
         "La boue coûte 5 d'énergie par case, le sable 3, la forêt 2. Compter les pas ne suffit plus.",
         "Observez la légende : le chemin le plus court n'est plus forcément le moins cher.",
         "Quand les cases ont des coûts différents, BFS (qui compte des pas) n'est plus optimal. Dijkstra minimise la somme des coûts.",
         (BFS, DIJKSTRA), _mud_field(15, 27, (7, 2), (7, 24), 3, 3, 0, 2), 201, energy_slack=12,
         secondary=_energy_left(8), validate=lambda lv: _cost(lv, BFS) >= _opt(lv) + 6),
    Spec("2-2", "Panne sèche", MISSION,
         "La batterie de Volt est presque vide. Un seul genre de chemin est assez économe pour arriver.",
         "Il n'y a presque aucune marge : seul le chemin le moins cher passera.",
         "Dijkstra explore les cases par coût cumulé croissant : le premier chemin qu'il valide est de coût minimal.",
         (BFS, DFS, DIJKSTRA), _mud_field(15, 27, (7, 2), (7, 24), 4, 2, 3, 2), 211, energy_slack=2,
         secondary=_use(DIJKSTRA), validate=lambda lv: _cost(lv, BFS) > lv.energy),
    Spec("2-3", "Forêt et clairières", MISSION,
         "Des clairières serpentent dans la forêt dense. Un détour par une clairière coûte moins cher que de couper à travers les arbres.",
         "A* arrive : c'est Dijkstra, guidé par la distance à l'arrivée. Comparez ce qu'ils explorent.",
         "A* trouve le même coût minimal que Dijkstra en explorant moins de cases, car il privilégie celles qui se rapprochent de l'arrivée.",
         (BFS, GREEDY, DIJKSTRA, ASTAR), _b23, 221,
         secondary=_explored_goal,
         validate=lambda lv: _cost(lv, BFS) >= _opt(lv) + 4 and _astar_clearly_cheaper(lv)),
    Spec("2-4", "Prédire Dijkstra", PREDICT,
         "Avant de lancer l'algorithme, anticipez son comportement : lequel de ces trois chemins Dijkstra va-t-il suivre ?",
         "Dijkstra additionne les coûts. Cherchez le chemin qui dépense le moins d'énergie, pas celui qui paraît le plus direct.",
         "Dijkstra choisit le chemin de coût minimal, même s'il est plus long en nombre de pas.",
         (DIJKSTRA,), _mud_field(15, 27, (7, 2), (7, 24), 3, 3, 0, 3), 231,
         challenge={"prompt": "Volt va lancer Dijkstra. Quel chemin va-t-il emprunter ?", "target": DIJKSTRA,
                    "others": [BFS, DFS, GREEDY]},
         validate=lambda lv: _cost(lv, BFS) >= _opt(lv) + 4),
    Spec("2-5", "Le bon outil", CHOOSE,
         "Le maître du marais vous interroge : saurez-vous choisir le bon outil ?",
         "Que doit-on minimiser : le nombre de pas, ou la somme des coûts ?",
         "Dès que les coûts diffèrent, seul un algorithme qui additionne les coûts (Dijkstra, ou A*) garantit l'énergie minimale.",
         (BFS, DFS, GREEDY, DIJKSTRA), _mud_field(15, 27, (7, 2), (7, 24), 3, 3, 0, 3), 241,
         challenge={"prompt": "Les cases ont des coûts différents et on veut dépenser le moins d'énergie possible. Quel algorithme le garantit ?",
                    "options": [BFS, DFS, GREEDY, DIJKSTRA], "correct": [DIJKSTRA], "criterion": "min_cost"},
         validate=lambda lv: _cost(lv, BFS) >= _opt(lv) + 4),
    # ------------------------------------------------------------------ monde 3
    Spec("3-1", "Plaine immense", MISSION,
         "Une plaine immense s'étend devant Volt. Dijkstra et A* trouveront tous deux le meilleur chemin : lequel y arrive en explorant le moins ?",
         "Les étoiles dépendent de la qualité du chemin. L'objectif bonus, lui, récompense l'économie de calcul.",
         "Dans un espace dégagé, A* file presque droit vers l'arrivée alors que Dijkstra s'étale en cercle autour du départ.",
         (DIJKSTRA, ASTAR), _open_rocks(21, 37, (10, 3), (10, 33), 8, (3, 7)), 301,
         secondary=_explored_goal, validate=lambda lv: _astar_clearly_cheaper(lv, 1.6)),
    Spec("3-2", "Le glouton s'égare", MISSION,
         "Des éboulis de roche barrent la route directe. Le glouton fonce vers la balise : saura-t-il trouver le bon contournement ?",
         "Essayez le glouton, puis A*. Comparez la longueur des chemins : l'un des deux n'a aucune garantie.",
         "Le glouton ne regarde que la distance restante à vol d'oiseau : sans garantie, il peut suivre un chemin bien plus long que nécessaire. A* ajoute le coût déjà payé à cette estimation et reste optimal.",
         (BFS, GREEDY, DIJKSTRA, ASTAR), _rock_field, 311,
         secondary=_explored_goal,
         validate=lambda lv: _cost(lv, GREEDY) >= 1.25 * _opt(lv) and _astar_clearly_cheaper(lv, 1.1)),
    Spec("3-3", "L'art d'explorer peu", CHOOSE,
         "L'ermite des cimes vous demande de formuler le meilleur compromis entre qualité et effort de calcul.",
         "Deux algorithmes sont optimaux. Lequel explore le moins ?",
         "A* est optimal comme Dijkstra, mais son heuristique l'oriente vers l'arrivée : il explore beaucoup moins de cases.",
         (DFS, GREEDY, DIJKSTRA, ASTAR), _open_rocks(21, 37, (10, 3), (10, 33), 6, (3, 7)), 331,
         challenge={"prompt": "Il faut un chemin optimal en explorant le moins de cases possible. Quel algorithme choisir ?",
                    "options": [DFS, GREEDY, DIJKSTRA, ASTAR], "correct": [ASTAR], "criterion": "min_cost_min_explored"},
         validate=lambda lv: _astar_clearly_cheaper(lv, 1.6) and _cost(lv, GREEDY) >= _opt(lv) + 2),
    Spec("3-4", "Terres mêlées", MISSION,
         "Forêts, sable et boue se mélangent sur de grandes distances. Trouvez la route la moins chère.",
         "Un chemin qui évite les terrains lourds peut être bien plus long… et pourtant plus économe.",
         "Avec des terrains variés, A* conserve la garantie d'optimalité tant que son heuristique ne surestime pas : chaque case coûtant au moins 1, la distance de Manhattan convient.",
         (GREEDY, DIJKSTRA, ASTAR), _b34, 341,
         secondary=_explored_goal, validate=lambda lv: _astar_clearly_cheaper(lv, 1.3)),
    Spec("3-5", "Prédire le glouton", PREDICT,
         "Dernière épreuve des cimes : anticipez le chemin du glouton face à un large ruban de boue.",
         "Le glouton choisit toujours la case la plus proche de l'arrivée à vol d'oiseau, sans regarder ce que coûte le terrain.",
         "Le glouton se laisse attirer par le chemin direct : il n'a aucune mémoire du coût déjà dépensé et ignore le prix des cases. Un ruban de boue ne lui fait pas peur.",
         (GREEDY,), _mud_band, 351,
         challenge={"prompt": "Volt lance le glouton. Quel chemin va-t-il suivre ?", "target": GREEDY,
                    "others": [ASTAR, DFS, BFS]},
         validate=lambda lv: _cost(lv, GREEDY) >= 1.2 * _opt(lv)),
    # ------------------------------------------------------------------ monde 4
    Spec("4-1", "Colis express", MISSION,
         "Volt doit d'abord récupérer un colis à l'étape 1, puis le livrer en B. L'algorithme cherche chaque tronçon l'un après l'autre.",
         "Chaque tronçon est une recherche à part entière : les cases explorées s'additionnent.",
         "Une livraison à étapes se résout tronçon par tronçon : on relance le même algorithme du point courant vers le suivant.",
         (BFS, DIJKSTRA, ASTAR), _b41, 401,
         secondary=_explored_goal, validate=lambda lv: _astar_clearly_cheaper(lv, 1.15)),
    Spec("4-2", "Zones interdites", MISSION,
         "Des champs instables barrent le passage : 9 d'énergie la case, et un incident à chaque traversée.",
         "BFS et DFS ignorent les coûts : ils traversent sans hésiter. Dijkstra et A* contournent si c'est rentable.",
         "Un coût élevé n'est pas un mur : un algorithme qui additionne les coûts traversera une zone dangereuse seulement si le détour coûte plus cher.",
         (BFS, DFS, DIJKSTRA, ASTAR), _b42, 411,
         secondary=_no_hazard,
         validate=lambda lv: run_attempt(lv, BFS).hazards > 0 and run_attempt(lv, DIJKSTRA).hazards == 0),
    Spec("4-3", "La tournée", MISSION,
         "Trois colis à ramasser, dans l'ordre de votre choix. Cliquez les étapes pour fixer l'ordre de passage.",
         "L'ordre de visite change tout le coût du trajet : un vrai problème de voyageur de commerce.",
         "L'algorithme de chemin trouve la meilleure route entre deux points ; choisir l'ordre des étapes est un autre problème, et il peut coûter bien plus cher si on le néglige.",
         (DIJKSTRA, ASTAR), _b43, 421,
         secondary=_explored_goal,
         validate=lambda lv: order_cost(lv, lv.stops) >= 1.15 * _opt(lv) and _astar_clearly_cheaper(lv, 1.1)),
    Spec("4-4", "Labyrinthe sous contrainte", MISSION,
         "Un labyrinthe semé de boue, une étape à ne pas oublier, et une réserve d'énergie très juste.",
         "Dans un labyrinthe, le plus court en pas n'est pas toujours le moins cher : la boue se cache dans les couloirs.",
         "Un labyrinthe n'a pas de zone « libre » à contourner : c'est le coût de chaque couloir qui décide, et seuls Dijkstra et A* l'additionnent.",
         (BFS, GREEDY, DIJKSTRA, ASTAR), _b44, 431, energy_slack=3,
         secondary=_use(ASTAR), validate=lambda lv: _cost(lv, BFS) > lv.energy),
    Spec("4-5", "La grande livraison", MISSION,
         "Trois étapes, des zones dangereuses, de la boue et une réserve limitée : tout ce que vous avez appris est nécessaire.",
         "Choisissez d'abord l'ordre des étapes, puis l'algorithme. Une mauvaise combinaison vous laissera en panne.",
         "Un problème réel combine plusieurs choix : l'ordre des étapes, l'algorithme de chemin et la gestion de l'énergie. Chacun a des conséquences mesurables.",
         ALL5, _b45, 441, energy_slack=8,
         secondary=_no_hazard,
         validate=lambda lv: _cost(lv, BFS) > lv.energy and order_cost(lv, lv.stops) > lv.energy),
)


# --------------------------------------------------------------------------- #
# Construction
# --------------------------------------------------------------------------- #
MAX_TRIES = 400


def build_level(spec: Spec) -> Level:
    last_error = "validation"
    for attempt in range(MAX_TRIES):
        seed = spec.seed + attempt
        rng = random.Random(seed)
        game_map = spec.build(rng)
        level = Level(
            id=spec.id, world=spec.world, index=spec.index, title=spec.title, kind=spec.kind,
            brief=spec.brief, tip=spec.tip, lesson=spec.lesson, map=game_map,
            allowed=spec.allowed, challenge=spec.challenge, seed=seed,
        )
        cost = optimal_cost(level)
        if cost is None:
            last_error = "insoluble"
            continue
        if spec.energy_slack is not None:
            level.energy = cost + spec.energy_slack
        if not spec.validate(level):
            continue
        level.secondary = spec.secondary(level)
        return level
    raise RuntimeError(f"niveau {spec.id} : aucune carte valide ({last_error}) en {MAX_TRIES} essais")


_LEVELS: Dict[str, Level] = {}


def all_levels() -> List[Level]:
    """Tous les niveaux dans l'ordre de la campagne (construits une seule fois)."""
    if not _LEVELS:
        for spec in SPECS:
            _LEVELS[spec.id] = build_level(spec)
    return [_LEVELS[s.id] for s in SPECS]


def get_level(level_id: str) -> Level:
    all_levels()
    return _LEVELS[level_id]


def levels_of(world: int) -> List[Level]:
    return [lv for lv in all_levels() if lv.world == world]


def get_world(number: int) -> World:
    return WORLDS[number - 1]
