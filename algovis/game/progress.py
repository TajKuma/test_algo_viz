"""Progression du joueur : étoiles, expérience, déblocages, sauvegarde locale.

Format JSON versionné, écriture atomique, lecture tolérante : un fichier abîmé
est mis de côté (``.bak``) et ne fait jamais planter le jeu.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from algovis.game.levels import WORLDS, all_levels, get_level, levels_of

SAVE_VERSION = 2  # v2 : nouveau barème d'étoiles et nouvelle campagne (les anciennes sauvegardes sont mises de côté)

# Expérience : lisible et plafonnée. Tout vient de ce que vous accomplissez dans la campagne.
STAR_XP = 100  # par étoile nouvellement obtenue (60 étoiles possibles)
FIRST_CLEAR_XP = 50  # première réussite d'un niveau
BOSS_XP = 200  # première victoire contre un boss

# (XP requise, titre) : 8 rangs. Le dernier se mérite en finissant presque toute la campagne en 3 étoiles (max : 7 800 XP).
RANKS = (
    (0, "Stagiaire livreur"),
    (300, "Apprenti"),
    (900, "Livreur"),
    (1800, "Éclaireur"),
    (3000, "Navigateur"),
    (4500, "Stratège"),
    (6200, "Maître des algorithmes"),
    (7700, "Légende d'AlgoVis"),
)
MAX_XP = 60 * STAR_XP + 20 * FIRST_CLEAR_XP + 4 * BOSS_XP


def default_save_path() -> Path:
    base = os.environ.get("ALGOVIS_SAVE_DIR")
    folder = Path(base) if base else Path.home() / ".algovis"
    return folder / "progress.json"


def rank_index(xp: int) -> int:
    """Indice du rang (0..7) pour ``xp`` points d'expérience."""
    index = 0
    for i, (needed, _name) in enumerate(RANKS):
        if xp >= needed:
            index = i
    return index


def rank_name(xp: int) -> str:
    return RANKS[rank_index(xp)][1]


def rank_bounds(xp: int) -> tuple[int, Optional[int]]:
    """(XP du rang actuel, XP du rang suivant ou None au rang maximal)."""
    i = rank_index(xp)
    nxt = RANKS[i + 1][0] if i + 1 < len(RANKS) else None
    return RANKS[i][0], nxt


@dataclass
class LevelRecord:
    stars: int = 0
    best_score: int = 0
    attempts: int = 0


@dataclass
class Gain:
    """Ce que rapporte une partie : on ne paie que les progrès (pas de farm en rejouant)."""

    xp: int
    new_stars: int
    first_clear: bool
    boss_bonus: bool
    rank_up: bool
    rank: str

    def breakdown(self) -> str:
        parts = []
        if self.new_stars:
            parts.append(f"{self.new_stars} nouvelle{'s' if self.new_stars > 1 else ''} étoile{'s' if self.new_stars > 1 else ''} × {STAR_XP}")
        if self.first_clear:
            parts.append(f"première réussite +{FIRST_CLEAR_XP}")
        if self.boss_bonus:
            parts.append(f"boss vaincu +{BOSS_XP}")
        return " · ".join(parts)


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
                lid: {"stars": r.stars, "best_score": r.best_score, "attempts": r.attempts}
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
    def rank(self) -> str:
        return rank_name(self.xp)

    def boss_beaten(self, world: int) -> bool:
        boss = next(lv for lv in levels_of(world) if lv.boss)
        return self.stars(boss.id) >= 1

    def world_unlocked(self, world: int) -> bool:
        """Un monde s'ouvre en battant le boss du précédent ET en ayant assez d'étoiles."""
        if world == 1:
            return True
        return self.boss_beaten(world - 1) and self.total_stars >= WORLDS[world - 1].unlock_stars

    def world_lock_reason(self, world: int) -> str:
        if self.world_unlocked(world):
            return ""
        if not self.boss_beaten(world - 1):
            boss = next(lv for lv in levels_of(world - 1) if lv.boss)
            return f"Battez {boss.boss}"
        return f"Encore {WORLDS[world - 1].unlock_stars - self.total_stars} ★ requises"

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
    def register(self, level_id: str, stars: int, score: int) -> Gain:
        lv = get_level(level_id)
        rec = self.records.setdefault(level_id, LevelRecord())
        rec.attempts += 1
        before = rank_index(self.xp)
        first = rec.stars == 0 and stars > 0
        new_stars = max(0, stars - rec.stars)
        boss = first and bool(lv.boss)
        gained = STAR_XP * new_stars + (FIRST_CLEAR_XP if first else 0) + (BOSS_XP if boss else 0)
        rec.stars = max(rec.stars, stars)
        rec.best_score = max(rec.best_score, score)
        self.xp += gained
        self.save()
        return Gain(gained, new_stars, first, boss, rank_index(self.xp) > before, rank_name(self.xp))
