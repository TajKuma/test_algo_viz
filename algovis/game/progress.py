"""Progression du joueur : colis livrés et perdus, pièces, boutique, carte du jour, déblocages, sauvegarde.

Format JSON versionné, écriture atomique, lecture tolérante : un fichier abîmé
est mis de côté (``.bak``) et ne fait jamais planter le jeu. Les sauvegardes de
la version précédente (v2) sont migrées, pas perdues.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Set

from algovis.game import shop
from algovis.game.levels import WORLDS, all_levels, get_level, levels_of

SAVE_VERSION = 3  # v3 : colis, pièces, boutique, carte du jour (v2 : campagne refondue, avec XP)
READABLE_VERSIONS = (2, 3)

# Pièces : tout vient des colis livrés. On ne paie que les progrès (rejouer rapporte très peu).
COINS_FIRST_CLEAR = 20  # première livraison réussie d'un niveau
COINS_PER_STAR = 10  # par étoile nouvellement obtenue
COINS_BOSS = 50  # première victoire contre un boss
COINS_REPLAY = 2  # livraison réussie d'un niveau déjà maîtrisé
COINS_DAILY = 25  # première livraison du jour
COINS_DAILY_STAR = 15  # par étoile obtenue sur la carte du jour (progrès du jour uniquement)

# (colis livrés requis, titre) : le titre reflète le nombre de colis réellement livrés.
TITLES = (
    (0, "Stagiaire"),
    (5, "Livreur"),
    (15, "Livreur confirmé"),
    (35, "Coursier"),
    (70, "Coursier expert"),
    (120, "Maître coursier"),
    (200, "Légende de la livraison"),
)


def default_save_path() -> Path:
    base = os.environ.get("ALGOVIS_SAVE_DIR")
    folder = Path(base) if base else Path.home() / ".algovis"
    return folder / "progress.json"


def title_index(delivered: int) -> int:
    index = 0
    for i, (needed, _name) in enumerate(TITLES):
        if delivered >= needed:
            index = i
    return index


def title_for(delivered: int) -> str:
    return TITLES[title_index(delivered)][1]


def next_title(delivered: int) -> Optional[tuple[int, str]]:
    """(colis restants, titre suivant) ou None au titre maximal."""
    i = title_index(delivered)
    if i + 1 >= len(TITLES):
        return None
    needed, name = TITLES[i + 1]
    return needed - delivered, name


@dataclass
class LevelRecord:
    stars: int = 0
    best_score: int = 0
    attempts: int = 0


@dataclass
class DailyRecord:
    stars: int = 0
    attempts: int = 0


@dataclass
class Gain:
    """Ce que rapporte une partie : on ne paie que les progrès."""

    coins: int = 0
    new_stars: int = 0
    first_clear: bool = False
    boss_bonus: bool = False
    delivered: bool = False  # colis livré (au moins 1 étoile)
    lost: bool = False  # colis perdu (0 étoile)
    title_up: str = ""  # nouveau titre de livreur, s'il y en a un
    daily: bool = False


class Progress:
    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path else default_save_path()
        self._clear()
        self.load()

    def _clear(self) -> None:
        self.records: Dict[str, LevelRecord] = {}
        self.delivered = 0
        self.lost = 0
        self.coins = 0
        self.owned: Set[str] = set(shop.DEFAULT_OWNED)
        self.loadout: Dict[str, str] = dict(shop.DEFAULT_LOADOUT)
        self.daily: Dict[str, DailyRecord] = {}

    # ----------------------------------------------------------- persistance
    def load(self) -> None:
        self._clear()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            version = data.get("version")
            if version not in READABLE_VERSIONS:
                raise ValueError("version inconnue")
            for level_id, raw in data.get("levels", {}).items():
                self.records[level_id] = LevelRecord(
                    stars=max(0, min(3, int(raw.get("stars", 0)))),
                    best_score=max(0, int(raw.get("best_score", 0))),
                    attempts=max(0, int(raw.get("attempts", 0))),
                )
            if version == 2:
                self._migrate_v2()
            else:
                self.delivered = max(0, int(data.get("delivered", 0)))
                self.lost = max(0, int(data.get("lost", 0)))
                self.coins = max(0, int(data.get("coins", 0)))
                owned = {i for i in data.get("owned", []) if i in shop.BY_ID}
                self.owned |= owned
                for slot, item_id in dict(data.get("loadout", {})).items():
                    item = shop.BY_ID.get(item_id)
                    if item and item.slot == slot and item_id in self.owned:
                        self.loadout[slot] = item_id
                for day, raw in dict(data.get("daily", {})).items():
                    date.fromisoformat(day)
                    self.daily[day] = DailyRecord(
                        stars=max(0, min(3, int(raw.get("stars", 0)))),
                        attempts=max(0, int(raw.get("attempts", 0))),
                    )
        except FileNotFoundError:
            pass
        except (ValueError, TypeError, AttributeError, OSError):
            self._quarantine()
            self._clear()

    def _migrate_v2(self) -> None:
        """Ancienne sauvegarde : mêmes étoiles ; les colis et pièces sont déduits de ce qui a été accompli."""
        for level_id, rec in self.records.items():
            if rec.stars <= 0:
                continue
            try:
                boss = bool(get_level(level_id).boss)
            except KeyError:
                continue
            self.delivered += 1
            self.coins += COINS_FIRST_CLEAR + COINS_PER_STAR * rec.stars + (COINS_BOSS if boss else 0)

    def _quarantine(self) -> None:
        try:
            self.path.replace(self.path.with_suffix(".bak"))
        except OSError:
            pass

    def save(self) -> bool:
        """Écrit la sauvegarde ; renvoie False (sans lever) si le disque refuse."""
        payload = {
            "version": SAVE_VERSION,
            "delivered": self.delivered,
            "lost": self.lost,
            "coins": self.coins,
            "owned": sorted(self.owned),
            "loadout": self.loadout,
            "daily": {d: {"stars": r.stars, "attempts": r.attempts} for d, r in self.daily.items()},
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
        self._clear()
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
    def title(self) -> str:
        return title_for(self.delivered)

    @property
    def campaign_levels_cleared(self) -> int:
        return sum(1 for lv in all_levels() if self.stars(lv.id) >= 1)

    @property
    def skin(self) -> shop.Skin:
        return shop.skin_of(self.loadout)

    # ------------------------------------------------------------ carte du jour
    def daily_record(self, day: date) -> DailyRecord:
        return self.daily.get(day.isoformat(), DailyRecord())

    def daily_done(self, day: date) -> bool:
        return self.daily_record(day).stars >= 1

    def streak(self, today: date) -> int:
        """Jours consécutifs livrés. La série tient encore si aujourd'hui n'est pas encore fait."""
        day = today if self.daily_done(today) else today - timedelta(days=1)
        count = 0
        while self.daily_done(day):
            count += 1
            day -= timedelta(days=1)
        return count

    def daily_total(self) -> int:
        return sum(1 for r in self.daily.values() if r.stars >= 1)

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
    def _count_parcel(self, stars: int) -> tuple[bool, bool, str]:
        before = title_index(self.delivered)
        if stars > 0:
            self.delivered += 1
        else:
            self.lost += 1
        up = TITLES[title_index(self.delivered)][1] if title_index(self.delivered) > before else ""
        return stars > 0, stars <= 0, up

    def register(self, level_id: str, stars: int, score: int) -> Gain:
        lv = get_level(level_id)
        rec = self.records.setdefault(level_id, LevelRecord())
        rec.attempts += 1
        first = rec.stars == 0 and stars > 0
        new_stars = max(0, stars - rec.stars)
        boss = first and bool(lv.boss)
        coins = COINS_PER_STAR * new_stars + (COINS_FIRST_CLEAR if first else 0) + (COINS_BOSS if boss else 0)
        if stars > 0 and not coins:
            coins = COINS_REPLAY
        rec.stars = max(rec.stars, stars)
        rec.best_score = max(rec.best_score, score)
        self.coins += coins
        delivered, lost, up = self._count_parcel(stars)
        self.save()
        return Gain(coins, new_stars, first, boss, delivered, lost, up)

    def register_daily(self, day: date, stars: int) -> Gain:
        """Résultat de la carte du jour : la prime d'entrée n'est versée qu'une fois par jour."""
        rec = self.daily.setdefault(day.isoformat(), DailyRecord())
        rec.attempts += 1
        first = rec.stars == 0 and stars > 0
        new_stars = max(0, stars - rec.stars)
        coins = COINS_DAILY_STAR * new_stars + (COINS_DAILY if first else 0)
        if stars > 0 and not coins:
            coins = COINS_REPLAY
        rec.stars = max(rec.stars, stars)
        self.coins += coins
        delivered, lost, up = self._count_parcel(stars)
        self.save()
        return Gain(coins, new_stars, first, False, delivered, lost, up, daily=True)

    # --------------------------------------------------------------- boutique
    def can_buy(self, item_id: str) -> bool:
        item = shop.BY_ID.get(item_id)
        return bool(item) and item_id not in self.owned and self.coins >= item.price

    def buy(self, item_id: str) -> bool:
        """Achète et équipe l'objet. Renvoie False si inconnu, déjà possédé ou trop cher."""
        if not self.can_buy(item_id):
            return False
        item = shop.BY_ID[item_id]
        self.coins -= item.price
        self.owned.add(item_id)
        self.loadout[item.slot] = item_id
        self.save()
        return True

    def equip(self, item_id: str) -> bool:
        item = shop.BY_ID.get(item_id)
        if not item or item_id not in self.owned:
            return False
        self.loadout[item.slot] = item_id
        self.save()
        return True
