"""Génère les captures d'écran du README (mode offscreen) : python scripts/make_screenshots.py"""

import os
import random
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from algovis.ui.main_window import MainWindow  # noqa: E402
from algovis.ui.theme import STYLESHEET  # noqa: E402


def main() -> None:
    random.seed(4)
    app = QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)
    window = MainWindow()
    window.show()
    out = ROOT / "docs"
    out.mkdir(exist_ok=True)

    # Tri : un tableau mélangé, deux algorithmes pour remplir le classement, puis un tri en cours.
    sorting = window.sorting_tab
    for name in ("Tri à bulles", "Tri fusion"):
        sorting.algo_box.setCurrentText(name)
        sorting.restore()
        sorting.advance(10**7)
        sorting.sweep_timer.stop()
    sorting.algo_box.setCurrentText("Tri rapide")
    sorting.restore()
    sorting.advance(260)
    app.processEvents()
    window.grab().save(str(out / "sorting.png"))

    # Pathfinding : labyrinthe avec boue, comparaison A* / BFS, coureur en pleine course.
    window.tabs.setCurrentIndex(1)
    path = window.pathfinding_tab
    path.make_maze()
    path.make_mud()
    for name in ("BFS (largeur)", "A*"):
        path.algo_box.setCurrentText(name)
        path.run_instant()
    path.start_walk()
    path._walk_advance(70)
    app.processEvents()
    window.grab().save(str(out / "pathfinding.png"))
    print("Captures écrites dans", out)


if __name__ == "__main__":
    main()
