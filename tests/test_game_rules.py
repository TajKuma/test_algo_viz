"""Règles du mode Aventure : testées sans interface."""

import pytest

from algovis.game import levels, quiz
from algovis.game.levels import ASTAR, BFS, DFS, DIJKSTRA, GREEDY, SPECS, WORLDS, all_levels, get_level
from algovis.game.model import CHOOSE, MISSION, PREDICT
from algovis.game.rules import (
    AttemptRunner, Courier, explain, optimal_cost, optimal_plan, order_cost, par_cost, run_attempt, score_attempt,
    simulate_energy,
)
from algovis.game.terrain import GameMap


def test_la_campagne_a_quatre_mondes_et_vingt_niveaux():
    assert len(WORLDS) == 4 and len(all_levels()) == 20
    assert {lv.kind for lv in all_levels()} == {MISSION, CHOOSE, PREDICT}
    assert [lv.id for lv in all_levels()] == [s.id for s in SPECS]


def test_la_generation_est_deterministe():
    a = levels.build_level(SPECS[7])
    b = levels.build_level(SPECS[7])
    assert a.map.tiles == b.map.tiles and a.energy == b.energy


@pytest.mark.parametrize("lv", all_levels(), ids=lambda lv: lv.id)
def test_chaque_niveau_est_soluble_avec_chaque_algorithme_autorise(lv):
    assert optimal_cost(lv) is not None
    for algo in lv.allowed:
        assert run_attempt(lv, algo).reached, algo
    if lv.energy is not None:
        assert lv.energy >= optimal_cost(lv)  # le niveau est jouable : l'optimum passe


@pytest.mark.parametrize("lv", all_levels(), ids=lambda lv: lv.id)
def test_les_points_cles_sont_sur_un_terrain_praticable(lv):
    for cell in lv.map.key_points():
        assert lv.map.terrain(cell).passable
    assert len(set(lv.map.key_points())) == len(lv.map.key_points())


@pytest.mark.parametrize("lv", [lv for lv in all_levels() if lv.kind == MISSION], ids=lambda lv: lv.id)
def test_l_optimum_est_atteint_par_dijkstra_et_astar_jamais_battu(lv):
    best, order = optimal_plan(lv)
    for algo in (a for a in (DIJKSTRA, ASTAR) if a in lv.allowed):
        assert run_attempt(lv, algo, order).cost == best
    for algo in lv.allowed:  # personne ne bat l'optimum, quel que soit l'ordre
        assert run_attempt(lv, algo).cost >= best


def test_chaque_niveau_enseigne_ce_qu_il_annonce():
    def cost(lid, algo):
        return run_attempt(get_level(lid), algo).cost

    assert cost("2-1", BFS) > optimal_cost(get_level("2-1"))  # BFS n'est plus optimal avec des coûts
    assert cost("1-2", DFS) > optimal_cost(get_level("1-2"))
    assert cost("1-3", BFS) == optimal_cost(get_level("1-3"))  # mais l'est à coûts égaux
    lv = get_level("3-1")
    assert run_attempt(lv, ASTAR).explored * 1.6 < run_attempt(lv, DIJKSTRA).explored
    lv = get_level("4-2")
    assert run_attempt(lv, BFS).hazards > 0 and run_attempt(lv, DIJKSTRA).hazards == 0
    lv = get_level("4-3")
    assert order_cost(lv, lv.stops) > optimal_cost(lv)  # l'ordre de visite compte


def test_les_niveaux_a_energie_punissent_les_mauvais_choix():
    for lid in ("1-4", "2-2", "4-4", "4-5"):
        lv = get_level(lid)
        assert run_attempt(lv, BFS if BFS in lv.allowed else lv.allowed[0]).stranded_at is not None or lid == "1-4"
    lv = get_level("1-4")
    assert run_attempt(lv, DFS).stranded_at is not None
    assert run_attempt(lv, BFS).ok


def test_les_etoiles_recompensent_la_qualite_pas_la_vitesse_de_calcul():
    lv = get_level("2-3")
    astar, dijkstra = run_attempt(lv, ASTAR), run_attempt(lv, DIJKSTRA)
    assert astar.explored < dijkstra.explored
    ra, rd = score_attempt(lv, astar), score_attempt(lv, dijkstra)
    assert ra.stars == rd.stars == 3  # même qualité de solution -> mêmes étoiles
    bfs = score_attempt(lv, run_attempt(lv, BFS))
    assert bfs.stars < 3


def test_seuils_d_etoiles():
    lv = get_level("2-1")
    opt = optimal_cost(lv)
    assert par_cost(opt) > opt
    result = score_attempt(lv, run_attempt(lv, DIJKSTRA))
    assert result.stars == 3 and result.ok and result.score >= 1000
    assert score_attempt(lv, run_attempt(lv, BFS)).stars == 0  # BFS ignore la boue : panne d'énergie
    lv = get_level("2-3")
    assert score_attempt(lv, run_attempt(lv, BFS)).stars in (1, 2)  # sans réserve limitée : arrive, mais pas parfait


def test_panne_d_energie_zero_etoile():
    lv = get_level("1-4")
    result = score_attempt(lv, run_attempt(lv, DFS))
    assert result.stars == 0 and not result.ok and result.score == 0


def test_energie_les_depenses_sont_exactes():
    lv = get_level("1-4")
    attempt = run_attempt(lv, BFS)
    left, stranded = simulate_energy(lv, attempt.path)
    assert stranded is None and left == lv.energy - attempt.cost


def test_le_coureur_suit_les_memes_regles_que_la_simulation():
    for lid in ("1-4", "2-2", "4-5"):
        lv = get_level(lid)
        for algo in lv.allowed:
            attempt = run_attempt(lv, algo)
            courier = Courier(lv, attempt.path)
            for _ in range(100000):
                courier.advance(0.37)
                if courier.status != Courier.RUNNING:
                    break
            assert (courier.status == Courier.ARRIVED) == attempt.ok, (lid, algo)
            if attempt.ok:
                assert courier.energy_left == attempt.energy_left
                assert courier.hazards == attempt.hazards


def test_le_coureur_la_boue_prend_plus_de_temps():
    m = GameMap.blank(1, 4, (0, 0), (0, 3))
    m.set((0, 1), "mud")
    from algovis.game.model import Level
    lv = Level("t", 1, 1, "t", MISSION, "", "", "", m, (BFS,))
    courier = Courier(lv, [(0, 0), (0, 1), (0, 2), (0, 3)])
    courier.advance(4.9)
    assert courier.idx == 0  # entrer dans la boue prend 5 s
    courier.advance(0.2)
    assert courier.idx == 1
    courier.advance(1.0)
    assert courier.idx == 2


def test_les_etapes_sont_visitees_dans_l_ordre_choisi():
    lv = get_level("4-3")
    order = list(reversed(lv.stops))
    attempt = run_attempt(lv, DIJKSTRA, order)
    positions = [attempt.path.index(c) for c in order]
    assert positions == sorted(positions) and attempt.reached
    assert order_cost(lv, order) == attempt.cost


def test_l_ordre_optimal_bat_chaque_permutation():
    import itertools
    lv = get_level("4-3")
    best = min(order_cost(lv, p) for p in itertools.permutations(lv.stops))
    assert optimal_cost(lv) == best


def test_runner_par_paquets_equivaut_a_pas_a_pas():
    lv = get_level("4-1")
    a = AttemptRunner(lv, ASTAR, lv.stops)
    b = AttemptRunner(lv, ASTAR, lv.stops)
    while not a.done:
        a.advance(1)
    b.advance(10**6)
    assert a.attempt().path == b.attempt().path and a.explored == b.explored


def test_les_explications_citent_les_vraies_donnees():
    lv = get_level("2-1")
    attempt = run_attempt(lv, BFS)
    text = " ".join(explain(lv, attempt, score_attempt(lv, attempt)))
    assert str(attempt.cost) in text and str(optimal_cost(lv)) in text
    lv = get_level("3-1")
    attempt = run_attempt(lv, DIJKSTRA)
    text = " ".join(explain(lv, attempt, score_attempt(lv, attempt)))
    assert str(run_attempt(lv, ASTAR).explored) in text


def test_quiz_choix_coherent_avec_la_theorie():
    for lv in all_levels():
        if lv.kind == CHOOSE:
            q = quiz.build_choose(lv)
            assert len(q.correct) == 1
            assert all(o.explanation for o in q.options)
    assert quiz.build_choose(get_level("2-5")).correct == [DIJKSTRA]
    assert quiz.build_choose(get_level("3-3")).correct == [ASTAR]


def test_quiz_prediction_chemins_distincts_et_reponse_unique():
    for lv in all_levels():
        if lv.kind == PREDICT:
            q = quiz.build_predict(lv)
            assert len({(c.steps, c.cost) for c in q.candidates}) == 3
            assert [c.algo for c in q.candidates].count(q.target) == 1
            target = next(c for c in q.candidates if c.algo == q.target)
            assert target.path == run_attempt(lv, q.target).path


def test_etoiles_de_quiz():
    assert [quiz.stars_for_mistakes(n) for n in range(5)] == [3, 2, 1, 1, 1]
