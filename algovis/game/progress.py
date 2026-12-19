"""Progression du joueur : étoiles, expérience, déblocages, sauvegarde locale.

Format JSON versionné, écriture atomique, lecture tolérante : un fichier abîmé
est mis de côté (``.bak``) et ne fait jamais planter le jeu.
"""

from __future__ import annotations

import json
import math
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from algovis.game.levels import WORLDS, all_levels, get_level, levels_of
from algovis.game.rules import FIRST_CLEAR_XP, SECONDARY_XP, STAR_XP

SAVE_VERSION = 1


def default_save_path() -> Path:
    base = os.environ.get("ALGOVIS_SAVE_DIR")
    folder = Path(base) if base else Path.home() / ".algovis"
    return folder / "progress.json"


def player_level(xp: int) -> int:
    """Niveau du joueur : 1 jusqu'à 50 XP, puis une croissance en racine carrée."""
    return int(math.sqrt(max(xp, 0) / 50)) + 1


def xp_bounds(level: int) -> tuple[int, int]:
    """XP de début et de fin du niveau ``level`` (pour la barre de progression)."""
    return 50 * (level - 1) ** 2, 50 * level**2


@dataclass
class LevelRecord:
    stars: int = 0
    best_score: int = 0
    secondary: List[str] = field(default_factory=list)
    attempts: int = 0


@dataclass
class Gain:
    """Ce que rapporte une partie : on ne paie que les progrès (pas de farm en rejouant)."""

    xp: int
    new_stars: int
    new_secondary: List[str]
    first_clear: bool
    level_up: bool


class Progress:
    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path else default_save_path()
        self.xp = 0
        self.records: Dict[str, LevelRecord] = {}
        self.load()

    # ----------------------------------------------------------- persistance
    def load(self) -> None:
        self.xp, self.records = 0, {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if data.get("version") != SAVE_VERSION:
                raise ValueError("version inconnue")
            self.xp = max(0, int(data.get("xp", 0)))
            for level_id, raw in data.get("levels", {}).items():
                self.records[level_id] = LevelRecord(
                    stars=max(0, min(3, int(raw.get("stars", 0)))),
                    best_score=max(0, int(raw.get("best_score", 0))),
                    secondary=[str(x) for x in raw.get("secondary", [])],
                    attempts=max(0, int(raw.get("attempts", 0))),
                )
        except FileNotFoundError:
            pass
        except (ValueError, TypeError, AttributeError, OSError):
            self._quarantine()
            self.xp, self.records = 0, {}

    def _quarantine(self) -> None:
        try:
            self.path.replace(self.path.with_suffix(".bak"))
        except OSError:
            pass

    def save(self) -> bool:
        """Écrit la sauvegarde ; renvoie False (sans lever) si le disque refuse."""
        payload = {
            "version": SAVE_VERSION,
            "xp": self.xp,
            "levels": {
                lid: {"stars": r.stars, "best_score": r.best_score, "secondary": r.secondary, "attempts": r.attempts}
                for lid, r in self.records.items()
            },
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
            return True
        except OSError:
            return False

    def reset(self) -> None:
        self.xp, self.records = 0, {}
        self.save()

    # -------------------------------------------------------------- lecture
    def record(self, level_id: str) -> LevelRecord:
        return self.records.get(level_id, LevelRecord())

    def stars(self, level_id: str) -> int:
        return self.record(level_id).stars

    def world_stars(self, world: int) -> int:
        return sum(self.stars(lv.id) for lv in levels_of(world))

    @property
    def total_stars(self) -> int:
        return sum(r.stars for r in self.records.values())

    @property
    def level(self) -> int:
        return player_level(self.xp)

    def world_unlocked(self, world: int) -> bool:
        return self.total_stars >= WORLDS[world - 1].unlock_stars

    def level_unlocked(self, level_id: str) -> bool:
        lv = get_level(level_id)
        if not self.world_unlocked(lv.world):
            return False
        if lv.index == 1:
            return True
        previous = f"{lv.world}-{lv.index - 1}"
        return self.stars(previous) >= 1

    def next_level(self, level_id: str) -> Optional[str]:
        """Niveau suivant dans la campagne (peut être dans le monde suivant), s'il existe."""
        ids = [lv.id for lv in all_levels()]
        i = ids.index(level_id)
        return ids[i + 1] if i + 1 < len(ids) else None

    # ------------------------------------------------------------- écriture
    def register(self, level_id: str, stars: int, score: int, secondary_met: List[str]) -> Gain:
        rec = self.records.setdefault(level_id, LevelRecord())
        rec.attempts += 1
        before_level = self.level
        first = rec.stars == 0 and stars > 0
        new_stars = max(0, stars - rec.stars)
        new_secondary = [s for s in secondary_met if s not in rec.secondary]
        gained = STAR_XP * new_stars + SECONDARY_XP * len(new_secondary) + (FIRST_CLEAR_XP if first else 0)
        rec.stars = max(rec.stars, stars)
        rec.best_score = max(rec.best_score, score)
        rec.secondary += new_secondary
        self.xp += gained
        self.save()
        return Gain(gained, new_stars, new_secondary, first, self.level > before_level)
