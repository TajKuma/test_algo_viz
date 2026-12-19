"""Interface du mode Aventure, en mode « offscreen »."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from algovis.animation import run_duration, search_duration  # noqa: E402
from algovis.game.levels import ASTAR, BFS, DFS, DIJKSTRA, GREEDY, all_levels, get_level  # noqa: E402
from algovis.game.progress import Progress  # noqa: E402
from algovis.game.rules import optimal_plan, run_attempt  # noqa: E402
from algovis.ui.adventure.style import ADVENTURE_QSS  # noqa: E402
from algovis.ui.main_window import MainWindow  # noqa: E402
from algovis.ui.theme import STYLESHEET  # noqa: E402


@pytest.fixture(scope="module")
def app():
    application = QApplication.instance() or QApplication([])
    application.setStyleSheet(STYLESHEET + ADVENTURE_QSS)
    return application


@pytest.fixture()
def win(app, tmp_path):
    w = MainWindow(progress=Progress(tmp_path / "save.json"))
    w.resize(1280, 860)
    w.show()
    w.set_mode(1)
    yield w
    w.close()


def unlock_before(win, level_id, stars=3):
    """Débloque la campagne jusqu'à ``level_id`` (exclu) en validant les niveaux précédents."""
    for lv in all_levels():
        if lv.id == level_id:
            break
        win.adventure.progress.register(lv.id, stars, 1000)


def pass_pretest(screen, mistakes=0):
    """Répond aux questions préalables ; ``mistakes`` mauvaises réponses au total avant les bonnes."""
    lv = screen.level
    while not screen.pretest_done:
        q = lv.pretest[screen.pretest_index]
        for wrong in [i for i in range(3) if i != q.correct][:mistakes]:
            screen.answer(wrong)
        mistakes = max(0, mistakes - 2)
        screen.answer(q.correct)
        screen._on_continue()


def play(win, level_id, algo=None, order=None, mistakes=0):
    adv = win.adventure
    adv.open_level(level_id)
    screen = adv.play
    pass_pretest(screen, mistakes)
    if algo:
        screen.algo_box.setCurrentText(algo)
    if order is not None:
        screen.board.order = list(order)
        screen._refresh_order()
    screen.launch()
    screen.step_search(10**7)
    screen.step_run(10**6)
    return screen


def spy_jingles(win):
    calls = []
    win.sound.jingle = calls.append
    return calls


# --------------------------------------------------------------------------- navigation
def test_le_laboratoire_et_l_aventure_sont_separes(win):
    assert win.modes.currentWidget() is win.adventure
    win.set_mode(0)
    assert win.modes.currentWidget() is win.tabs and win.tabs.count() == 2


def test_la_carte_montre_les_quatre_mondes_et_verrouille(win):
    hub = win.adventure.hub
    assert len(hub.world_cards) == 4
    assert [c.enabled_card for c in hub.world_cards] == [True, False, False, False]
    assert [c.enabled_card for c in hub.level_cards] == [True, False, False, False, False]
    win.adventure.open_level("1-3")
    assert win.adventure.currentWidget() is win.adventure.scroll


def test_le_profil_affiche_un_rang_nomme(win):
    hub = win.adventure.hub
    assert hub.lbl_level.text() == "Stagiaire livreur" and "RANG 1 / 8" in hub.lbl_rank.text()
    win.adventure.progress.register("1-1", 3, 1000)
    hub.refresh()
    assert "XP" in hub.lbl_xp.text() and "Livreur" in hub.lbl_xp.text()  # prochain rang visé


def test_les_boss_ont_une_carte_distincte(win):
    unlock_before(win, "1-5")
    hub = win.adventure.hub
    hub.refresh()
    boss_card = hub.level_cards[4]
    assert boss_card.level.boss and boss_card.enabled_card
    assert boss_card.level.tag == "MINI-BOSS"
    boss_card.grab()  # dessin sans erreur
    win.adventure.open_level("1-5")
    screen = win.adventure.play
    assert "MINI-BOSS" in screen.lbl_kicker.text() and screen.lbl_title.text().startswith("♛")


def test_les_mondes_se_debloquent_en_battant_le_boss(win):
    unlock_before(win, "1-5")
    screen = play(win, "1-5", BFS)
    assert screen.result.stars >= 1 and "BOSS VAINCU" in screen.overlay.kicker.text()
    assert "Monde 2 débloqué" in screen.overlay.details.text()
    assert win.adventure.progress.world_unlocked(2)
    assert any(c.enabled_card for c in win.adventure.hub.world_cards[1:2])


# --------------------------------------------------------------------------- questions préalables
def test_les_questions_prealables_passent_avant_la_mission(win):
    win.adventure.open_level("1-1")
    screen = win.adventure.play
    assert screen.phase == "pretest" and not screen.btn_run.isEnabled()
    screen.launch()
    assert screen.phase == "pretest"  # impossible de partir sans répondre
    assert screen.controls.currentIndex() == 1
    q = screen.level.pretest[0]
    wrong = next(i for i in range(3) if i != q.correct)
    screen.answer(wrong)
    assert screen.pretest_mistakes == 1 and not screen.btn_finish.isVisible()
    assert q.options[wrong][1][:15] in screen.lbl_feedback.text()
    screen.answer(q.correct)
    assert screen.btn_finish.isVisible()
    screen._on_continue()
    assert screen.pretest_done and screen.phase == "idle" and screen.btn_run.isEnabled()
    assert screen.controls.currentIndex() == 0


def test_boss_plusieurs_questions_a_la_suite(win):
    unlock_before(win, "4-5")
    win.adventure.open_level("4-5")
    screen = win.adventure.play
    seen = []
    while not screen.pretest_done:
        seen.append(screen.lbl_prompt.text())
        pass_one = screen.level.pretest[screen.pretest_index].correct
        screen.answer(pass_one)
        screen._on_continue()
    assert len(seen) == 4 and "question 1/4" in seen[0] and "question 4/4" in seen[3]


def test_reinitialiser_ne_refait_pas_les_questions(win):
    win.adventure.open_level("1-1")
    screen = win.adventure.play
    pass_pretest(screen, mistakes=1)
    screen.restart()
    assert screen.pretest_done and screen.phase == "idle" and screen.pretest_mistakes == 1
    win.adventure.show_map()
    win.adventure.open_level("1-1")  # on quitte puis on revient : nouvelles questions
    assert not screen.pretest_done and screen.pretest_mistakes == 0


# --------------------------------------------------------------------------- étoiles
def test_mission_tutoriel_sans_faute_trois_etoiles_et_sauvegarde(win):
    screen = play(win, "1-1")
    assert screen.phase == "done" and screen.result.stars == 3
    assert screen.overlay.isVisible() and screen.overlay.btn_next.isVisible()
    assert win.adventure.progress.stars("1-1") == 3
    assert Progress(win.adventure.progress.path).stars("1-1") == 3
    win.adventure.show_map()
    assert win.adventure.hub.level_cards[1].enabled_card


def test_les_erreurs_aux_questions_coutent_des_etoiles(win):
    assert play(win, "1-1", mistakes=1).result.stars == 2
    assert play(win, "1-1", mistakes=2).result.stars == 1


def test_mauvais_algorithme_une_etoile_et_explication(win):
    unlock_before(win, "1-2")
    screen = play(win, "1-2", DFS)
    assert screen.result.stars == 1 and "DFS" in screen.overlay.details.text()
    assert "✗" in screen.overlay.details.text() and "Pour l'étoile suivante" in screen.overlay.details.text()
    assert "Arrivé, mais la leçon" in screen.overlay.title.text()


def test_comparer_deux_algorithmes_debloque_la_troisieme_etoile(win):
    unlock_before(win, "1-2")
    win.adventure.open_level("1-2")
    screen = win.adventure.play
    pass_pretest(screen)
    screen.algo_box.setCurrentText(BFS)
    screen.launch()
    screen.step_search(10**7)
    screen.step_run(10**6)
    assert screen.result.stars == 2  # BFS seul : bonne base, mais pas comparé
    screen.restart()
    screen.algo_box.setCurrentText(DFS)
    screen.launch()
    screen.step_search(10**7)
    screen.step_run(10**6)
    screen.restart()
    screen.algo_box.setCurrentText(BFS)
    screen.launch()
    screen.step_search(10**7)
    screen.step_run(10**6)
    assert screen.result.stars == 3  # la comparaison est mémorisée même après « Réinitialiser »
    assert win.adventure.progress.stars("1-2") == 3


def test_panne_d_energie_zero_etoile(win):
    unlock_before(win, "1-4")
    screen = play(win, "1-4", DFS)
    assert screen.phase == "done" and screen.result.stars == 0
    assert "ÉCHOUÉE" in screen.overlay.kicker.text() and not screen.overlay.btn_next.isVisible()
    assert screen.courier.status == "stranded" and screen.board.runner_state == "stranded"
    assert win.adventure.progress.stars("1-4") == 0


def test_l_efficacite_donne_la_derniere_etoile(win):
    unlock_before(win, "3-1")
    assert play(win, "3-1", DIJKSTRA).result.stars == 2
    assert play(win, "3-1", ASTAR).result.stars == 3


def test_ordre_des_etapes_choisi_au_clic(win):
    unlock_before(win, "4-2")
    win.adventure.open_level("4-2")
    screen = win.adventure.play
    lv = get_level("4-2")
    assert not screen.btn_run.isEnabled()
    screen.launch()
    assert screen.phase == "idle"
    for cell in lv.stops:
        screen._on_cell(cell)
    assert screen.board.order == list(lv.stops) and screen.btn_run.isEnabled()
    screen._on_cell(lv.stops[1])
    assert screen.board.order == [lv.stops[0]]
    screen._on_cell((0, 0))
    assert screen.board.order == [lv.stops[0]]


def test_le_meilleur_ordre_donne_trois_etoiles(win):
    unlock_before(win, "4-2")
    lv = get_level("4-2")
    assert play(win, "4-2", ASTAR, optimal_plan(lv)[1]).result.stars == 3
    worst = play(win, "4-2", ASTAR, lv.stops)
    assert worst.result.stars < 3 and "ordre" in worst.overlay.details.text().lower()


# --------------------------------------------------------------------------- jingles
def test_un_jingle_different_pour_chaque_resultat(win):
    unlock_before(win, "1-4")
    calls = spy_jingles(win)
    play(win, "1-4", DFS)  # 0 étoile
    assert calls[-1] == "fail"
    win.adventure.show_map()
    unlock_before(win, "1-2")
    for algo, expected, comparer in ((DFS, "win1", False), (BFS, "win2", False)):
        screen = play(win, "1-2", algo)
        assert screen.result.stars == int(expected[-1]) and expected in calls
    screen = play(win, "1-1")  # 3 étoiles
    assert calls[-1] == "win3" or "win3" in calls
    assert len({"win1", "win2", "win3", "fail"} & set(calls)) == 4


def test_quiz_jingle_selon_les_etoiles(win):
    unlock_before(win, "2-4")
    calls = spy_jingles(win)
    screen = win.adventure.play
    win.adventure.open_level("2-4")
    good = next(i for i, o in enumerate(screen.question.options) if o.correct)
    bad = next(i for i, o in enumerate(screen.question.options) if not o.correct)
    screen.answer(bad)
    screen.answer(good)
    screen._finish_quiz()
    assert "win2" in calls and screen.result is None
    assert win.adventure.progress.stars("2-4") == 2


# --------------------------------------------------------------------------- allure imposée
def test_aucun_reglage_de_vitesse_dans_l_aventure(win):
    screen = win.adventure.play
    assert not hasattr(screen, "speed")
    from algovis.ui.widgets import SpeedControl
    assert not screen.findChildren(SpeedControl)
    assert win.sorting_tab.findChildren(SpeedControl)  # le laboratoire garde son curseur


def simulate_durations(screen, fps=60):
    dt, search, run = 1 / fps, 0.0, 0.0
    while screen.phase == "search" and search < 30:
        screen.step_search(screen.pacer.feed(dt, screen.search_rate))
        search += dt
    while screen.phase == "run" and run < 30:
        screen.step_run(dt * screen.run_scale)
        run += dt
    return search, run


@pytest.mark.parametrize("level_id", [lv.id for lv in all_levels() if lv.kind == "mission"])
def test_chaque_niveau_dure_entre_6_et_10_secondes(win, level_id):
    unlock_before(win, level_id)
    lv = get_level(level_id)
    win.adventure.open_level(level_id)
    screen = win.adventure.play
    pass_pretest(screen)
    order = optimal_plan(lv)[1] if lv.stops else None
    for algo in lv.allowed:
        screen.restart()
        screen.algo_box.setCurrentText(algo)
        if order is not None:
            screen.board.order = list(order)
            screen._refresh_order()
        plan = run_attempt(lv, algo, order)
        screen.launch()
        search, run = simulate_durations(screen)
        events = plan.explored + sum(len(leg) for leg in plan.legs)
        assert search == pytest.approx(search_duration(events), abs=0.15)
        if plan.ok:  # le trajet complet : sa durée suit la longueur du chemin
            assert run == pytest.approx(run_duration(plan.cost), abs=0.15)
            assert 6.0 - 0.2 <= search + run <= 10.0 + 0.2, (level_id, algo, search, run)


def test_la_duree_est_la_meme_quelle_que_soit_la_machine(win):
    """30 ou 144 images par seconde : même durée (le niveau a son tempo, pas la machine)."""
    unlock_before(win, "3-1")
    win.adventure.open_level("3-1")
    screen = win.adventure.play
    durations = []
    for fps in (30, 144):
        screen.restart()
        screen.algo_box.setCurrentText(ASTAR)
        screen.launch()
        durations.append(sum(simulate_durations(screen, fps)))
    assert durations[0] == pytest.approx(durations[1], abs=0.2)


def test_la_recherche_avance_vraiment_au_rythme_du_niveau(win):
    """Avec le vrai timer : après 0,5 s, la recherche en est à ~ search_rate * 0,5 opérations."""
    unlock_before(win, "3-1")
    win.adventure.open_level("3-1")
    screen = win.adventure.play
    screen.algo_box.setCurrentText(DIJKSTRA)
    screen.launch()
    QTest.qWait(500)
    done = screen.runner.explored
    screen.stop()
    expected = screen.search_rate * 0.5
    assert 0.4 * expected < done < 1.3 * expected


def test_les_durees_sont_bornees():
    assert search_duration(1) == 2.0 and search_duration(10**6) == 3.5
    assert run_duration(1) == 4.0 and run_duration(10**6) == 6.5
    assert run_duration(50) == pytest.approx(5.0)  # un trajet plus long dure plus longtemps
    assert search_duration(10**6) + run_duration(10**6) <= 10.0


# --------------------------------------------------------------------------- mascotte
def test_la_mascotte_se_dessine_dans_chaque_etat(win):
    win.adventure.open_level("1-1")
    screen = win.adventure.play
    board = screen.board
    for state in ("run", "arrived", "stranded"):
        for direction in (1.0, -1.0):
            board.runner, board.runner_state, board.runner_dir = (6.0, 5.5), state, direction
            assert not board.grab().isNull()


def test_la_mascotte_regarde_dans_le_sens_de_la_marche(win):
    unlock_before(win, "1-2")
    screen = play(win, "1-2", BFS)
    assert screen.board.runner_state == "arrived"
    assert screen.board.runner_dir in (1.0, -1.0)
    win.adventure.open_level("1-1")
    pass_pretest(win.adventure.play)
    s = win.adventure.play
    s.launch()
    s.step_search(10**7)
    assert s.phase == "run"
    s.step_run(1.5)
    assert s.board.runner_dir == 1.0  # A est à gauche de B : le robot avance vers la droite


# --------------------------------------------------------------------------- quiz et divers
def test_quiz_choix_erreurs_puis_victoire(win):
    unlock_before(win, "2-4")
    win.adventure.open_level("2-4")
    screen = win.adventure.play
    q = screen.question
    wrong = [i for i, o in enumerate(q.options) if not o.correct]
    right = next(i for i, o in enumerate(q.options) if o.correct)
    screen.answer(wrong[0])
    assert screen.mistakes == 1 and not screen.btn_finish.isVisible()
    screen.answer(right)
    assert screen.btn_finish.isVisible()
    screen.answer(wrong[1])
    assert screen.mistakes == 1
    screen._finish_quiz()
    assert win.adventure.progress.stars("2-4") == 2 and screen.overlay.isVisible()


def test_quiz_sans_faute_trois_etoiles(win):
    unlock_before(win, "2-4")
    screen = win.adventure.play
    win.adventure.open_level("2-4")
    screen.answer(next(i for i, o in enumerate(screen.question.options) if o.correct))
    screen._finish_quiz()
    assert win.adventure.progress.stars("2-4") == 3


def test_prediction_affiche_trois_chemins(win):
    unlock_before(win, "2-2")
    screen = win.adventure.play
    win.adventure.open_level("2-2")
    assert len(screen.board.overlays) == 3 and len(screen.choice_buttons) == 3
    good = next(i for i, c in enumerate(screen.question.candidates) if c.algo == screen.question.target)
    screen.answer(good)
    assert "Dijkstra" in screen.lbl_feedback.text()


def test_les_objectifs_affichent_les_trois_paliers(win):
    unlock_before(win, "3-1")
    win.adventure.open_level("3-1")
    goals = win.adventure.play.lbl_goals.text()
    assert "★★★" in goals and "Explorer au plus" in goals and "Une panne" in goals


def test_passer_au_laboratoire_arrete_la_mission_et_remet_la_tonalite(win):
    win.adventure.open_level("1-1")
    screen = win.adventure.play
    pass_pretest(screen)
    screen.launch()
    assert screen.timer.isActive()
    win.set_mode(0)
    assert not screen.timer.isActive() and screen.phase == "idle"
    assert win.sound.composer.key == 0 and win.sound.composer.seed == 7


def test_chaque_niveau_a_sa_propre_musique(win):
    seeds = set()
    for lv in all_levels():
        unlock_before(win, lv.id)
        win.adventure.open_level(lv.id)
        seeds.add(win.sound.composer.seed)
        assert win.sound.composer.key in (0, 3, 5, -2)
    assert len(seeds) == len(all_levels())


def test_chaque_niveau_s_ouvre_sans_erreur(win):
    for lv in all_levels():
        win.adventure.progress.register(lv.id, 3, 100)
    for lv in all_levels():
        win.adventure.open_level(lv.id)
        assert win.adventure.play.level.id == lv.id
        win.adventure.play.grab()
        win.adventure.show_map()
