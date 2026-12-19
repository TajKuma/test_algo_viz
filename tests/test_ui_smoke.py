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
from algovis.animation import RATE_MAX, RATE_MIN, SPEED_DEFAULT, SPEED_MAX, SPEED_MIN  # noqa: E402
from tests.test_sound import SpyEngine  # noqa: E402


@pytest.fixture()
def spy_window(app):
    spy = SpyEngine()
    win = MainWindow(sound=spy)
    win.show()
    yield win, spy
    win.close()


def test_curseur_de_vitesse(window):
    control = window.sorting_tab.speed_control
    assert (control.slider.minimum(), control.slider.maximum()) == (SPEED_MIN, SPEED_MAX)
    seen = []
    control.changed.connect(seen.append)
    control.set_value(100)
    assert control.value == 100 and seen == [100]
    assert control.rate == pytest.approx(RATE_MAX)
    assert "k op/s" in control.label.text()  # l'affichage suit le curseur
    control.set_value(1)
    assert control.rate == pytest.approx(RATE_MIN)
    with pytest.raises(ValueError):
        control.set_value(101)
    control.set_value(SPEED_DEFAULT)


def test_les_deux_onglets_ont_la_meme_echelle(window):
    a, b = window.sorting_tab.speed_control, window.pathfinding_tab.speed_control
    for level in (1, 30, 55, 100):
        a.set_value(level)
        b.set_value(level)
        assert a.rate == b.rate
    a.set_value(SPEED_DEFAULT)
    b.set_value(SPEED_DEFAULT)


def test_la_vitesse_regle_le_nombre_d_operations_par_tick(window):
    """Banc d'essai réel : on laisse tourner le vrai QTimer et on compte les opérations."""
    tab = window.sorting_tab
    counts = {}
    for level in (SPEED_MIN, SPEED_MAX):
        tab.restore()
        tab.speed_control.set_value(level)
        tab.toggle()
        QTest.qWait(250)
        tab.pause()
        counts[level] = tab._comparisons + tab._swaps
    tab.speed_control.set_value(SPEED_DEFAULT)
    assert counts[SPEED_MAX] > 200 * max(counts[SPEED_MIN], 1)


def test_le_changement_de_vitesse_s_applique_en_cours_d_execution(window):
    tab = window.sorting_tab
    tab.restore()
    tab.speed_control.set_value(SPEED_MIN)
    tab.toggle()
    QTest.qWait(120)
    slow = tab._comparisons + tab._swaps
    tab.speed_control.set_value(SPEED_MAX)  # sans relancer
    QTest.qWait(120)
    tab.pause()
    fast = tab._comparisons + tab._swaps - slow
    tab.speed_control.set_value(SPEED_DEFAULT)
    assert fast > 20 * max(slow, 1)


def test_le_pas_a_pas_ignore_la_vitesse(window):
    for tab in (window.sorting_tab, window.pathfinding_tab):
        for level in (SPEED_MIN, SPEED_MAX):
            tab.speed_control.set_value(level)
            tab.reset_search() if hasattr(tab, "reset_search") else tab.restore()
            tab.step_once()
            tab.step_once()
        tab.speed_control.set_value(SPEED_DEFAULT)
    sorting = window.sorting_tab
    sorting.restore()
    sorting.speed_control.set_value(SPEED_MAX)
    sorting.step_once()
    assert sorting._comparisons + sorting._swaps == 1  # exactement une opération, quelle que soit la vitesse
    sorting.speed_control.set_value(SPEED_DEFAULT)


def test_aucune_etape_perdue_a_haute_vitesse(window):
    """À ×max, l'exécution par paquets doit donner exactement le même tableau qu'étape par étape."""
    tab = window.sorting_tab
    tab.restore()
    tab.advance(10**7)
    batch_total = tab._comparisons + tab._swaps + tab._writes
    tab.restore()
    n = 0
    while not tab._finished:
        tab.advance(1)
        n += 1
        assert n < 10**6
    assert tab._comparisons + tab._swaps + tab._writes == batch_total
    assert tab.canvas.values == sorted(tab.canvas.values)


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
    assert tab.t_length.sub_text.startswith(f"coût {steps}")  # le coût est indiqué dans la tuile de longueur
    assert not hasattr(tab, "t_time")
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
    assert tab.walking and tab.canvas.walker is not None
    tab._walk_advance(10_000)
    assert not tab.walking and tab.canvas.walker is None


def test_plus_aucune_notion_de_temps_dans_le_pathfinding(window):
    """Le laboratoire parle de coût : pas de tuile de temps, pas de chronomètre, pas de « s » dans les stats."""
    tab = window.pathfinding_tab
    tab.clear_all()
    tab.run_instant()
    tab.start_walk()
    tab._walk_advance(4.0)
    assert not hasattr(tab, "_walk_time") and not hasattr(tab, "t_time")
    texts = [t.value_text + " " + t.sub_text for t in (tab.t_explored, tab.t_length, tab.t_efficiency)]
    assert not any(" s" in text.replace("cases", "").replace("pas", "") for text in texts), texts
    assert "coût" in tab.t_length.sub_text


def test_le_classement_pathfinding_parle_de_cout(window):
    tab = window.pathfinding_tab
    tab.clear_all()
    tab.run_instant()
    assert "coût" in tab.rank_label.text() and " s ·" not in tab.rank_label.text()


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
    spy.listen(1.0)
    assert spy.calls == []  # le mode « en direct » est silencieux
    tab.reset_search()
    tab.toggle()
    tab.advance(30)
    spy.listen(1.0)
    melody = [timbre for timbre, _ in spy.calls if timbre != "pad"]
    assert melody and set(melody) <= {"soft"}


def test_le_son_du_tri_suit_la_valeur_des_barres(spy_window):
    window, spy = spy_window
    tab = window.sorting_tab

    def mean_semitone(values):
        tab.canvas.values = list(values)
        tab._initial = list(values)
        tab.restore()
        spy.calls.clear()
        tab.advance(30)
        spy.listen(2.0)
        notes = [s for t, s in spy.calls if t in ("soft", "pluck")]
        return sum(notes) / len(notes)

    small = mean_semitone(range(1, 11))  # barres de valeur 1, 2... (graves)
    spy.composer.reset()
    large = mean_semitone(range(10, 0, -1))  # première comparaison : 10 et 9 (aiguës)
    assert large > small


def test_la_cadence_sonore_ne_depend_pas_de_la_vitesse(spy_window):
    window, spy = spy_window
    tab = window.sorting_tab
    counts = {}
    for ops in (3, 3000):
        spy.calls.clear()
        spy.composer.reset()
        tab.restore()
        for _ in range(20):  # 20 images d'animation
            tab.advance(ops)
        spy.listen(3.0)
        counts[ops] = len(spy.calls)
    assert counts[3000] <= 3 * max(counts[3], 1)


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
