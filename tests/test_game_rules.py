"""Règles du mode Aventure : testées sans interface."""

import pytest

from algovis.game import levels, quiz
from algovis.game.levels import ASTAR, BFS, DFS, DIJKSTRA, GREEDY, SPECS, WORLDS, all_levels, get_level
from algovis.game.model import CHOOSE, MISSION, PREDICT
from algovis.game.rules import (
    Context, AttemptRunner, Courier, explain, optimal_cost, optimal_plan, order_cost, par_cost, run_attempt, score_attempt,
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
    assert quiz.build_choose(get_level("2-4")).correct == [DIJKSTRA]
    assert quiz.build_choose(get_level("3-4")).correct == [ASTAR]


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


# --------------------------------------------------------------------------- #
# Curriculum et barème d'étoiles
# --------------------------------------------------------------------------- #
def perfect_ctx(lv):
    return Context(frozenset(lv.allowed), 0 if lv.pretest else None)


def stars(lv, algo, ctx=None, order=None):
    attempt = run_attempt(lv, algo, order)
    return score_attempt(lv, attempt, ctx or perfect_ctx(lv)).stars


def best_order(lv):
    return optimal_plan(lv)[1] if lv.stops else None


def test_chaque_niveau_enseigne_ce_qu_il_annonce():
    def cost(lid, algo):
        return run_attempt(get_level(lid), algo).cost

    assert cost("2-1", BFS) > optimal_cost(get_level("2-1"))  # BFS n'est plus optimal avec des coûts
    assert cost("1-2", DFS) > optimal_cost(get_level("1-2"))
    assert cost("1-2", BFS) == optimal_cost(get_level("1-2"))  # mais l'est à coûts égaux
    assert cost("1-3", GREEDY) > optimal_cost(get_level("1-3"))
    lv = get_level("3-1")
    assert run_attempt(lv, ASTAR).explored * 1.6 < run_attempt(lv, DIJKSTRA).explored
    for lid in ("2-3", "4-4"):
        lv = get_level(lid)
        assert run_attempt(lv, BFS).hazards > 0 and run_attempt(lv, DIJKSTRA).hazards == 0
    lv = get_level("4-2")
    assert order_cost(lv, lv.stops) > optimal_cost(lv)  # l'ordre de visite compte


def test_les_niveaux_a_energie_punissent_les_mauvais_choix():
    energy_levels = [lv for lv in all_levels() if lv.energy is not None]
    assert {lv.id for lv in energy_levels} == {"1-4", "1-5", "2-5", "3-5", "4-3", "4-4", "4-5"}
    for lv in energy_levels:
        order = best_order(lv)
        bad = [a for a in lv.allowed if not run_attempt(lv, a).ok]
        assert bad, f"{lv.id} : personne ne tombe en panne, l'énergie ne sert à rien"
        assert any(run_attempt(lv, a, order).ok for a in lv.allowed)  # et le niveau reste jouable


def test_les_etoiles_recompensent_la_comprehension_pas_la_vitesse_de_calcul():
    lv = get_level("3-1")
    astar, dijkstra = run_attempt(lv, ASTAR), run_attempt(lv, DIJKSTRA)
    assert astar.explored < dijkstra.explored
    assert score_attempt(lv, astar).stars == 3
    assert score_attempt(lv, dijkstra).stars == 2  # même chemin, mais l'efficacité n'est pas comprise


def test_les_quatre_paliers_sur_un_meme_niveau():
    lv = get_level("1-2")
    assert stars(lv, DFS) == 1  # arrivé, long détour : rien compris
    assert stars(lv, BFS, Context(frozenset({BFS}), 0)) == 2  # bonne base, mais n'a pas comparé
    assert stars(lv, BFS, Context(frozenset({BFS, DFS}), 0)) == 3
    assert stars(lv, BFS, Context(frozenset({BFS, DFS}), 1)) == 2  # une erreur aux questions : 3e étoile perdue
    assert stars(lv, BFS, Context(frozenset({BFS, DFS}), 2)) == 1  # deux erreurs : la base n'est pas acquise
    # 0 étoile : il faut échouer (panne d'énergie)
    lv = get_level("1-4")
    assert stars(lv, DFS) == 0 and stars(lv, BFS) >= 2


def test_une_reussite_par_chance_ne_donne_pas_trois_etoiles():
    lv = get_level("4-3")  # ici le glouton tombe sur le chemin optimal, par hasard
    assert run_attempt(lv, GREEDY).cost == optimal_cost(lv)
    assert stars(lv, GREEDY, order=best_order(lv)) <= 2
    assert stars(lv, ASTAR, order=best_order(lv)) == 3


def test_les_questions_prealables_comptent():
    lv = get_level("1-1")
    attempt = run_attempt(lv, BFS)
    assert score_attempt(lv, attempt, Context(frozenset(), 0)).stars == 3
    assert score_attempt(lv, attempt, Context(frozenset(), 1)).stars == 2
    assert score_attempt(lv, attempt, Context(frozenset(), 5)).stars == 1


@pytest.mark.parametrize("lv", [lv for lv in all_levels() if lv.kind == MISSION], ids=lambda lv: lv.id)
def test_barème_de_chaque_mission(lv):
    assert lv.tier(3), "pas de palier 3 : impossible de distinguer comprendre de réussir"
    assert lv.id == "1-1" or lv.tier(2)
    ctx, order = perfect_ctx(lv), best_order(lv)
    best = max(stars(lv, a, ctx, order) for a in lv.allowed)
    assert best == 3, f"{lv.id} : 3 étoiles inaccessibles"
    if len(lv.allowed) > 1:  # il existe un mauvais choix qui ne donne PAS le maximum
        assert min(stars(lv, a, ctx, order) for a in lv.allowed) < 3
    for c in lv.rubric:
        assert c.text and c.tier in (2, 3)


def test_les_bosses_reevaluent_le_monde():
    for lv in all_levels():
        if lv.boss:
            assert lv.pretest, lv.id  # le boss pose des questions sur le monde
            assert lv.kind == MISSION and lv.tier(3)
    final = get_level("4-5")
    assert len(final.pretest) == 4 and len(final.stops) == 3 and final.energy is not None
    assert set(final.allowed) == set(levels.ALL5)
    assert final.map.count("hazard") and final.map.count("mud")  # tout ce qu'on a appris est présent


def test_les_questions_prealables_sont_valides_et_variees():
    seen = set()
    for lv in all_levels():
        for q in lv.pretest:
            assert len(q.options) == 3 and 0 <= q.correct < 3
            assert all(why for _text, why in q.options)
            assert q.options[q.correct][1].startswith("Exact")  # la bonne réponse est confirmée, les autres expliquées
            seen.add(q.correct)
    assert seen == {0, 1, 2}  # la bonne réponse n'est pas toujours au même endroit


def test_les_noms_des_niveaux_sont_directs():
    names = [get_level(f"1-{i}").title for i in range(1, 4)]
    assert names == ["BFS", "DFS", "Glouton"]
    assert get_level("3-1").title == "A*"
    assert [lv.boss for lv in all_levels() if lv.boss] == [
        "Le Gardien du Labyrinthe", "La Reine du Marais", "Le Sphinx des Cimes", "L'Architecte"]


def test_pas_de_lecon_redondante_entre_mondes():
    """Chaque niveau a une leçon et un texte propres (pas deux niveaux qui disent la même chose)."""
    lessons = [lv.lesson for lv in all_levels()]
    assert len(set(lessons)) == len(lessons)
    maps = [(lv.map.rows, lv.map.cols, tuple(map(tuple, lv.map.tiles))) for lv in all_levels()]
    assert len(set(maps)) == len(maps)


# --------------------------------------------------------------------------- #
# Carte du jour
# --------------------------------------------------------------------------- #
def test_carte_du_jour_deterministe_et_variee():
    from datetime import date, timedelta
    from algovis.game.daily import daily_level

    d = date(2026, 12, 19)
    a, b = daily_level(d), daily_level(d)
    assert a is b and a.id == "daily-2026-12-19" and a.daily == "2026-12-19" and a.world == 0 and a.tag == "COLIS DU JOUR"
    from algovis.game import daily as daily_mod
    daily_mod._CACHE.clear()
    again = daily_level(d)
    assert again.map.tiles == a.map.tiles and again.map.stops == a.map.stops and again.energy == a.energy
    days = [daily_level(d + timedelta(days=i)) for i in range(30)]
    assert len({lv.title for lv in days}) >= 4  # plusieurs obstacles du jour
    assert len({tuple(map(tuple, lv.map.tiles)) for lv in days}) == 30


def test_carte_du_jour_valide_sur_trois_mois():
    from datetime import date, timedelta
    from algovis.game.daily import daily_level

    d = date(2026, 12, 19)
    for i in range(90):
        lv = daily_level(d + timedelta(days=i))
        assert optimal_cost(lv) is not None and lv.map.has_variable_costs
        if lv.energy is not None:
            assert lv.energy >= optimal_cost(lv)
        stars = {a: score_attempt(lv, run_attempt(lv, a, optimal_plan(lv)[1])).stars for a in lv.allowed}
        assert max(stars.values()) == 3, (lv.id, stars)
        assert stars[BFS] < 3 and stars[GREEDY] < 3, (lv.id, stars)  # le choix de l'algorithme compte
        assert len(lv.stops) <= 2


def test_une_fausse_date_est_refusee():
    from algovis.ui.adventure.play import resolve_level

    with pytest.raises(ValueError):
        resolve_level("daily-pas-une-date")
