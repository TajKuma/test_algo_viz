"""Boutique : personnalisation de Volt avec les pièces gagnées en livrant des colis. Python pur."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

BODY, EYES, HAT = "body", "eyes", "hat"
SLOTS = (BODY, EYES, HAT)
SLOT_LABELS = {BODY: "Carrosserie", EYES: "Yeux", HAT: "Accessoire"}


@dataclass(frozen=True)
class Item:
    id: str
    slot: str
    name: str
    price: int
    colors: Tuple[str, ...] = ()  # carrosserie : (haut, bas, tête) · yeux : (couleur,) · accessoire : (couleur,)


ITEMS: Tuple[Item, ...] = (
    Item("body_violet", BODY, "Violet", 0, ("#9b87ff", "#5b3fd1", "#b9a9ff")),
    Item("body_cyan", BODY, "Cyan", 30, ("#67e8f9", "#0e7490", "#a5f3fc")),
    Item("body_orange", BODY, "Orange", 30, ("#fdba74", "#c2410c", "#fed7aa")),
    Item("body_green", BODY, "Menthe", 60, ("#6ee7b7", "#047857", "#a7f3d0")),
    Item("body_pink", BODY, "Rose", 60, ("#f9a8d4", "#be185d", "#fbcfe8")),
    Item("body_steel", BODY, "Acier", 100, ("#94a3b8", "#1e293b", "#cbd5e1")),
    Item("body_gold", BODY, "Or", 150, ("#fde68a", "#b45309", "#fef3c7")),
    Item("eyes_cyan", EYES, "Cyan", 0, ("#22d3ee",)),
    Item("eyes_green", EYES, "Vert", 20, ("#34d399",)),
    Item("eyes_yellow", EYES, "Jaune", 20, ("#fde047",)),
    Item("eyes_pink", EYES, "Rose", 40, ("#f472b6",)),
    Item("eyes_white", EYES, "Blanc", 40, ("#f8fafc",)),
    Item("hat_none", HAT, "Aucun", 0),
    Item("hat_cap", HAT, "Casquette", 80, ("#fb4d6d",)),
    Item("hat_headphones", HAT, "Casque audio", 120, ("#fbbf24",)),
    Item("hat_crown", HAT, "Couronne", 200, ("#fbbf24",)),
)
BY_ID: Dict[str, Item] = {i.id: i for i in ITEMS}
DEFAULT_LOADOUT: Dict[str, str] = {BODY: "body_violet", EYES: "eyes_cyan", HAT: "hat_none"}
DEFAULT_OWNED = frozenset(DEFAULT_LOADOUT.values())


def items_of(slot: str) -> Tuple[Item, ...]:
    return tuple(i for i in ITEMS if i.slot == slot)


@dataclass(frozen=True)
class Skin:
    """Apparence de Volt, prête à être dessinée."""

    body_top: str
    body_bottom: str
    head: str
    eye: str
    hat: str  # none | cap | headphones | crown
    hat_color: str


def skin_of(loadout: Dict[str, str]) -> Skin:
    body = BY_ID.get(loadout.get(BODY, ""), BY_ID[DEFAULT_LOADOUT[BODY]])
    eyes = BY_ID.get(loadout.get(EYES, ""), BY_ID[DEFAULT_LOADOUT[EYES]])
    hat = BY_ID.get(loadout.get(HAT, ""), BY_ID[DEFAULT_LOADOUT[HAT]])
    return Skin(body.colors[0], body.colors[1], body.colors[2], eyes.colors[0], hat.id.removeprefix("hat_"),
                hat.colors[0] if hat.colors else "#ffffff")


def preview_skin(loadout: Dict[str, str], item_id: str) -> Skin:
    """Apparence de Volt si on équipait ``item_id`` (aperçu au survol, avant achat)."""
    item = BY_ID[item_id]
    return skin_of({**loadout, item.slot: item.id})
