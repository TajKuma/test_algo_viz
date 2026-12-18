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
    window.resize(1200, 800)
    window.show()
    out = ROOT / "docs"
    out.mkdir(exist_ok=True)

    sorting = window.sorting_tab
    sorting.algo_box.setCurrentText("Tri rapide")
    sorting.advance(260)
    app.processEvents()
    window.grab().save(str(out / "sorting.png"))

    window.tabs.setCurrentIndex(1)
    path = window.pathfinding_tab
    path.algo_box.setCurrentText("A*")
    path.make_maze()
    path.make_mud()
    path.run_instant()
    app.processEvents()
    window.grab().save(str(out / "pathfinding.png"))
    print("Captures écrites dans", out)


if __name__ == "__main__":
    main()
