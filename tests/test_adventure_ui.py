"""Interface du mode Aventure, en mode « offscreen »."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from algovis.game.levels import all_levels, get_level  # noqa: E402
from algovis.game.progress import Progress  # noqa: E402
from algovis.game.rules import optimal_plan  # noqa: E402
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


def play(win, level_id, algo=None, order=None):
    adv = win.adventure
    adv.open_level(level_id)
    screen = adv.play
    if algo:
        screen.algo_box.setCurrentText(algo)
    if order is not None:
        screen.board.order = list(order)
        screen._refresh_order()
    screen.launch()
    screen.step_search(10**7)
    screen.step_run(10**6)
    return screen


def test_le_laboratoire_et_l_aventure_sont_separes(win):
    assert win.modes.currentWidget() is win.adventure
    win.set_mode(0)
    assert win.modes.currentWidget() is win.tabs
    assert win.tabs.count() == 2  # le laboratoire est intact


def test_la_carte_montre_les_quatre_mondes_et_verrouille(win):
    hub = win.adventure.hub
    assert len(hub.world_cards) == 4
    assert [c.enabled_card for c in hub.world_cards] == [True, False, False, False]
    assert [c.enabled_card for c in hub.level_cards] == [True, False, False, False, False]
    win.adventure.open_level("1-3")  # verrouillé : sans effet
    assert win.adventure.currentWidget() is win.adventure.scroll


def test_mission_complete_victoire_etoiles_et_sauvegarde(win):
    screen = play(win, "1-1")
    assert screen.phase == "done" and screen.result.ok and screen.result.stars == 3
    assert screen.overlay.isVisible() and screen.overlay.btn_next.isVisible()
    assert win.adventure.progress.stars("1-1") == 3
    assert Progress(win.adventure.progress.path).stars("1-1") == 3  # vraiment écrit sur disque
    win.adventure.show_map()
    assert win.adventure.hub.level_cards[1].enabled_card  # niveau 1-2 débloqué


def test_mauvais_algorithme_moins_d_etoiles(win):
    win.adventure.progress.register("1-1", 3, 1000, [])
    screen = play(win, "1-2", "DFS (profondeur)")
    assert screen.result.stars < 3 and "DFS" in screen.overlay.details.text()


def test_panne_d_energie_affiche_un_echec(win):
    p = win.adventure.progress
    for lid in ("1-1", "1-2", "1-3"):
        p.register(lid, 3, 1000, [])
    screen = play(win, "1-4", "DFS (profondeur)")
    assert screen.phase == "done" and not screen.result.ok
    assert "ÉCHOUÉE" in screen.overlay.kicker.text()
    assert not screen.overlay.btn_next.isVisible()
    assert screen.courier.status == "stranded"
    assert p.stars("1-4") == 0


def test_ordre_des_etapes_choisi_au_clic(win):
    p = win.adventure.progress
    for lv in all_levels():
        if lv.id < "4-3":
            p.register(lv.id, 3, 1000, [])
    adv = win.adventure
    adv.open_level("4-3")
    screen = adv.play
    lv = get_level("4-3")
    assert not screen.btn_run.isEnabled()  # ordre incomplet
    screen.launch()
    assert screen.phase == "idle"  # refuse de partir sans ordre
    for cell in lv.stops:
        screen._on_cell(cell)
    assert screen.board.order == list(lv.stops) and screen.btn_run.isEnabled()
    screen._on_cell(lv.stops[1])  # re-cliquer retire cette étape et les suivantes
    assert screen.board.order == [lv.stops[0]]
    screen._on_cell((0, 0))  # une case ordinaire ne fait rien
    assert screen.board.order == [lv.stops[0]]


def test_le_meilleur_ordre_donne_trois_etoiles(win):
    p = win.adventure.progress
    for lv in all_levels():
        if lv.id < "4-3":
            p.register(lv.id, 3, 1000, [])
    lv = get_level("4-3")
    screen = play(win, "4-3", "A*", optimal_plan(lv)[1])
    assert screen.result.stars == 3
    worst = play(win, "4-3", "A*", lv.stops)
    assert worst.result.stars < 3
    assert "ordre" in worst.overlay.details.text().lower()


def test_la_vitesse_change_la_progression_de_la_recherche(win):
    screen = win.adventure.play
    win.adventure.open_level("1-1")
    screen.launch()
    screen.speed.set_value(1)
    QTest.qWait(250)
    slow = screen.runner.explored
    screen.speed.set_value(100)
    QTest.qWait(250)
    fast = screen.runner.explored - slow
    assert fast > 20 * max(slow, 1) or screen.phase != "search"


def test_reinitialiser_repart_de_zero(win):
    screen = win.adventure.play
    win.adventure.open_level("1-1")
    screen.launch()
    screen.step_search(40)
    screen.restart()
    assert screen.phase == "idle" and not screen.board.visited and screen.runner is None


def test_quiz_choix_erreurs_puis_victoire(win):
    p = win.adventure.progress
    for lid in ("1-1", "1-2", "1-3", "1-4"):
        p.register(lid, 3, 1000, [])
    adv = win.adventure
    adv.open_level("1-5")
    screen = adv.play
    q = screen.question
    wrong = [i for i, o in enumerate(q.options) if not o.correct]
    right = next(i for i, o in enumerate(q.options) if o.correct)
    screen.answer(wrong[0])
    assert screen.mistakes == 1 and not screen.btn_finish.isVisible()
    assert q.options[wrong[0]].explanation[:20] in screen.lbl_feedback.text()
    screen.answer(right)
    assert screen.btn_finish.isVisible()
    screen.answer(wrong[1])  # figé une fois la bonne réponse donnée
    assert screen.mistakes == 1
    screen._finish_quiz()
    assert p.stars("1-5") == 2 and screen.overlay.isVisible()


def test_quiz_sans_faute_trois_etoiles(win):
    p = win.adventure.progress
    for lid in ("1-1", "1-2", "1-3", "1-4"):
        p.register(lid, 3, 1000, [])
    screen = win.adventure.play
    win.adventure.open_level("1-5")
    screen.answer(next(i for i, o in enumerate(screen.question.options) if o.correct))
    screen._finish_quiz()
    assert p.stars("1-5") == 3


def test_prediction_affiche_trois_chemins(win):
    p = win.adventure.progress
    for lv in all_levels():
        if lv.id < "2-4":
            p.register(lv.id, 3, 1000, [])
    screen = win.adventure.play
    win.adventure.open_level("2-4")
    assert len(screen.board.overlays) == 3 and len(screen.choice_buttons) == 3
    good = next(i for i, c in enumerate(screen.question.candidates) if c.algo == screen.question.target)
    screen.answer(good)
    assert "Dijkstra" in screen.lbl_feedback.text()


def test_passer_au_laboratoire_arrete_la_mission_et_remet_la_tonalite(win):
    screen = win.adventure.play
    win.adventure.open_level("1-1")
    screen.launch()
    assert screen.timer.isActive()
    win.set_mode(0)
    assert not screen.timer.isActive() and screen.phase == "idle"
    assert win.sound.composer.key == 0


def test_chaque_niveau_s_ouvre_sans_erreur(win):
    p = win.adventure.progress
    for lv in all_levels():
        p.register(lv.id, 3, 100, [])
    for lv in all_levels():
        win.adventure.open_level(lv.id)
        assert win.adventure.play.level.id == lv.id
        win.adventure.play.grab()  # force un dessin complet
        win.adventure.show_map()


def test_le_nouveau_monde_est_annonce(win):
    p = win.adventure.progress
    for lid in ("1-1", "1-2", "1-3", "1-4", "1-5"):
        p.register(lid, 3, 1000, [])
    p.register("2-1", 1, 100, [])
    # 15 étoiles (monde 1) + 1 (2-1) : jouer 2-2 en rapporte au moins 2 de plus -> seuil de 18 franchi
    screen = play(win, "2-2", "Dijkstra")
    assert screen.result.ok
    assert p.world_unlocked(3)
    assert "Monde 3 débloqué" in screen.overlay.details.text()
