"""Tests de fumée de l'interface, en mode « offscreen » (aucune fenêtre affichée)."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QPointF, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from algovis.ui.main_window import MainWindow  # noqa: E402
from algovis.ui.theme import STYLESHEET  # noqa: E402


@pytest.fixture(scope="module")
def app():
    application = QApplication.instance() or QApplication([])
    application.setStyleSheet(STYLESHEET)
    return application


@pytest.fixture()
def window(app):
    win = MainWindow()
    win.show()
    yield win
    win.close()


def test_tri_complet_pour_chaque_algorithme(window):
    tab = window.sorting_tab
    for index in range(tab.algo_box.count()):
        tab.algo_box.setCurrentIndex(index)
        tab.advance(10**7)
        assert tab._finished
        assert tab.canvas.values == sorted(tab.canvas.values)
        tab.restore()


def test_pas_a_pas_et_pause(window):
    tab = window.sorting_tab
    tab.step_once()
    assert tab._comparisons == 1
    tab.toggle()
    assert tab._running
    tab.pause()
    assert not tab._running


def test_pathfinding_trouve_un_chemin(window):
    tab = window.pathfinding_tab
    tab.run_instant()
    assert tab.state == "done"
    assert tab.canvas.path[0] == tab.canvas.start
    assert tab.canvas.path[-1] == tab.canvas.goal


def test_labyrinthe_puis_changement_d_algorithme_en_direct(window):
    tab = window.pathfinding_tab
    tab.make_maze()
    tab.run_instant()
    first = len(tab.canvas.visited)
    tab.algo_box.setCurrentText("DFS (profondeur)")  # relance instantanée car état « done »
    assert tab.state == "done"
    assert len(tab.canvas.visited) != first or tab.canvas.path


def test_dessin_a_la_souris_met_a_jour_le_resultat(window):
    tab = window.pathfinding_tab
    tab.clear_all()
    tab.run_instant()
    canvas = tab.canvas
    size, ox, oy = canvas._layout_metrics()
    row, col = canvas.start[0], canvas.start[1] + 3  # une case sur la trajectoire directe
    point = QPointF(ox + (col + 0.5) * size, oy + (row + 0.5) * size).toPoint()
    QTest.mousePress(canvas, Qt.LeftButton, Qt.NoModifier, point)
    QTest.mouseRelease(canvas, Qt.LeftButton, Qt.NoModifier, point)
    assert (row, col) in tab.grid.walls
    assert tab.state == "done"
    assert (row, col) not in tab.canvas.path_set


def test_rendu_sans_erreur(window):
    for tab in (window.sorting_tab, window.pathfinding_tab):
        pixmap = tab.grab()
        assert not pixmap.isNull()


# --------------------------------------------------------------------------- #
# Vitesse, statistiques, coureur, classement, sons
# --------------------------------------------------------------------------- #
from algovis.algorithms.pathfinding import MUD_COST, path_cost  # noqa: E402
from algovis.ui.widgets import SpeedSelector  # noqa: E402
from tests.test_sound import SpyEngine  # noqa: E402


@pytest.fixture()
def spy_window(app):
    spy = SpyEngine()
    win = MainWindow(sound=spy)
    win.show()
    yield win, spy
    win.close()


def test_presets_de_vitesse(window):
    selector = window.sorting_tab.speed_selector
    assert selector.PRESETS == (0.5, 1.0, 2.0, 5.0, 10.0, 100.0)
    assert selector.value == 1.0
    seen = []
    selector.changed.connect(seen.append)
    selector.set_value(100.0)
    assert selector.value == 100.0 and seen == [100.0]
    with pytest.raises(ValueError):
        selector.set_value(3.0)


def test_un_seul_preset_actif_a_la_fois(app):
    selector = SpeedSelector()
    selector.set_value(5.0)
    checked = [v for v, b in selector._buttons.items() if b.isChecked()]
    assert checked == [5.0]


def test_la_vitesse_regle_le_nombre_d_operations_par_tick(window):
    tab = window.sorting_tab
    counts = {}
    for speed in (1.0, 100.0):
        tab.restore()
        tab.speed_selector.set_value(speed)
        tab._clock.restart()
        QTest.qWait(40)  # ~40 ms de temps réel
        tab.toggle()
        QTest.qWait(80)
        tab.pause()
        counts[speed] = tab._comparisons + tab._swaps
    assert counts[100.0] > 10 * max(counts[1.0], 1)


def test_tuiles_du_tri(window):
    tab = window.sorting_tab
    tab.advance(10**7)
    assert tab.t_placed.value_text == "100 %"
    assert "trié" in tab.t_placed.sub_text
    assert tab.t_compare.value_text.replace(" ", "").isdigit()
    assert "par élément" in tab.t_compare.sub_text


def test_classement_des_tris_sur_le_meme_tableau(window):
    tab = window.sorting_tab
    for name in ("Tri à bulles", "Tri rapide"):
        tab.algo_box.setCurrentText(name)
        tab.restore()
        tab.advance(10**7)
    assert set(tab._scores) == {"Tri à bulles", "Tri rapide"}
    assert tab._scores["Tri rapide"] < tab._scores["Tri à bulles"]
    assert tab.rank_label.text().index("Tri rapide") < tab.rank_label.text().index("Tri à bulles")
    tab.new_array()
    assert tab._scores == {}


def test_tuiles_du_pathfinding_sur_grille_vide(window):
    tab = window.pathfinding_tab
    tab.clear_all()
    tab.run_instant()
    start, goal = tab.canvas.start, tab.canvas.goal
    steps = abs(start[0] - goal[0]) + abs(start[1] - goal[1])
    assert tab.t_length.value_text == f"{steps} pas"
    assert tab.t_time.value_text == f"{steps},0 s"
    assert tab.t_efficiency.value_text == "100 %"


def test_efficacite_inferieure_a_100_quand_l_algo_ignore_la_boue(window):
    tab = window.pathfinding_tab
    tab.clear_all()
    # Bande de boue pleine hauteur, sauf la ligne 0 : Dijkstra fait le détour par le haut,
    # le BFS (qui ignore les coûts) va tout droit à travers la boue.
    for c in range(8, 38):
        for r in range(1, 25):
            tab.grid.weights[(r, c)] = MUD_COST
    tab.algo_box.setCurrentText("Dijkstra")
    tab.run_instant()
    assert tab.t_efficiency.value_text == "100 %"
    tab.algo_box.setCurrentText("BFS (largeur)")  # relance instantanée
    cost_bfs = path_cost(tab.grid, tab.canvas.path)
    assert cost_bfs > tab._optimal
    assert tab.t_efficiency.value_text != "100 %"


def test_le_coureur_est_ralenti_par_la_boue(window):
    tab = window.pathfinding_tab
    tab.clear_all()
    tab.grid.walls = {(r, c) for c in range(8) for r in (0, 2)}  # couloir horizontal sur la ligne 1
    tab.canvas.start, tab.canvas.goal = (1, 0), (1, 6)
    tab.grid.weights[(1, 3)] = MUD_COST
    tab.run_instant()
    assert path_cost(tab.grid, tab.canvas.path) == 5 + MUD_COST
    tab.start_walk()
    tab._walk_advance(3.0)  # 2 cases normales (2 s) puis 1 s sur les 5 de la boue
    assert tab._walk_idx == 2 and tab._walk_frac == pytest.approx(0.2)
    assert tab._walk_time == pytest.approx(3.0)
    assert tab.walking and tab.canvas.walker is not None
    tab._walk_advance(10_000)
    assert not tab.walking and tab.canvas.walker is None
    assert tab._walk_time == pytest.approx(5 + MUD_COST)
    assert tab.t_time.sub_text == "arrivé !"


def test_chrono_en_direct_pendant_la_course(window):
    tab = window.pathfinding_tab
    tab.clear_all()
    tab.run_instant()
    tab.start_walk()
    tab._walk_advance(4.0)
    assert tab.t_time.value_text == "4,0 s"
    assert tab.t_time.sub_text.startswith("sur ")


def test_modifier_la_grille_arrete_le_coureur_et_vide_le_classement(window):
    tab = window.pathfinding_tab
    tab.clear_all()
    tab.run_instant()
    tab.start_walk()
    assert tab.walk_timer.isActive()
    tab.make_mud()
    assert not tab.walking and not tab.walk_timer.isActive()
    assert tab._scores == {} and tab.canvas.walker is None


def test_classement_pathfinding(window):
    tab = window.pathfinding_tab
    tab.clear_all()
    tab.run_instant()
    for name in ("Dijkstra", "DFS (profondeur)"):
        tab.algo_box.setCurrentText(name)
    assert {"A*", "Dijkstra", "DFS (profondeur)"} <= set(tab._scores)
    text = tab.rank_label.text()
    assert text.index("A*") < text.index("DFS")


def test_le_son_suit_l_exploration(spy_window):
    window, spy = spy_window
    tab = window.pathfinding_tab
    tab.clear_all()
    tab.run_instant()
    assert spy.calls == []  # le mode « en direct » est silencieux
    tab.reset_search()
    tab.toggle()
    tab.advance(30)
    assert spy.calls and all(timbre == "soft" for timbre, _ in spy.calls)


def test_le_son_du_tri_suit_la_valeur_des_barres(spy_window):
    window, spy = spy_window
    tab = window.sorting_tab
    tab.canvas.values = list(range(1, 11))
    tab._initial = list(tab.canvas.values)
    tab.restore()
    tab.advance(1)  # première comparaison : barres de valeur 1 et 2 (graves)
    low = spy.calls[-1][1]
    tab.canvas.values = [10, 9, 8, 7, 6, 5, 4, 3, 2, 1]
    tab._gen = None
    tab.advance(1)  # barres de valeur 10 et 9 (aiguës)
    assert spy.calls[-1][1] > low


def test_arrivee_et_echec_declenchent_un_jingle(spy_window):
    window, spy = spy_window
    tab = window.pathfinding_tab
    played = []
    spy.jingle = played.append
    tab.clear_all()
    tab.reset_search()
    tab.toggle()
    tab.advance(10**6)  # trouve le chemin : le coureur démarre
    assert tab.walking
    tab._walk_advance(10_000)
    assert played == ["win"]
    tab.grid.walls |= {(tab.canvas.goal[0] + dr, tab.canvas.goal[1] + dc) for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))}
    tab.reset_search()
    tab.toggle()
    tab.advance(10**6)
    assert played == ["win", "fail"]
