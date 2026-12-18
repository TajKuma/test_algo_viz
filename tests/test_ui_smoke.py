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
