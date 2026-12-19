"""Règles du mode Aventure : exécution d'une tentative, énergie, étoiles, explications.

Tout est calculé avec les vrais algorithmes du laboratoire : rien n'est simulé
ni truqué. Les récompenses comparent la solution du joueur à l'optimum réel.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Optional, Sequence, Tuple

from algovis.algorithms.pathfinding import (
    ALGORITHMS,
    FRONTIER,
    PATH,
    VISIT,
    Cell,
    Event,
    path_cost,
)
from algovis.game.model import (
    COMPARED, COST_PAR, EXPLORED_MAX, GUARANTEED, NO_HAZARD, OPTIMAL, PRETEST_OK, PRETEST_PERFECT, Criterion, Level,
)

SECONDARY_SCORE = 100  # points par critère rempli


# --------------------------------------------------------------------------- #
# Exécution d'une tentative, pas à pas (consommée par l'interface ou en bloc)
# --------------------------------------------------------------------------- #
@dataclass
class StepReport:
    visits: List[Cell] = field(default_factory=list)
    path_added: int = 0
    leg_done: bool = False
    done: bool = False


class AttemptRunner:
    """Fait tourner un algorithme sur chaque tronçon : départ -> étapes -> arrivée."""

    def __init__(self, level: Level, algo: str, order: Sequence[Cell]) -> None:
        self.level = level
        self.algo = algo
        self.order = list(order)
        self.grid = level.grid
        self.points = [level.map.start, *self.order, level.map.goal]
        self.leg = 0
        self.legs: List[List[Cell]] = []
        self.visited: Dict[Cell, int] = {}
        self.frontier: set = set()
        self.current_path: List[Cell] = []
        self.explored = 0  # nombre total d'explorations (une case revue dans un autre tronçon recompte)
        self.done = False
        self.failed_leg: Optional[int] = None
        self._gen: Optional[Iterator[Event]] = None
        self._begin_leg()

    def _begin_leg(self) -> None:
        self.frontier = set()
        self.current_path = []
        func = ALGORITHMS[self.algo].func
        self._gen = func(self.grid, self.points[self.leg], self.points[self.leg + 1])

    @property
    def path(self) -> List[Cell]:
        """Chemin complet déjà terminé (tronçons raccordés)."""
        path: List[Cell] = []
        for leg in self.legs:
            path.extend(leg if not path else leg[1:])
        return path

    def advance(self, count: int = 1) -> StepReport:
        """Consomme ``count`` explorations ou cases de chemin (les ajouts à la frontière sont gratuits)."""
        report = StepReport()
        budget = count
        while budget > 0 and not self.done:
            try:
                event = next(self._gen)
            except StopIteration:
                # Le tronçon s'est terminé sans chemin : la carte est bloquée pour cet algorithme.
                self.done = True
                self.failed_leg = self.leg
                report.done = report.leg_done = True
                break
            if event.kind == FRONTIER:
                if event.cell not in self.visited:
                    self.frontier.add(event.cell)
                continue
            if event.kind == VISIT:
                self.visited[event.cell] = self.explored
                self.explored += 1
                self.frontier.discard(event.cell)
                report.visits.append(event.cell)
            elif event.kind == PATH:
                self.current_path.append(event.cell)
                report.path_added += 1
                if event.cell == self.points[self.leg + 1]:
                    self.legs.append(self.current_path)
                    report.leg_done = True
                    self.leg += 1
                    if self.leg >= len(self.points) - 1:
                        self.done = True
                        report.done = True
                    else:
                        self._begin_leg()
            budget -= 1
        return report

    def run_to_end(self) -> "Attempt":
        while not self.done:
            self.advance(10**6)
        return self.attempt()

    def attempt(self) -> "Attempt":
        return build_attempt(self.level, self.algo, self.order, self.legs, self.explored, self.failed_leg)


# --------------------------------------------------------------------------- #
# Résultat d'une tentative
# --------------------------------------------------------------------------- #
@dataclass
class Attempt:
    algo: str
    order: List[Cell]
    legs: List[List[Cell]]
    explored: int
    failed_leg: Optional[int]
    path: List[Cell]
    reached: bool
    cost: int
    steps: int
    hazards: int
    stranded_at: Optional[int]  # indice du chemin où l'énergie manque, sinon None
    energy_left: Optional[int]

    @property
    def ok(self) -> bool:
        return self.reached and self.stranded_at is None


def join_legs(legs: Sequence[Sequence[Cell]]) -> List[Cell]:
    path: List[Cell] = []
    for leg in legs:
        path.extend(leg if not path else leg[1:])
    return path


def simulate_energy(level: Level, path: Sequence[Cell]) -> Tuple[Optional[int], Optional[int]]:
    """(énergie restante, indice d'échouage). Sans réserve : (None, None).

    On ne peut entrer dans une case que si l'énergie restante couvre son coût.
    """
    if level.energy is None:
        return None, None
    left = level.energy
    grid = level.grid
    for i, cell in enumerate(path[1:], start=1):
        cost = grid.cost(cell)
        if cost > left:
            return left, i - 1
        left -= cost
    return left, None


def build_attempt(
    level: Level,
    algo: str,
    order: Sequence[Cell],
    legs: Sequence[Sequence[Cell]],
    explored: int,
    failed_leg: Optional[int],
) -> Attempt:
    path = join_legs(legs)
    reached = failed_leg is None and len(legs) == len(order) + 1
    cost = path_cost(level.grid, path) if path else 0
    hazards = sum(1 for c in path[1:] if level.map.is_hazard(c))
    left, stranded = simulate_energy(level, path) if reached else (level.energy, None)
    return Attempt(
        algo, list(order), [list(l) for l in legs], explored, failed_leg, path, reached,
        cost, max(len(path) - 1, 0), hazards, stranded, left,
    )


def run_attempt(level: Level, algo: str, order: Optional[Sequence[Cell]] = None) -> Attempt:
    """Version « en bloc » : sert aux tests, aux comparatifs et aux explications."""
    return AttemptRunner(level, algo, level.stops if order is None else order).run_to_end()


# --------------------------------------------------------------------------- #
# Optimum de référence
# --------------------------------------------------------------------------- #
def _leg_cost(level: Level, a: Cell, b: Cell) -> Optional[int]:
    key = ("leg", a, b)
    if key not in level._cache:
        events = list(ALGORITHMS["Dijkstra"].func(level.grid, a, b))
        cells = [e.cell for e in events if e.kind == PATH]
        level._cache[key] = path_cost(level.grid, cells) if cells else None
    return level._cache[key]


def order_cost(level: Level, order: Sequence[Cell]) -> Optional[int]:
    pts = [level.map.start, *order, level.map.goal]
    total = 0
    for a, b in zip(pts, pts[1:]):
        c = _leg_cost(level, a, b)
        if c is None:
            return None
        total += c
    return total


def optimal_plan(level: Level) -> Tuple[Optional[int], List[Cell]]:
    """Coût minimal et meilleur ordre de visite (toutes les permutations : peu d'étapes)."""
    if "optimal" not in level._cache:
        best: Tuple[Optional[int], List[Cell]] = (None, list(level.stops))
        for perm in itertools.permutations(level.stops):
            cost = order_cost(level, perm)
            if cost is not None and (best[0] is None or cost < best[0]):
                best = (cost, list(perm))
        level._cache["optimal"] = best
    return level._cache["optimal"]


def optimal_cost(level: Level) -> Optional[int]:
    return optimal_plan(level)[0]


def par_cost(optimal: int) -> int:
    """Seuil de la deuxième étoile : au plus ~25 % au-dessus de l'optimum."""
    return optimal + max(1, optimal // 4)


# --------------------------------------------------------------------------- #
# Notation par paliers
# --------------------------------------------------------------------------- #
# Algorithmes qui GARANTISSENT le coût minimal, selon le terrain (et pas par chance).
GUARANTEES_UNIFORM = {"BFS (largeur)", "Dijkstra", "A*"}
GUARANTEES_WEIGHTED = {"Dijkstra", "A*"}


@dataclass
class Context:
    """Ce que le joueur a fait en plus de la tentative elle-même."""

    tried: frozenset = frozenset()  # algorithmes lancés pendant la visite du niveau
    pretest_mistakes: Optional[int] = None  # None : pas de questions préalables


@dataclass
class Result:
    stars: int
    score: int
    optimal: int
    par: int
    criteria: List[Tuple[Criterion, bool]]
    ok: bool

    def met(self, tier: int) -> List[Tuple[Criterion, bool]]:
        return [(c, m) for c, m in self.criteria if c.tier == tier]


def check(level: Level, attempt: Attempt, criterion: Criterion, ctx: Context) -> bool:
    kind, optimal = criterion.kind, optimal_cost(level)
    if not attempt.ok:
        return False
    if kind == COST_PAR:
        return attempt.cost <= par_cost(optimal)
    if kind == OPTIMAL:
        return attempt.cost == optimal
    if kind == EXPLORED_MAX:
        return attempt.explored <= criterion.value
    if kind == NO_HAZARD:
        return attempt.hazards == 0
    if kind == GUARANTEED:
        safe = GUARANTEES_WEIGHTED if level.map.has_variable_costs else GUARANTEES_UNIFORM
        return attempt.algo in safe
    if kind == COMPARED:
        return len(ctx.tried | {attempt.algo}) >= 2
    if kind == PRETEST_OK:
        return ctx.pretest_mistakes is not None and ctx.pretest_mistakes <= len(level.pretest)
    if kind == PRETEST_PERFECT:
        return ctx.pretest_mistakes == 0
    raise ValueError(f"critère inconnu : {kind}")  # pragma: no cover


def score_attempt(level: Level, attempt: Attempt, ctx: Optional[Context] = None) -> Result:
    """0 : échec · 1 : arrivé, sans maîtrise · 2 : bonne base · 3 : la leçon est comprise.

    Les paliers sont cumulatifs et mesurent la compréhension (choix de l'algorithme, qualité du
    chemin, efficacité, réponses aux questions), jamais la vitesse de calcul de l'ordinateur.
    """
    ctx = ctx or Context()
    optimal = optimal_cost(level)
    assert optimal is not None, f"niveau {level.id} insoluble"
    results = [(c, check(level, attempt, c, ctx)) for c in level.rubric]
    if not attempt.ok:
        return Result(0, 0, optimal, par_cost(optimal), results, False)
    stars = 1
    if all(m for c, m in results if c.tier == 2):
        stars = 2
        if all(m for c, m in results if c.tier == 3):
            stars = 3
    score = round(1000 * optimal / max(attempt.cost, 1)) + SECONDARY_SCORE * sum(m for _, m in results)
    return Result(stars, score, optimal, par_cost(optimal), results, True)


# --------------------------------------------------------------------------- #
# Le coureur : avance case par case en consommant l'énergie
# --------------------------------------------------------------------------- #
class Courier:
    """1 unité de coût = 1 seconde de trajet ; mêmes règles d'énergie que ``simulate_energy``."""

    RUNNING, ARRIVED, STRANDED = "running", "arrived", "stranded"

    def __init__(self, level: Level, path: Sequence[Cell]) -> None:
        self.level = level
        self.path = list(path)
        self.idx = 0
        self.frac = 0.0
        self.elapsed = 0.0
        self.energy_left: Optional[int] = level.energy
        self.hazards = 0
        self.status = self.RUNNING if len(self.path) >= 2 else self.ARRIVED
        self._departed = False

    @property
    def position(self) -> Tuple[float, float]:
        if self.idx >= len(self.path) - 1:
            return float(self.path[-1][0]), float(self.path[-1][1])
        a, b = self.path[self.idx], self.path[self.idx + 1]
        return a[0] + (b[0] - a[0]) * self.frac, a[1] + (b[1] - a[1]) * self.frac

    def advance(self, seconds: float) -> List[Cell]:
        """Avance de ``seconds`` secondes de trajet ; renvoie les cases franchies."""
        entered: List[Cell] = []
        grid = self.level.grid
        while seconds > 1e-9 and self.status == self.RUNNING:
            nxt = self.path[self.idx + 1]
            cost = grid.cost(nxt)
            if not self._departed:
                if self.energy_left is not None:
                    if cost > self.energy_left:
                        self.status = self.STRANDED
                        break
                    self.energy_left -= cost
                self._departed = True
            remaining = cost * (1.0 - self.frac)
            if seconds >= remaining:
                seconds -= remaining
                self.elapsed += remaining
                self.idx += 1
                self.frac = 0.0
                self._departed = False
                entered.append(nxt)
                if self.level.map.is_hazard(nxt):
                    self.hazards += 1
                if self.idx >= len(self.path) - 1:
                    self.status = self.ARRIVED
            else:
                self.frac += seconds / cost
                self.elapsed += seconds
                seconds = 0.0
        return entered


# --------------------------------------------------------------------------- #
# Explications pédagogiques (calculées sur la vraie partie)
# --------------------------------------------------------------------------- #
def _explored_with(level: Level, algo: str, order: Sequence[Cell]) -> int:
    return run_attempt(level, algo, order).explored


def explain(level: Level, attempt: Attempt, result: Result) -> List[str]:
    """Quelques phrases qui relient ce qui vient de se passer à la propriété de l'algorithme."""
    lines: List[str] = []
    algo = attempt.algo
    optimal = result.optimal
    variable = level.map.has_variable_costs

    if not attempt.reached:
        return ["L'algorithme n'a trouvé aucun chemin : la carte est bloquée entre deux de vos points."]

    if attempt.stranded_at is not None:
        lines.append(
            f"Panne d'énergie : ce chemin coûte {attempt.cost} alors que la réserve n'est que de "
            f"{level.energy}. Le coureur s'arrête à la case {attempt.stranded_at} sur {attempt.steps}."
        )

    suboptimal = attempt.cost > optimal
    gap = f"coût {attempt.cost} contre {optimal} au minimum"

    if algo == "BFS (largeur)":
        if variable:
            if suboptimal:
                lines.append(
                    f"BFS compte les pas, pas l'énergie : son chemin fait {attempt.steps} pas mais le coût "
                    f"total est de {attempt.cost} ({gap}). Il n'est optimal que si toutes les cases coûtent pareil."
                )
            else:
                lines.append(
                    "Ici BFS tombe sur un chemin optimal, mais seulement grâce au terrain : il ignore les "
                    "coûts, donc rien ne le garantit dès que les cases diffèrent."
                )
        else:
            lines.append(
                "Quand toutes les cases coûtent 1, BFS garantit le chemin le plus court : il explore par "
                "couches de distance croissante, donc la première fois qu'il atteint l'arrivée est la bonne."
            )
    elif algo == "DFS (profondeur)":
        if suboptimal:
            lines.append(
                f"DFS s'enfonce le plus loin possible et s'arrête au premier chemin trouvé : {attempt.steps} pas, "
                f"{gap}. Il ne cherche jamais à raccourcir."
            )
        else:
            lines.append(
                "DFS a trouvé un chemin optimal par chance. Il ne le garantit jamais : il prend le premier "
                "chemin rencontré, pas le meilleur."
            )
    elif algo == "Glouton (best-first)":
        if suboptimal:
            lines.append(
                f"Le glouton ne regarde que la distance restante à vol d'oiseau et oublie ce qu'il a déjà "
                f"dépensé. Les obstacles et les terrains coûteux le piègent : {gap}."
            )
        else:
            lines.append(
                "Le glouton est très rapide, mais seulement guidé par la distance à l'arrivée : ici "
                "le terrain l'a favorisé, ce n'est pas garanti."
            )
        astar = _explored_with(level, "A*", attempt.order)
        if attempt.explored >= 1.3 * astar:
            lines.append(
                f"Il a aussi exploré {attempt.explored} cases contre {astar} pour A* : il perd du temps dans "
                "les impasses avant de rebrousser chemin."
            )
    elif algo == "Dijkstra":
        lines.append(
            "Dijkstra garantit le coût minimal tant que tous les coûts sont positifs : il développe toujours "
            "la case la moins chère à atteindre."
        )
        if "A*" in ALGORITHMS:
            astar = _explored_with(level, "A*", attempt.order)
            if astar < attempt.explored:
                lines.append(
                    f"Mais il explore dans toutes les directions : {attempt.explored} cases, alors qu'A* "
                    f"n'en aurait exploré que {astar} pour le même résultat."
                )
    elif algo == "A*":
        lines.append(
            "A* reste optimal parce que son heuristique (distance de Manhattan) ne surestime jamais le coût "
            "restant : chaque case coûte au moins 1."
        )
        dij = _explored_with(level, "Dijkstra", attempt.order)
        if dij > attempt.explored:
            lines.append(f"Il guide la recherche vers l'arrivée : {attempt.explored} cases explorées contre {dij} pour Dijkstra.")

    if len(level.stops) > 1:
        best_order = optimal_plan(level)[1]
        if list(attempt.order) != best_order and attempt.cost > optimal:
            labels = {cell: i + 1 for i, cell in enumerate(level.stops)}
            lines.append(
                "L'ordre de visite compte : le meilleur enchaînement était "
                + " → ".join(str(labels[c]) for c in best_order)
                + f" (coût {optimal})."
            )
    if attempt.hazards:
        s = "s" if attempt.hazards > 1 else ""
        lines.append(
            f"Vous avez traversé {attempt.hazards} zone{s} dangereuse{s} : 9 d'énergie la case. Les algorithmes "
            "qui ignorent les coûts (BFS, DFS) y passent sans hésiter ; Dijkstra et A* les évitent si c'est rentable."
        )
    return lines
