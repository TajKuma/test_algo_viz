"""Progression : colis, pièces, titres, boutique, carte du jour, déblocages et sauvegarde."""

import json

import pytest

from algovis.game.levels import WORLDS, all_levels, get_level, levels_of
from datetime import date, timedelta

from algovis.game import shop
from algovis.game.progress import (
    COINS_BOSS, COINS_DAILY, COINS_DAILY_STAR, COINS_FIRST_CLEAR, COINS_PER_STAR, COINS_REPLAY, Progress,
    next_title, title_for,
)


@pytest.fixture()
def prog(tmp_path):
    return Progress(tmp_path / "save.json")


def clear(prog, level_id, stars=3):
    return prog.register(level_id, stars, 1000)


def clear_world(prog, world, stars=3):
    for lv in levels_of(world):
        clear(prog, lv.id, stars)


def test_depart_vierge(prog):
    assert prog.coins == 0 and prog.total_stars == 0 and prog.title == "Stagiaire"
    assert prog.level_unlocked("1-1") and not prog.level_unlocked("1-2")
    assert prog.world_unlocked(1) and not prog.world_unlocked(2)


def test_deblocage_du_niveau_suivant_par_une_etoile(prog):
    clear(prog, "1-1", 1)
    assert prog.level_unlocked("1-2") and not prog.level_unlocked("1-3")


def test_un_echec_ne_debloque_rien(prog):
    gain = prog.register("1-1", 0, 0)
    assert gain.coins == 0 and not prog.level_unlocked("1-2")


def test_chaque_monde_se_termine_par_un_boss_et_le_dernier_est_final():
    for w in WORLDS:
        lvls = levels_of(w.number)
        assert [bool(lv.boss) for lv in lvls] == [False, False, False, False, True]
        assert lvls[-1].index == 5
    assert [lv.final for lv in all_levels() if lv.final] == [True]
    assert get_level("4-5").final and get_level("4-5").tag == "BOSS FINAL"
    assert get_level("1-5").tag == "MINI-BOSS"


def test_un_monde_exige_le_boss_et_assez_d_etoiles(prog):
    for lv in levels_of(1)[:4]:
        clear(prog, lv.id, 3)  # 12 étoiles >= 7, mais le boss n'est pas battu
    assert not prog.world_unlocked(2)
    assert "Gardien" in prog.world_lock_reason(2)
    clear(prog, "1-5", 1)
    assert prog.world_unlocked(2) and prog.level_unlocked("2-1") and not prog.level_unlocked("2-2")


def test_le_boss_ne_suffit_pas_sans_les_etoiles(prog):
    for lv in levels_of(1):
        clear(prog, lv.id, 1)  # 5 étoiles seulement
    assert not prog.world_unlocked(2)
    assert "★" in prog.world_lock_reason(2)


def test_les_seuils_sont_atteignables():
    maxima = [3 * len(levels_of(w.number)) for w in WORLDS]
    for i, w in enumerate(WORLDS[1:], start=1):
        assert w.unlock_stars <= sum(maxima[:i])


def test_on_ne_gagne_les_pieces_qu_une_fois(prog):
    g1 = clear(prog, "1-1", 3)
    assert g1.coins == COINS_FIRST_CLEAR + 3 * COINS_PER_STAR and g1.first_clear and g1.new_stars == 3
    g2 = clear(prog, "1-1", 3)
    assert g2.coins == COINS_REPLAY and not g2.first_clear and g2.new_stars == 0
    g3 = prog.register("1-2", 1, 100)
    g4 = prog.register("1-2", 3, 900)
    assert g4.coins == 2 * COINS_PER_STAR and not g4.first_clear and g3.coins == COINS_FIRST_CLEAR + COINS_PER_STAR


def test_bonus_de_boss_une_seule_fois(prog):
    first = clear(prog, "1-5", 1)
    assert first.boss_bonus and first.coins == COINS_FIRST_CLEAR + COINS_PER_STAR + COINS_BOSS
    assert not clear(prog, "1-5", 3).boss_bonus


def test_colis_livres_et_perdus(prog):
    assert (prog.delivered, prog.lost) == (0, 0)
    lost = prog.register("1-1", 0, 0)
    assert lost.lost and not lost.delivered and lost.coins == 0 and (prog.delivered, prog.lost) == (0, 1)
    ok = clear(prog, "1-1", 2)
    assert ok.delivered and (prog.delivered, prog.lost) == (1, 1)
    clear(prog, "1-1", 3)  # rejouer une réussite compte comme un colis livré de plus
    assert prog.delivered == 2


def test_titres_selon_les_colis_livres(prog):
    assert [title_for(n) for n in (0, 4, 5, 15, 200)] == ["Stagiaire", "Stagiaire", "Livreur", "Livreur confirmé", "Légende de la livraison"]
    assert next_title(0) == (5, "Livreur") and next_title(200) is None
    ups = [prog.register("1-1", 1, 1).title_up for _ in range(5)]
    assert ups == ["", "", "", "", "Livreur"]
    assert prog.title == "Livreur"


def test_les_etoiles_et_le_meilleur_score_ne_baissent_jamais(prog):
    prog.register("1-1", 3, 1000)
    prog.register("1-1", 1, 300)
    assert prog.stars("1-1") == 3 and prog.record("1-1").best_score == 1000


def test_sauvegarde_et_rechargement(tmp_path):
    path = tmp_path / "dir" / "save.json"
    p = Progress(path)
    clear(p, "1-1", 3)
    clear(p, "1-2", 2)
    q = Progress(path)
    assert q.coins == p.coins and q.delivered == 2 and q.stars("1-1") == 3 and q.stars("1-2") == 2


def test_fichier_corrompu_ne_plante_pas(tmp_path):
    path = tmp_path / "save.json"
    path.write_text("{ pas du json", encoding="utf-8")
    p = Progress(path)
    assert p.coins == 0 and p.records == {}
    assert path.with_suffix(".bak").exists()


def test_ancienne_sauvegarde_mise_de_cote(tmp_path):
    """Les étoiles du tout premier barème ne signifient plus la même chose : on repart proprement."""
    path = tmp_path / "save.json"
    path.write_text(json.dumps({"version": 1, "xp": 900, "levels": {"1-1": {"stars": 3}}}), encoding="utf-8")
    p = Progress(path)
    assert p.coins == 0 and p.total_stars == 0
    assert path.with_suffix(".bak").exists()


def test_valeurs_absurdes_bornees(tmp_path):
    path = tmp_path / "save.json"
    path.write_text(json.dumps({"version": 3, "coins": -50, "delivered": -2, "owned": ["inconnu", "body_gold"], "loadout": {"body": "body_gold", "hat": "hat_crown"}, "levels": {"1-1": {"stars": 99, "best_score": -3}}}), encoding="utf-8")
    p = Progress(path)
    assert p.coins == 0 and p.delivered == 0 and p.stars("1-1") == 3 and p.record("1-1").best_score == 0
    assert "inconnu" not in p.owned and p.loadout["body"] == "body_gold"
    assert p.loadout["hat"] == "hat_none"  # objet non possédé : jamais équipé


def test_ecriture_impossible_ne_plante_pas(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    p = Progress(blocker / "sub" / "save.json")
    assert p.save() is False
    p.register("1-1", 1, 1)


def test_reinitialisation(prog):
    clear(prog, "1-1", 3)
    prog.reset()
    assert prog.coins == 0 and prog.delivered == 0 and Progress(prog.path).total_stars == 0


def test_la_campagne_est_completable_dans_l_ordre(prog):
    for lv in all_levels():
        assert prog.level_unlocked(lv.id), lv.id
        clear(prog, lv.id, 3)
    assert prog.total_stars == 60 and prog.next_level("4-5") is None


def test_migration_d_une_sauvegarde_v2(tmp_path):
    path = tmp_path / "save.json"
    path.write_text(json.dumps({"version": 2, "xp": 900, "levels": {
        "1-1": {"stars": 3, "best_score": 900, "attempts": 4}, "1-5": {"stars": 1}, "9-9": {"stars": 3}}}), encoding="utf-8")
    p = Progress(path)
    assert p.stars("1-1") == 3 and p.delivered == 2  # le niveau inconnu est ignoré
    assert p.coins == (COINS_FIRST_CLEAR + 3 * COINS_PER_STAR) + (COINS_FIRST_CLEAR + COINS_PER_STAR + COINS_BOSS)
    assert not path.with_suffix(".bak").exists()
    p.save()
    assert json.loads(path.read_text(encoding="utf-8"))["version"] == 3


def test_boutique_achat_equipement(prog):
    cap = "hat_cap"
    price = shop.BY_ID[cap].price
    assert not prog.buy(cap) and cap not in prog.owned  # pas assez de pièces
    prog.coins = price + 5
    assert prog.buy(cap) and prog.coins == 5 and prog.loadout["hat"] == cap
    assert not prog.buy(cap)  # déjà possédé : on ne paie pas deux fois
    assert prog.equip("hat_none") and prog.loadout["hat"] == "hat_none"
    assert prog.equip(cap) and not prog.equip("hat_crown") and not prog.equip("inexistant")
    assert Progress(prog.path).loadout["hat"] == cap and cap in Progress(prog.path).owned


def test_catalogue_de_la_boutique():
    assert len({i.id for i in shop.ITEMS}) == len(shop.ITEMS)
    for slot in shop.SLOTS:
        free = [i for i in shop.items_of(slot) if i.price == 0]
        assert len(free) == 1 and free[0].id == shop.DEFAULT_LOADOUT[slot]
    assert shop.DEFAULT_OWNED == set(shop.DEFAULT_LOADOUT.values())
    cheap_body = shop.BY_ID["body_cyan"]
    assert shop.preview_skin(shop.DEFAULT_LOADOUT, cheap_body.id).body_top == cheap_body.colors[0]
    assert shop.skin_of({}) == shop.skin_of(shop.DEFAULT_LOADOUT)  # valeurs manquantes : apparence par défaut


def test_carte_du_jour_recompenses_et_serie(prog):
    d = date(2026, 12, 19)
    assert prog.streak(d) == 0 and not prog.daily_done(d)
    g1 = prog.register_daily(d, 2)
    assert g1.daily and g1.delivered and g1.coins == COINS_DAILY + 2 * COINS_DAILY_STAR
    g2 = prog.register_daily(d, 3)  # amélioration : seule l'étoile en plus est payée
    assert g2.coins == COINS_DAILY_STAR and prog.daily_record(d).stars == 3
    assert prog.register_daily(d, 1).coins == COINS_REPLAY and prog.daily_record(d).stars == 3
    prog.register_daily(d - timedelta(days=1), 1)
    assert prog.streak(d) == 2
    assert prog.streak(d + timedelta(days=1)) == 2  # aujourd'hui pas encore fait : la série tient
    assert prog.streak(d + timedelta(days=2)) == 0  # un jour manqué la casse
    lost = prog.register_daily(d + timedelta(days=5), 0)
    assert lost.lost and lost.coins == 0 and not prog.daily_done(d + timedelta(days=5))
    assert prog.daily_total() == 2


def test_carte_du_jour_sauvegardee(tmp_path):
    p = Progress(tmp_path / "s.json")
    p.register_daily(date(2026, 12, 19), 3)
    q = Progress(tmp_path / "s.json")
    assert q.daily_record(date(2026, 12, 19)).stars == 3 and q.coins == p.coins
