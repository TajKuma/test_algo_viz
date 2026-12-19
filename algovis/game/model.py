"""Modèle de données du mode Aventure : niveaux, critères d'étoiles, questions, mondes."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple

from algovis.algorithms.pathfinding import Grid
from algovis.game.terrain import GameMap

MISSION, CHOOSE, PREDICT = "mission", "choose", "predict"

# Critères d'étoiles : chacun appartient à un palier (2 ou 3). Voir rules.evaluate().
COST_PAR, OPTIMAL, EXPLORED_MAX, NO_HAZARD = "cost_par", "optimal", "explored_max", "no_hazard"
GUARANTEED, COMPARED, PRETEST_OK, PRETEST_PERFECT = "guaranteed", "compared", "pretest_ok", "pretest_perfect"


@dataclass(frozen=True)
class Criterion:
    """Une condition pour une étoile. Palier 2 = « bonne base », palier 3 = « leçon comprise »."""

    id: str
    kind: str
    tier: int
    text: str
    value: Any = None


@dataclass(frozen=True)
class Question:
    """Question posée avant une mission : on vérifie la compréhension avant de jouer."""

    prompt: str
    options: Tuple[Tuple[str, str], ...]  # (texte, explication affichée quand on le choisit)
    correct: int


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
    rubric: Tuple[Criterion, ...] = ()  # critères des paliers 2 et 3 (missions)
    pretest: Tuple[Question, ...] = ()  # questions avant la mission
    boss: str = ""  # nom du boss (niveau 5 de chaque monde)
    final: bool = False  # boss final de la campagne
    challenge: Optional[Dict[str, Any]] = None  # questions de choix / prédiction
    seed: int = 0
    daily: str = ""  # date ISO si c'est la carte du jour
    _cache: Dict[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @property
    def grid(self) -> Grid:
        if "grid" not in self._cache:
            self._cache["grid"] = self.map.to_grid()
        return self._cache["grid"]

    @property
    def stops(self):
        return self.map.stops

    @property
    def tag(self) -> str:
        """Étiquette du niveau dans l'interface."""
        if self.daily:
            return "COLIS DU JOUR"
        if self.final:
            return "BOSS FINAL"
        if self.boss:
            return "MINI-BOSS"
        return {MISSION: "MISSION", CHOOSE: "QUIZ", PREDICT: "PRÉDICTION"}[self.kind]

    def tier(self, tier: int) -> Tuple[Criterion, ...]:
        return tuple(c for c in self.rubric if c.tier == tier)


@dataclass(frozen=True)
class World:
    number: int
    name: str
    tagline: str
    color: str
    glyph: str
    unlock_stars: int  # étoiles cumulées nécessaires (en plus d'avoir battu le boss précédent)
