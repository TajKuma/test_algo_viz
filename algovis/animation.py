"""Moteur d'animation : conversion curseur -> cadence, et cadenceur à temps réel.

Python pur (aucune dépendance à Qt) : se teste sans interface.

Le curseur de vitesse va de 1 à 100 et suit une échelle exponentielle, comme dans
la première version d'AlgoVis : chaque cran multiplie la cadence par le même
facteur, donc la différence est perceptible partout sur la course du curseur.
La cadence est exprimée en **opérations par seconde réelle** : elle ne dépend
ni de la puissance de la machine ni du nombre d'images par seconde.
"""

from __future__ import annotations

SPEED_MIN, SPEED_MAX, SPEED_DEFAULT = 1, 100, 55

RATE_MIN = 2.0  # ops/s au cran 1 : une opération toutes les 0,5 s, on suit chaque geste
RATE_MAX = 20000.0  # ops/s au cran 100 : exécution quasi instantanée

MAX_FRAME_DT = 0.1  # un trou (mise en veille, fenêtre déplacée) ne doit pas déclencher une rafale


def speed_to_rate(level: float) -> float:
    """Cran du curseur (1..100) -> opérations par seconde (échelle exponentielle)."""
    level = max(SPEED_MIN, min(SPEED_MAX, level))
    t = (level - SPEED_MIN) / (SPEED_MAX - SPEED_MIN)
    return RATE_MIN * (RATE_MAX / RATE_MIN) ** t


def format_rate(rate: float) -> str:
    """12 -> « 12 op/s », 3400 -> « 3,4 k op/s » (lisible dans l'interface)."""
    if rate >= 1000:
        return f"{rate / 1000:.1f}".replace(".", ",") + " k op/s"
    if rate >= 10:
        return f"{round(rate)} op/s"
    return f"{rate:.1f}".replace(".", ",") + " op/s"


def walk_factor(level: float) -> float:
    """Multiplicateur de vitesse du coureur : 1 au cran par défaut, borné pour rester lisible."""
    factor = speed_to_rate(level) / speed_to_rate(SPEED_DEFAULT)
    return max(0.25, min(20.0, factor))


class Pacer:
    """Transforme du temps réel en nombre entier d'opérations à exécuter.

    Le reste fractionnaire est conservé d'une image à l'autre : à faible cadence,
    une opération arrive exactement quand elle est due ; à cadence élevée, aucune
    opération n'est perdue. Les étapes ne sont jamais sautées : on en exécute
    simplement davantage par image.
    """

    def __init__(self) -> None:
        self._acc = 0.0

    def reset(self) -> None:
        self._acc = 0.0

    def feed(self, dt: float, rate: float) -> int:
        """Ajoute ``dt`` secondes à ``rate`` ops/s et renvoie le nombre d'opérations dues."""
        self._acc += rate * max(0.0, min(dt, MAX_FRAME_DT))
        count = int(self._acc)
        self._acc -= count
        return count


# --------------------------------------------------------------------------- #
# Mode Aventure : durées imposées, pour que chaque niveau ait sa « petite musique »
# --------------------------------------------------------------------------- #
SEARCH_MIN, SEARCH_MAX = 2.0, 3.5  # secondes de recherche
RUN_MIN, RUN_MAX = 4.0, 6.5  # secondes de trajet du coureur (total jamais au-delà de 10 s)
EVENTS_PER_SECOND = 300.0
COST_SECONDS = 0.1  # secondes de trajet par unité de coût, avant bornage


def search_duration(events: int) -> float:
    """Durée de la phase de recherche : proportionnelle au travail, bornée pour rester agréable."""
    return max(SEARCH_MIN, min(SEARCH_MAX, events / EVENTS_PER_SECOND))


def run_duration(cost: int) -> float:
    """Durée du trajet : dépend de la longueur (coût) du chemin, entre 4 et 6,5 s."""
    return max(RUN_MIN, min(RUN_MAX, cost * COST_SECONDS))
