"""Défis de savoir : choisir le bon algorithme, prédire son chemin.

Les bonnes réponses d'un « choix » viennent de la **théorie** (ce que
l'algorithme garantit), pas d'un essai sur la carte : une carte où le glouton a
de la chance ne doit pas le rendre correct. La carte sert ensuite de preuve : on
lance vraiment les algorithmes et on compare les résultats.
Pour une « prédiction », les chemins proposés sont les vrais résultats des algorithmes.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from algovis.algorithms.pathfinding import ALGORITHMS, Cell
from algovis.game.model import Level
from algovis.game.rules import run_attempt

BFS, DFS, GREEDY, DIJKSTRA, ASTAR = "BFS (largeur)", "DFS (profondeur)", "Glouton (best-first)", "Dijkstra", "A*"

# critère -> algorithme -> (garantit-il la propriété ?, explication)
THEORY: Dict[str, Dict[str, Tuple[bool, str]]] = {
    "min_steps": {
        BFS: (True, "Oui : BFS explore par couches de distance croissante, donc le premier chemin atteint est le plus court en pas (coûts uniformes)."),
        DFS: (False, "Non : DFS s'enfonce au maximum et garde le premier chemin trouvé, qui peut être très long."),
        GREEDY: (False, "Non : le glouton suit la distance à vol d'oiseau. Il est rapide mais n'offre aucune garantie."),
        DIJKSTRA: (True, "Oui, mais c'est un BFS déguisé quand toutes les cases coûtent 1."),
        ASTAR: (True, "Oui : avec une heuristique qui ne surestime pas, A* est optimal."),
    },
    "min_cost": {
        BFS: (False, "Non : BFS compte les pas et ignore le coût des cases. Il traverse la boue sans hésiter."),
        DFS: (False, "Non : DFS ne cherche à optimiser ni les pas ni le coût."),
        GREEDY: (False, "Non : le glouton ne regarde que la distance restante, pas l'énergie déjà dépensée."),
        DIJKSTRA: (True, "Oui : Dijkstra développe toujours la case la moins chère à atteindre. Il garantit le coût minimal si les coûts sont positifs."),
        ASTAR: (True, "Oui : A* garantit aussi le coût minimal, avec une heuristique admissible."),
    },
    "min_cost_min_explored": {
        DFS: (False, "Non : DFS ne garantit pas l'optimalité."),
        GREEDY: (False, "Non : il explore peu, mais sans garantie que le chemin soit optimal."),
        DIJKSTRA: (False, "Optimal, mais il explore dans toutes les directions : beaucoup plus de cases que nécessaire."),
        ASTAR: (True, "Oui : optimal comme Dijkstra, mais guidé vers l'arrivée par l'heuristique : il explore bien moins."),
    },
}


@dataclass
class RunSummary:
    algo: str
    steps: int
    cost: int
    explored: int
    reached: bool


@dataclass
class Option:
    algo: str
    correct: bool
    explanation: str


@dataclass
class ChooseQuestion:
    prompt: str
    options: List[Option]
    summaries: List[RunSummary]  # la preuve : les vrais résultats sur la carte

    @property
    def correct(self) -> List[str]:
        return [o.algo for o in self.options if o.correct]


@dataclass
class Candidate:
    label: str
    algo: str  # révélé après la réponse
    path: List[Cell]
    steps: int
    cost: int


@dataclass
class PredictQuestion:
    prompt: str
    target: str
    candidates: List[Candidate]

    @property
    def correct_label(self) -> str:
        return next(c.label for c in self.candidates if c.algo == self.target)


def summaries(level: Level, algos) -> List[RunSummary]:
    out = []
    for algo in algos:
        attempt = run_attempt(level, algo)
        out.append(RunSummary(algo, attempt.steps, attempt.cost, attempt.explored, attempt.reached))
    return out


def build_choose(level: Level) -> ChooseQuestion:
    ch = level.challenge
    assert ch is not None and level.kind == "choose"
    theory = THEORY[ch["criterion"]]
    options = []
    for algo in ch["options"]:
        guaranteed, text = theory[algo]
        assert guaranteed == (algo in ch["correct"]), (level.id, algo)
        options.append(Option(algo, algo in ch["correct"], text))
    return ChooseQuestion(ch["prompt"], options, summaries(level, ch["options"]))


def build_predict(level: Level) -> PredictQuestion:
    ch = level.challenge
    assert ch is not None and level.kind == "predict"
    target = run_attempt(level, ch["target"])
    chosen = [(ch["target"], target)]
    seen = {(target.steps, target.cost)}
    for algo in ch["others"]:
        attempt = run_attempt(level, algo)
        signature = (attempt.steps, attempt.cost)
        if attempt.reached and signature not in seen:
            chosen.append((algo, attempt))
            seen.add(signature)
        if len(chosen) == 3:
            break
    if len(chosen) < 3:
        raise ValueError(f"niveau {level.id} : moins de trois chemins distincts")
    random.Random(level.seed).shuffle(chosen)
    candidates = [
        Candidate("ABC"[i], algo, list(att.path), att.steps, att.cost) for i, (algo, att) in enumerate(chosen)
    ]
    return PredictQuestion(ch["prompt"], ch["target"], candidates)


def stars_for_mistakes(mistakes: int) -> int:
    """Trois étoiles du premier coup, deux au deuxième essai, une ensuite : comprendre vaut mieux que tâtonner."""
    return max(1, 3 - mistakes)
