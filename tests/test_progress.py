"""Progression, rangs, déblocages et sauvegarde."""

import json

import pytest

from algovis.game.levels import WORLDS, all_levels, get_level, levels_of
from algovis.game.progress import (
    BOSS_XP, FIRST_CLEAR_XP, MAX_XP, RANKS, STAR_XP, Progress, rank_bounds, rank_index, rank_name,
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
    assert prog.xp == 0 and prog.total_stars == 0 and prog.rank == "Stagiaire livreur"
    assert prog.level_unlocked("1-1") and not prog.level_unlocked("1-2")
    assert prog.world_unlocked(1) and not prog.world_unlocked(2)


def test_deblocage_du_niveau_suivant_par_une_etoile(prog):
    clear(prog, "1-1", 1)
    assert prog.level_unlocked("1-2") and not prog.level_unlocked("1-3")


def test_un_echec_ne_debloque_rien(prog):
    gain = prog.register("1-1", 0, 0)
    assert gain.xp == 0 and not prog.level_unlocked("1-2")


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


def test_on_ne_gagne_l_experience_qu_une_fois(prog):
    g1 = clear(prog, "1-1", 2)
    g2 = clear(prog, "1-1", 2)
    g3 = clear(prog, "1-1", 3)
    assert g1.xp == 2 * STAR_XP + FIRST_CLEAR_XP and g1.first_clear
    assert g2.xp == 0
    assert g3.xp == STAR_XP and prog.stars("1-1") == 3


def test_bonus_de_boss_une_seule_fois(prog):
    g1 = clear(prog, "1-5", 1)
    g2 = clear(prog, "1-5", 2)
    assert g1.boss_bonus and g1.xp == STAR_XP + FIRST_CLEAR_XP + BOSS_XP
    assert not g2.boss_bonus and g2.xp == STAR_XP


def test_decomposition_lisible_du_gain(prog):
    text = clear(prog, "1-5", 3).breakdown()
    assert "3 nouvelles étoiles" in text and "boss vaincu" in text and "première réussite" in text


def test_les_etoiles_et_le_meilleur_score_ne_baissent_jamais(prog):
    prog.register("1-1", 3, 1000)
    prog.register("1-1", 1, 300)
    assert prog.stars("1-1") == 3 and prog.record("1-1").best_score == 1000


def test_rangs_nommes_et_progressifs():
    assert len(RANKS) == 8
    needed = [x for x, _ in RANKS]
    assert needed == sorted(needed) and needed[0] == 0
    assert rank_name(0) == RANKS[0][1] and rank_name(MAX_XP) == RANKS[-1][1]
    for i, (xp, name) in enumerate(RANKS):
        assert rank_index(xp) == i and rank_name(xp) == name
        lo, hi = rank_bounds(xp)
        assert lo == xp and (hi == RANKS[i + 1][0] if i + 1 < len(RANKS) else hi is None)
    assert rank_index(RANKS[1][0] - 1) == 0


def test_le_dernier_rang_se_merite_en_finissant_la_campagne(prog):
    """Le maximum d'XP est atteignable, et un joueur moyen (2 étoiles partout) reste loin du sommet."""
    assert RANKS[-1][0] <= MAX_XP
    for lv in all_levels():
        clear(prog, lv.id, 3)
    assert prog.xp == MAX_XP and prog.rank == RANKS[-1][1]
    avg = Progress(prog.path.with_name("avg.json"))
    for lv in all_levels():
        clear(avg, lv.id, 2)
    assert RANKS[5][0] <= avg.xp < RANKS[6][0] and avg.rank == "Stratège"  # 2 étoiles partout : 6e rang sur 8


def test_montee_de_rang_signalee(prog):
    gains = [clear(prog, lv.id, 3) for lv in levels_of(1)]
    assert any(g.rank_up for g in gains)
    assert gains[-1].rank == prog.rank


def test_sauvegarde_et_rechargement(tmp_path):
    path = tmp_path / "dir" / "save.json"
    p = Progress(path)
    clear(p, "1-1", 3)
    clear(p, "1-2", 2)
    q = Progress(path)
    assert q.xp == p.xp and q.stars("1-1") == 3 and q.stars("1-2") == 2


def test_fichier_corrompu_ne_plante_pas(tmp_path):
    path = tmp_path / "save.json"
    path.write_text("{ pas du json", encoding="utf-8")
    p = Progress(path)
    assert p.xp == 0 and p.records == {}
    assert path.with_suffix(".bak").exists()


def test_ancienne_sauvegarde_mise_de_cote(tmp_path):
    """Les étoiles de l'ancien barème ne signifient plus la même chose : on repart proprement."""
    path = tmp_path / "save.json"
    path.write_text(json.dumps({"version": 1, "xp": 900, "levels": {"1-1": {"stars": 3}}}), encoding="utf-8")
    p = Progress(path)
    assert p.xp == 0 and p.total_stars == 0
    assert path.with_suffix(".bak").exists()


def test_valeurs_absurdes_bornees(tmp_path):
    path = tmp_path / "save.json"
    path.write_text(json.dumps({"version": 2, "xp": -50, "levels": {"1-1": {"stars": 99, "best_score": -3}}}), encoding="utf-8")
    p = Progress(path)
    assert p.xp == 0 and p.stars("1-1") == 3 and p.record("1-1").best_score == 0


def test_ecriture_impossible_ne_plante_pas(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    p = Progress(blocker / "sub" / "save.json")
    assert p.save() is False
    p.register("1-1", 1, 1)


def test_reinitialisation(prog):
    clear(prog, "1-1", 3)
    prog.reset()
    assert prog.xp == 0 and Progress(prog.path).total_stars == 0


def test_la_campagne_est_completable_dans_l_ordre(prog):
    for lv in all_levels():
        assert prog.level_unlocked(lv.id), lv.id
        clear(prog, lv.id, 3)
    assert prog.total_stars == 60 and prog.next_level("4-5") is None
