"""Progression, déblocages et sauvegarde."""

import json

import pytest

from algovis.game.levels import all_levels, get_level, levels_of
from algovis.game.progress import Progress, player_level, xp_bounds


@pytest.fixture()
def prog(tmp_path):
    return Progress(tmp_path / "save.json")


def test_depart_vierge(prog):
    assert prog.xp == 0 and prog.total_stars == 0 and prog.level == 1
    assert prog.level_unlocked("1-1") and not prog.level_unlocked("1-2")
    assert prog.world_unlocked(1) and not prog.world_unlocked(2)


def test_deblocage_du_niveau_suivant_par_une_etoile(prog):
    prog.register("1-1", 1, 700, [])
    assert prog.level_unlocked("1-2") and not prog.level_unlocked("1-3")


def test_un_echec_ne_debloque_rien(prog):
    gain = prog.register("1-1", 0, 0, [])
    assert gain.xp == 0 and not prog.level_unlocked("1-2")


def test_deblocage_des_mondes_par_etoiles(prog):
    for lv in levels_of(1):
        prog.register(lv.id, 3, 1000, [])
    assert prog.world_unlocked(2) and not prog.world_unlocked(3)
    assert prog.level_unlocked("2-1") and not prog.level_unlocked("2-2")


def test_on_ne_gagne_l_experience_qu_une_fois(prog):
    g1 = prog.register("1-1", 2, 900, [])
    g2 = prog.register("1-1", 2, 900, [])
    g3 = prog.register("1-1", 3, 1000, [])
    assert g1.xp > 0 and g2.xp == 0 and g3.xp > 0
    assert prog.stars("1-1") == 3


def test_le_meilleur_score_et_les_etoiles_ne_baissent_jamais(prog):
    prog.register("1-1", 3, 1000, [])
    prog.register("1-1", 1, 300, [])
    assert prog.stars("1-1") == 3 and prog.record("1-1").best_score == 1000


def test_objectifs_secondaires_payes_une_seule_fois(prog):
    g1 = prog.register("1-2", 2, 800, ["near"])
    g2 = prog.register("1-2", 2, 800, ["near"])
    assert g1.new_secondary == ["near"] and g2.new_secondary == []


def test_niveau_du_joueur():
    assert player_level(0) == 1 and player_level(49) == 1 and player_level(50) == 2
    for lvl in range(1, 8):
        lo, hi = xp_bounds(lvl)
        assert player_level(lo) == lvl and player_level(hi - 1) == lvl and player_level(hi) == lvl + 1


def test_sauvegarde_et_rechargement(tmp_path):
    path = tmp_path / "dir" / "save.json"
    p = Progress(path)
    p.register("1-1", 3, 1000, [])
    p.register("1-2", 2, 800, ["near"])
    q = Progress(path)
    assert q.xp == p.xp and q.stars("1-1") == 3 and q.record("1-2").secondary == ["near"]


def test_fichier_corrompu_ne_plante_pas(tmp_path):
    path = tmp_path / "save.json"
    path.write_text("{ pas du json", encoding="utf-8")
    p = Progress(path)
    assert p.xp == 0 and p.records == {}
    assert path.with_suffix(".bak").exists()  # mis de côté


def test_version_inconnue_et_valeurs_absurdes(tmp_path):
    path = tmp_path / "save.json"
    path.write_text(json.dumps({"version": 99, "xp": 5}), encoding="utf-8")
    assert Progress(path).xp == 0
    path.write_text(json.dumps({"version": 1, "xp": -50, "levels": {"1-1": {"stars": 99, "best_score": -3}}}), encoding="utf-8")
    p = Progress(path)
    assert p.xp == 0 and p.stars("1-1") == 3 and p.record("1-1").best_score == 0


def test_ecriture_impossible_ne_plante_pas(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    p = Progress(blocker / "sub" / "save.json")  # le « dossier » est un fichier
    assert p.save() is False
    p.register("1-1", 1, 1, [])  # n'explose pas


def test_reinitialisation(prog):
    prog.register("1-1", 3, 1000, [])
    prog.reset()
    assert prog.xp == 0 and Progress(prog.path).total_stars == 0


def test_la_campagne_est_completable_dans_l_ordre(prog):
    for lv in all_levels():
        assert prog.level_unlocked(lv.id), lv.id
        prog.register(lv.id, 3, 1000, [])
    assert prog.total_stars == 60 and prog.next_level("4-5") is None


def test_les_mondes_exigent_la_progression_du_monde_precedent(prog):
    from algovis.game.levels import WORLDS
    for lv in levels_of(1):
        prog.register(lv.id, 3, 1000, [])
    assert prog.world_unlocked(2) and not prog.world_unlocked(3)
    for lv in levels_of(2):
        prog.register(lv.id, 3, 1000, [])
    assert prog.world_unlocked(3) and not prog.world_unlocked(4)
    maxima = [3 * len(levels_of(w.number)) for w in WORLDS]
    for i, w in enumerate(WORLDS[1:], start=1):
        assert w.unlock_stars <= sum(maxima[:i])  # toujours atteignable
