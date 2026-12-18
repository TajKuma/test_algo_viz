"""Point d'entrée de l'application."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from algovis.ui.main_window import MainWindow
from algovis.ui.theme import STYLESHEET


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("AlgoVis")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
