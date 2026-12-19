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
from algovis.game.model import (
    CHOOSE, COMPARED, COST_PAR, EXPLORED_MAX, GUARANTEED, MISSION, NO_HAZARD, OPTIMAL, PREDICT, PRETEST_OK,
    PRETEST_PERFECT, Criterion, Level, Question, World,
)
from algovis.game.rules import optimal_cost, optimal_plan, order_cost, run_attempt
from algovis.game.terrain import GameMap

BFS, DFS, GREEDY, DIJKSTRA, ASTAR = "BFS (largeur)", "DFS (profondeur)", "Glouton (best-first)", "Dijkstra", "A*"

WORLDS: Tuple[World, ...] = (
    World(1, "Vallée de l'Éveil", "Tutoriel : BFS, DFS et le glouton.", "#22d3ee", "valley", 0),
    World(2, "Marais de Dijkstra", "Terrains à coûts variés et Dijkstra.", "#f59e0b", "marsh", 7),
    World(3, "Cimes de l'Heuristique", "Heuristiques et A* : explorer moins.", "#a78bfa", "peaks", 18),
    World(4, "Cité des Livraisons", "Tournées, risques et épreuve finale.", "#f472b6", "city", 32),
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


# --------------------------------------------------------------------------- #
# Constructeurs de cartes
# --------------------------------------------------------------------------- #
def _open_rocks(rows, cols, start, goal, rocks, size=(4, 9)):
    def build(rng: random.Random) -> GameMap:
        m = GameMap.blank(rows, cols, start, goal)
        gen.scatter(rng, m, "rock", rocks, size, margin=1)
        return m

    return build


def _rock_field(rows, cols, start, goal, rocks, size):
    """Beaucoup de roches : le chemin direct est barré, le glouton hésite entre plusieurs contournements."""

    def build(rng: random.Random) -> GameMap:
        m = GameMap.blank(rows, cols, start, goal)
        gen.scatter(rng, m, "rock", rocks, size, margin=1)
        return m

    return build


def _river(rng: random.Random) -> GameMap:
    m = GameMap.blank(15, 27, (7, 2), (7, 24))
    gen.river(rng, m, col=12, bridges=3)
    gen.scatter(rng, m, "rock", 4, (3, 6), margin=1)
    return m


def _maze(rows, cols, braid=0.08):
    def build(rng: random.Random) -> GameMap:
        m = GameMap.blank(rows, cols, (1, 1), (rows - 2, cols - 2))
        gen.maze(rng, m, braid=braid)
        return m

    return build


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


def _mixed(rng: random.Random) -> GameMap:
    m = GameMap.blank(21, 37, (10, 3), (10, 33))
    gen.scatter(rng, m, "forest", 8, (16, 30), margin=0)
    gen.scatter(rng, m, "mud", 4, (10, 16), margin=1)
    gen.scatter(rng, m, "sand", 4, (10, 16), margin=1)
    gen.scatter(rng, m, "rock", 7, (4, 9), margin=1)
    return m


def _swamp_boss(rng: random.Random) -> GameMap:
    m = GameMap.blank(17, 29, (8, 2), (8, 26))
    for _ in range(3):
        gen.blob(rng, m, "mud", rng.randint(14, 24), (rng.randrange(2, 15), rng.randint(7, 21)))
    for _ in range(2):
        gen.blob(rng, m, "hazard", rng.randint(14, 22), (rng.randrange(3, 14), rng.randint(9, 19)))
    gen.scatter(rng, m, "forest", 3, (12, 20), margin=1)
    gen.scatter(rng, m, "rock", 3, (3, 6), margin=1)
    return m


def _hazards(rng: random.Random) -> GameMap:
    m = GameMap.blank(17, 29, (8, 2), (8, 26))
    for _ in range(3):
        gen.blob(rng, m, "hazard", rng.randint(16, 26), (rng.randrange(3, 14), rng.randint(9, 19)))
    gen.scatter(rng, m, "forest", 2, (12, 20), margin=1)
    gen.scatter(rng, m, "rock", 4, (3, 6), margin=1)
    return m


def _delivery(rng: random.Random) -> GameMap:
    m = GameMap.blank(15, 27, (7, 2), (7, 24))
    gen.scatter(rng, m, "forest", 5, (14, 24), margin=0)
    gen.scatter(rng, m, "rock", 3, (3, 6), margin=1)
    m.stops = [gen.free_cell(rng, m, (2, 12), (9, 17))]
    return m


def _tour(rng: random.Random) -> GameMap:
    m = GameMap.blank(19, 33, (9, 2), (9, 30))
    m.stops = [(rng.randint(2, 5), rng.randint(22, 27)), (rng.randint(13, 16), rng.randint(9, 14)), (rng.randint(2, 5), rng.randint(9, 14))]
    gen.scatter(rng, m, "forest", 5, (14, 26), margin=0)
    gen.scatter(rng, m, "mud", 2, (8, 12), margin=1)
    gen.scatter(rng, m, "rock", 5, (3, 7), margin=1)
    gen.clear_points(m)
    return m


def _muddy_maze(rng: random.Random) -> GameMap:
    m = GameMap.blank(15, 27, (1, 1), (13, 25))
    gen.maze(rng, m, braid=0.08)
    m.stops = gen.free_in_maze(rng, m, 1)
    for _ in range(9):
        gen.blob(rng, m, "mud", rng.randint(3, 6), (rng.randrange(1, 14), rng.randrange(1, 26)))
    gen.clear_points(m)
    return m


def _risky_delivery(rng: random.Random) -> GameMap:
    m = GameMap.blank(17, 29, (8, 2), (8, 26))
    m.stops = [(rng.randint(2, 5), rng.randint(12, 17))]
    for _ in range(3):
        gen.blob(rng, m, "hazard", rng.randint(16, 24), (rng.randrange(4, 14), rng.randint(8, 20)))
    gen.scatter(rng, m, "forest", 3, (12, 20), margin=1)
    gen.scatter(rng, m, "rock", 4, (3, 6), margin=1)
    gen.clear_points(m)
    return m


def _architect(rng: random.Random) -> GameMap:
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
# Questions préalables (la compréhension est vérifiée AVANT de jouer)
# --------------------------------------------------------------------------- #
def Q(prompt: str, correct: int, *options: Tuple[str, str]) -> Question:
    return Question(prompt, tuple(options), correct)


Q_BFS = Q(
    "Dans quel ordre BFS explore-t-il les cases ?", 1,
    ("Il fonce droit vers B, puis corrige si besoin.", "Non : c'est le comportement du glouton, qui se guide sur la distance à B."),
    ("Par vagues : toutes les cases à 1 pas, puis à 2 pas, puis à 3 pas…", "Exact : BFS développe les cases par distance croissante depuis A."),
    ("Il s'enfonce dans un couloir jusqu'au bout avant de revenir.", "Non : c'est DFS. BFS élargit couche après couche."),
)
Q_DFS = Q(
    "Que fait DFS quand il trouve une case libre devant lui ?", 0,
    ("Il continue le plus loin possible dans cette direction, puis revient en arrière.", "Exact : DFS s'enfonce d'abord, et ne revient en arrière qu'en cas d'impasse."),
    ("Il explore d'abord toutes les cases voisines.", "Non : c'est BFS qui élargit couche par couche."),
    ("Il choisit la case la plus proche de B.", "Non : DFS n'a aucune idée d'où se trouve B."),
)
Q_GREEDY = Q(
    "Pourquoi le glouton ne garantit-il pas le chemin le plus court ?", 2,
    ("Parce qu'il explore beaucoup trop de cases.", "Non : il en explore peu. Le problème est ailleurs."),
    ("Parce qu'il oublie les cases qu'il a déjà visitées.", "Non : il les mémorise. Le problème est ailleurs."),
    ("Parce qu'il ne regarde que la distance jusqu'à B, pas le chemin déjà parcouru.", "Exact : une case proche de B à vol d'oiseau peut mener à une impasse."),
)
Q_UNIFORM = Q(
    "Toutes les cases coûtent 1 et la réserve d'énergie est très juste. Quel algorithme garantit d'arriver ?", 0,
    ("BFS : il trouve le chemin le plus court en nombre de pas.", "Exact : à coûts égaux, le plus court en pas est aussi le moins cher."),
    ("DFS : il va tout droit.", "Non : DFS prend le premier chemin trouvé, souvent très long."),
    ("Le glouton : il va droit vers B.", "Non : sans garantie, il peut suivre un long détour."),
)
Q_UNIFORM_COND = Q(
    "BFS donne le chemin le moins coûteux… à quelle condition ?", 1,
    ("Toujours, c'est un algorithme optimal.", "Non : il compte des pas, pas de l'énergie."),
    ("Quand toutes les cases coûtent la même chose.", "Exact : compter les pas équivaut alors à compter le coût."),
    ("Quand la carte est un labyrinthe.", "Non : le terrain n'a pas d'importance, c'est l'uniformité des coûts qui compte."),
)
Q_MUD = Q(
    "La boue coûte 5, la prairie 1. Quel algorithme minimise l'énergie dépensée ?", 2,
    ("BFS : il minimise le nombre de pas.", "Non : il traverse la boue sans s'en soucier."),
    ("DFS : il va au bout.", "Non : aucune garantie sur le coût."),
    ("Dijkstra : il additionne les coûts.", "Exact : il développe toujours la case la moins chère à atteindre."),
)
Q_HAZARD = Q(
    "Une zone dangereuse coûte 9. Dijkstra va-t-il la traverser ?", 1,
    ("Jamais : c'est un obstacle.", "Non : ce n'est pas un mur, juste une case très chère."),
    ("Seulement si le détour coûte plus cher que la traversée.", "Exact : il compare les coûts totaux, pas la dangerosité."),
    ("Toujours : c'est le chemin le plus court en pas.", "Non : ça, c'est BFS, qui ignore les coûts."),
)
Q_ASTAR_WHY = Q(
    "Pourquoi A* explore-t-il moins de cases que Dijkstra pour le même résultat ?", 0,
    ("Son heuristique l'oriente vers l'arrivée.", "Exact : il privilégie les cases qui semblent mener vers B."),
    ("Il ignore les obstacles.", "Non : il les respecte exactement comme Dijkstra."),
    ("Il saute des cases au hasard.", "Non : il reste déterministe et complet."),
)
Q_ADMISSIBLE = Q(
    "A* garde la garantie d'optimalité si son heuristique…", 2,
    ("…est la plus grande possible.", "Non : une valeur trop grande peut tromper la recherche."),
    ("…est toujours égale à zéro.", "Dans ce cas A* devient Dijkstra : c'est correct, mais ce n'est pas la condition."),
    ("…ne surestime jamais le coût restant.", "Exact : c'est l'admissibilité. Manhattan convient car chaque case coûte au moins 1."),
)
Q_ORDER = Q(
    "Pour trois colis à livrer, que doit-on décider EN PLUS du choix de l'algorithme ?", 1,
    ("Rien : l'algorithme gère tout.", "Non : il optimise chaque tronçon, pas l'ordre de visite."),
    ("L'ordre de visite des étapes.", "Exact : chaque tronçon est optimisé, mais l'enchaînement change le coût total."),
    ("La couleur du robot.", "Hélas non, c'est sans effet sur le coût."),
)
Q_WEIGHTED_GUARANTEE = Q(
    "Terrains variés et énergie comptée : quels algorithmes garantissent le coût minimal ?", 1,
    ("BFS et DFS.", "Non : ils ignorent les coûts."),
    ("Dijkstra et A*.", "Exact : tous deux additionnent les coûts (A* avec une heuristique admissible)."),
    ("Le glouton et DFS.", "Non : ni l'un ni l'autre ne garantit quoi que ce soit."),
)
Q_EFFICIENCY = Q(
    "Dijkstra et A* trouvent le même chemin optimal. Lequel explore le moins de cases ?", 0,
    ("A*, grâce à son heuristique.", "Exact : il se concentre sur la direction de B."),
    ("Dijkstra, car il est plus simple.", "Non : il s'étale dans toutes les directions."),
    ("Ils explorent exactement autant.", "Non : l'écart est souvent d'un facteur 3 à 6."),
)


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
    t2: Tuple[str, ...] = ()  # critères du palier « bonne base »
    t3: Tuple[str, ...] = ()  # critères du palier « leçon comprise »
    pretest: Tuple[Question, ...] = ()
    boss: bool = False
    final: bool = False
    validate: Callable[[Level], bool] = lambda lv: True
    challenge: Optional[dict] = None

    @property
    def world(self) -> int:
        return int(self.id.split("-")[0])

    @property
    def index(self) -> int:
        return int(self.id.split("-")[1])


ALL5 = (BFS, DFS, GREEDY, DIJKSTRA, ASTAR)
CP, OPT, EXP, SAFE, GUAR, CMP = COST_PAR, OPTIMAL, EXPLORED_MAX, NO_HAZARD, GUARANTEED, COMPARED

SPECS: Tuple[Spec, ...] = (
    # ============================================================ monde 1 : tutoriel
    Spec("1-1", "BFS", MISSION,
         "Volt, votre robot-livreur, doit rejoindre la balise B. Son premier outil : BFS, la recherche en largeur. Répondez à la question, puis lancez l'algorithme et regardez la vague se propager.",
         "BFS visite d'abord toutes les cases à 1 pas de A, puis à 2 pas, puis à 3 pas… comme une vague qui s'étend.",
         "BFS explore par couches de distance croissante : il trouve toujours le chemin le plus court en nombre de pas.",
         (BFS,), _open_rocks(13, 23, (6, 2), (6, 20), 7), 101, pretest=(Q_BFS,)),
    Spec("1-2", "DFS", MISSION,
         "Voici DFS, la recherche en profondeur. Une rivière coupe la vallée : lancez DFS, puis BFS, et comparez leurs chemins.",
         "DFS fonce dans une direction jusqu'à l'impasse avant de revenir. Il trouve un chemin, rarement le meilleur.",
         "DFS s'arrête au premier chemin trouvé, sans chercher à raccourcir : il n'offre aucune garantie sur la longueur.",
         (BFS, DFS), _river, 111, t2=(CP,), t3=(OPT, CMP), pretest=(Q_DFS,),
         validate=lambda lv: _cost(lv, DFS) >= 1.3 * _opt(lv)),
    Spec("1-3", "Glouton", MISSION,
         "Voici le glouton (best-first) : il fonce vers B en choisissant toujours la case la plus proche à vol d'oiseau. Des éboulis barrent la route. Testez-le, puis comparez.",
         "Rapide, peu d'exploration… mais est-ce fiable ? Comparez son chemin à celui de BFS.",
         "Le glouton ne regarde que la distance jusqu'à B : il explore peu, mais sans garantie. Il peut s'engager dans un détour trop long.",
         (BFS, DFS, GREEDY), _rock_field(15, 27, (7, 2), (7, 24), 14, (6, 11)), 121, t2=(CP,), t3=(OPT, CMP), pretest=(Q_GREEDY,),
         validate=lambda lv: _cost(lv, GREEDY) >= 1.25 * _opt(lv) and _cost(lv, DFS) >= 1.25 * _opt(lv)),
    Spec("1-4", "Énergie", MISSION,
         "Volt n'a plus beaucoup de batterie : chaque case coûte 1 énergie, et la jauge ne se recharge pas. Un chemin trop long, et c'est la panne.",
         "Surveillez la jauge : à zéro, Volt s'arrête. Choisissez l'algorithme qui garantit le plus court.",
         "Quand l'énergie est comptée, un chemin trop long est un échec : il faut un algorithme qui garantit le plus court (ici BFS, car toutes les cases coûtent 1).",
         (BFS, DFS, GREEDY), _maze(15, 27), 131, energy_slack=6, t2=(CP,), t3=(OPT,),
         validate=lambda lv: _cost(lv, DFS) > lv.energy),
    Spec("1-5", "Le Gardien du Labyrinthe", MISSION,
         "Le Gardien ne laisse passer que les livreurs qui ont compris. Un grand labyrinthe, une réserve d'énergie minuscule : tout ce que vous avez appris dans la vallée est nécessaire.",
         "Répondez aux deux questions, puis choisissez l'algorithme qui garantit d'arriver avec si peu d'énergie.",
         "Boss du monde 1 : à coûts égaux, BFS garantit le plus court ; DFS et le glouton peuvent échouer. Cette garantie ne vaut que lorsque toutes les cases coûtent pareil.",
         (BFS, DFS, GREEDY), _maze(17, 31, 0.1), 141, energy_slack=3, t2=(CP,), t3=(OPT,), pretest=(Q_UNIFORM, Q_UNIFORM_COND),
         boss=True, validate=lambda lv: _cost(lv, DFS) > lv.energy and _cost(lv, GREEDY) > lv.energy),
    # ============================================================ monde 2 : coûts
    Spec("2-1", "Coûts de terrain", MISSION,
         "La boue coûte 5 d'énergie par case, le sable 3, la forêt 2. Compter les pas ne suffit plus.",
         "Observez la légende : le chemin le plus court n'est plus forcément le moins cher. Essayez BFS puis Dijkstra.",
         "Quand les cases ont des coûts différents, BFS (qui compte des pas) n'est plus optimal. Dijkstra minimise la somme des coûts.",
         (BFS, DIJKSTRA), _mud_field(15, 27, (7, 2), (7, 24), 3, 3, 0, 2), 201, t2=(CP,), t3=(OPT,),
         validate=lambda lv: _cost(lv, BFS) >= _opt(lv) + 6),
    Spec("2-2", "Prédire Dijkstra", PREDICT,
         "Avant de lancer l'algorithme, anticipez son comportement : lequel de ces trois chemins Dijkstra va-t-il suivre ?",
         "Dijkstra additionne les coûts. Cherchez le chemin qui dépense le moins d'énergie, pas celui qui paraît le plus direct.",
         "Dijkstra choisit le chemin de coût minimal, même s'il est plus long en nombre de pas.",
         (DIJKSTRA,), _mud_field(15, 27, (7, 2), (7, 24), 3, 3, 0, 3), 231,
         challenge={"prompt": "Volt va lancer Dijkstra. Quel chemin va-t-il emprunter ?", "target": DIJKSTRA, "others": [BFS, DFS, GREEDY]},
         validate=lambda lv: _cost(lv, BFS) >= _opt(lv) + 4),
    Spec("2-3", "Zones dangereuses", MISSION,
         "Des champs instables barrent le passage : 9 d'énergie la case, et un incident à chaque traversée. Ce n'est pas un mur… juste très cher.",
         "BFS et DFS ignorent les coûts : ils traversent sans hésiter. Dijkstra contourne quand c'est rentable.",
         "Un coût élevé n'est pas un mur : un algorithme qui additionne les coûts traverse une zone dangereuse seulement si le détour coûte plus cher.",
         (BFS, DFS, DIJKSTRA), _hazards, 411, t2=(CP,), t3=(OPT, SAFE),
         validate=lambda lv: run_attempt(lv, BFS).hazards > 0 and run_attempt(lv, DIJKSTRA).hazards == 0),
    Spec("2-4", "Le bon algorithme", CHOOSE,
         "Le maître du marais vous interroge : saurez-vous choisir le bon outil ?",
         "Que doit-on minimiser : le nombre de pas, ou la somme des coûts ?",
         "Dès que les coûts diffèrent, seul un algorithme qui additionne les coûts (Dijkstra, ou A*) garantit l'énergie minimale.",
         (BFS, DFS, GREEDY, DIJKSTRA), _mud_field(15, 27, (7, 2), (7, 24), 3, 3, 0, 3), 241,
         challenge={"prompt": "Les cases ont des coûts différents et on veut dépenser le moins d'énergie possible. Quel algorithme le garantit ?",
                    "options": [BFS, DFS, GREEDY, DIJKSTRA], "correct": [DIJKSTRA], "criterion": "min_cost"},
         validate=lambda lv: _cost(lv, BFS) >= _opt(lv) + 4),
    Spec("2-5", "La Reine du Marais", MISSION,
         "La Reine garde un marais de boue et de champs instables. Volt n'a presque aucune marge d'énergie : un seul détour de trop et c'est la panne.",
         "Pas de comptage de pas ici : additionnez les coûts. Et ne traversez les zones dangereuses que si c'est vraiment rentable.",
         "Boss du monde 2 : dès que les terrains diffèrent, seul un algorithme qui additionne les coûts garantit le minimum ; et une zone dangereuse n'est pas un mur.",
         (BFS, DFS, GREEDY, DIJKSTRA), _swamp_boss, 251, energy_slack=2, t2=(CP,), t3=(OPT, SAFE), pretest=(Q_MUD, Q_HAZARD),
         boss=True, validate=lambda lv: _cost(lv, BFS) > lv.energy and run_attempt(lv, DIJKSTRA).hazards == 0),
    # ============================================================ monde 3 : heuristique
    Spec("3-1", "A*", MISSION,
         "Voici A*, Dijkstra guidé par une heuristique. Les deux trouveront le meilleur chemin dans cette plaine : lequel explorera le moins ?",
         "Les étoiles récompensent un chemin optimal obtenu en explorant peu. Lancez les deux et comparez les cases explorées.",
         "Dans un espace dégagé, A* file presque droit vers l'arrivée alors que Dijkstra s'étale en cercle autour du départ : même chemin, bien moins de calcul.",
         (DIJKSTRA, ASTAR), _open_rocks(21, 37, (10, 3), (10, 33), 8, (3, 7)), 301, t2=(OPT,), t3=(EXP,),
         validate=lambda lv: _astar_clearly_cheaper(lv, 1.6)),
    Spec("3-2", "Glouton piégé", MISSION,
         "Un large ruban de boue sépare Volt de B. Le glouton fonce droit dessus, sans regarder ce que coûte le terrain. Dijkstra et A* le contournent-ils ?",
         "Comparez le coût réel du chemin du glouton avec celui de Dijkstra et d'A*.",
         "Le glouton n'a aucune mémoire du coût déjà dépensé et ignore le prix des cases : A* additionne ce coût à son estimation et reste optimal.",
         (GREEDY, DIJKSTRA, ASTAR), _mud_band, 351, t2=(CP,), t3=(OPT, EXP),
         validate=lambda lv: _cost(lv, GREEDY) >= 1.2 * _opt(lv) and _astar_clearly_cheaper(lv, 1.15)),
    Spec("3-3", "Prédire le glouton", PREDICT,
         "Anticipez le comportement du glouton face à un champ d'éboulis.",
         "Le glouton choisit toujours la case la plus proche de l'arrivée à vol d'oiseau.",
         "Le glouton se laisse attirer par la direction de B : il s'enfonce dans des impasses et doit rebrousser chemin, d'où un chemin plus long que le minimum.",
         (GREEDY,), _rock_field(17, 31, (8, 2), (8, 28), 15, (6, 12)), 311,
         challenge={"prompt": "Volt lance le glouton. Quel chemin va-t-il suivre ?", "target": GREEDY, "others": [ASTAR, DFS, BFS]},
         validate=lambda lv: _cost(lv, GREEDY) >= 1.25 * _opt(lv)),
    Spec("3-4", "Dijkstra ou A* ?", CHOOSE,
         "L'ermite des cimes vous demande de formuler le meilleur compromis entre qualité et effort de calcul.",
         "Deux algorithmes sont optimaux. Lequel explore le moins ?",
         "A* est optimal comme Dijkstra, mais son heuristique l'oriente vers l'arrivée : il explore beaucoup moins de cases.",
         (DFS, GREEDY, DIJKSTRA, ASTAR), _open_rocks(21, 37, (10, 3), (10, 33), 6, (3, 7)), 331,
         challenge={"prompt": "Il faut un chemin optimal en explorant le moins de cases possible. Quel algorithme choisir ?",
                    "options": [DFS, GREEDY, DIJKSTRA, ASTAR], "correct": [ASTAR], "criterion": "min_cost_min_explored"},
         validate=lambda lv: _astar_clearly_cheaper(lv, 1.6) and _cost(lv, GREEDY) >= _opt(lv) + 2),
    Spec("3-5", "Le Sphinx des Cimes", MISSION,
         "Le Sphinx pose des énigmes : forêts, sable et boue se mêlent, la batterie est comptée au plus juste et l'impatience est punie. Il faut le chemin optimal ET une exploration économe.",
         "Répondez aux deux questions : elles résument le monde. Puis choisissez l'algorithme qui garantit l'optimum en explorant peu.",
         "Boss du monde 3 : A* garde la garantie de Dijkstra (heuristique admissible) tout en explorant bien moins ; le glouton et BFS échouent dès que le terrain varie.",
         (BFS, GREEDY, DIJKSTRA, ASTAR), _mixed, 341, energy_slack=1, t2=(CP,), t3=(OPT, EXP), pretest=(Q_ASTAR_WHY, Q_ADMISSIBLE),
         boss=True,
         validate=lambda lv: _cost(lv, BFS) > lv.energy and _cost(lv, GREEDY) > lv.energy and _astar_clearly_cheaper(lv, 1.3)),
    # ============================================================ monde 4 : synthèse
    Spec("4-1", "Livraison", MISSION,
         "Volt doit d'abord récupérer un colis à l'étape 1, puis le livrer en B. L'algorithme cherche chaque tronçon l'un après l'autre.",
         "Chaque tronçon est une recherche à part entière : les cases explorées s'additionnent.",
         "Une livraison à étapes se résout tronçon par tronçon : on relance le même algorithme du point courant vers le suivant.",
         (BFS, DIJKSTRA, ASTAR), _delivery, 401, t2=(CP,), t3=(OPT, EXP),
         validate=lambda lv: _astar_clearly_cheaper(lv, 1.15) and _cost(lv, BFS) > _opt(lv)),
    Spec("4-2", "Tournée", MISSION,
         "Trois colis à ramasser, dans l'ordre de votre choix. Cliquez les étapes sur la carte pour fixer l'ordre de passage.",
         "L'ordre de visite change tout le coût du trajet : un vrai problème de voyageur de commerce.",
         "L'algorithme de chemin trouve la meilleure route entre deux points ; choisir l'ordre des étapes est un autre problème, qui peut coûter bien plus cher si on le néglige.",
         (DIJKSTRA, ASTAR), _tour, 421, t2=(CP,), t3=(OPT, EXP),
         validate=lambda lv: order_cost(lv, lv.stops) >= 1.15 * _opt(lv) and _astar_clearly_cheaper(lv, 1.1)),
    Spec("4-3", "Labyrinthe sous contrainte", MISSION,
         "Un labyrinthe semé de boue, une étape à ne pas oublier, et une réserve d'énergie très juste.",
         "Dans un labyrinthe, le plus court en pas n'est pas toujours le moins cher : la boue se cache dans les couloirs.",
         "Réussir par chance ne suffit pas : seul un algorithme qui additionne les coûts (Dijkstra, A*) garantit d'arriver avec une réserve si juste.",
         (BFS, GREEDY, DIJKSTRA, ASTAR), _muddy_maze, 431, energy_slack=3, t2=(CP,), t3=(OPT,),
         validate=lambda lv: _cost(lv, BFS) > lv.energy),
    Spec("4-4", "Zones à risque", MISSION,
         "Un colis à récupérer au milieu de champs instables, avec une réserve confortable… mais pas infinie.",
         "Traverser un champ instable fait gagner des pas mais coûte 9 d'énergie : comparez le détour et la traversée.",
         "Combiner étapes, zones dangereuses et énergie : Dijkstra et A* arbitrent entre détour et traversée en comparant les coûts totaux.",
         (BFS, DIJKSTRA, ASTAR), _risky_delivery, 441, energy_slack=10, t2=(CP,), t3=(OPT, SAFE),
         validate=lambda lv: run_attempt(lv, BFS).hazards > 0 and run_attempt(lv, DIJKSTRA).hazards == 0 and _cost(lv, BFS) > lv.energy),
    Spec("4-5", "L'Architecte", MISSION,
         "L'Architecte a conçu la cité comme un test : trois colis, des zones dangereuses, de la boue et une réserve d'énergie serrée. Chaque leçon de la campagne est nécessaire.",
         "Quatre questions reprennent les quatre mondes. Puis fixez l'ordre des étapes et choisissez le bon algorithme.",
         "Boss final : un problème réel combine tout — l'ordre des étapes, un algorithme qui garantit l'optimum, qui explore peu, et une gestion de l'énergie.",
         ALL5, _architect, 451, energy_slack=3, t2=(CP,), t3=(OPT, EXP, SAFE),
         pretest=(Q_UNIFORM_COND, Q_WEIGHTED_GUARANTEE, Q_EFFICIENCY, Q_ORDER), boss=True, final=True,
         validate=lambda lv: _cost(lv, BFS) > lv.energy and order_cost(lv, lv.stops) > lv.energy and _astar_clearly_cheaper(lv, 1.5)),
)


# --------------------------------------------------------------------------- #
# Construction
# --------------------------------------------------------------------------- #
MAX_TRIES = 600

TEXTS = {
    COST_PAR: "Un chemin presque optimal (à 25 % du minimum)",
    OPTIMAL: "Le chemin de coût minimal",
    NO_HAZARD: "Ne traverser aucune zone dangereuse",
    GUARANTEED: "Un algorithme qui garantit l'optimum, pas un coup de chance",
    COMPARED: "Comparer au moins deux algorithmes",
    PRETEST_OK: "Répondre correctement aux questions",
    PRETEST_PERFECT: "Répondre juste du premier coup",
}


def _rubric(spec: Spec, lv: Level) -> Tuple[Criterion, ...]:
    def make(kind: str, tier: int) -> Criterion:
        if kind == EXPLORED_MAX:
            n = _midpoint_explored(lv)
            return Criterion("explored", kind, tier, f"Explorer au plus {n} cases", n)
        return Criterion(kind, kind, tier, TEXTS[kind])

    t2, t3 = list(spec.t2), list(spec.t3)
    if spec.pretest:
        t2.append(PRETEST_OK)
        t3.append(PRETEST_PERFECT)
    # Un chemin optimal obtenu « par chance » (BFS sur un terrain varié, glouton…) ne prouve rien.
    if OPTIMAL in t3:
        weighted = lv.map.has_variable_costs
        safe = {DIJKSTRA, ASTAR} if weighted else {BFS, DIJKSTRA, ASTAR}
        if any(a not in safe for a in spec.allowed):
            t3.append(GUARANTEED)
    return tuple(make(k, 2) for k in t2) + tuple(make(k, 3) for k in t3)


def build_level(spec: Spec) -> Level:
    for attempt in range(MAX_TRIES):
        seed = spec.seed + attempt
        rng = random.Random(seed)
        game_map = spec.build(rng)
        level = Level(
            id=spec.id, world=spec.world, index=spec.index, title=spec.title, kind=spec.kind,
            brief=spec.brief, tip=spec.tip, lesson=spec.lesson, map=game_map,
            allowed=spec.allowed, challenge=spec.challenge, seed=seed,
            pretest=spec.pretest, boss=spec.title if spec.boss else "", final=spec.final,
        )
        cost = optimal_cost(level)
        if cost is None:
            continue
        if spec.energy_slack is not None:
            level.energy = cost + spec.energy_slack
        if not spec.validate(level):
            continue
        level.rubric = _rubric(spec, level) if spec.kind == MISSION else ()
        return level
    raise RuntimeError(f"niveau {spec.id} : aucune carte valide en {MAX_TRIES} essais")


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
