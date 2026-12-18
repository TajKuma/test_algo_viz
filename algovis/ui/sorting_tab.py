"""Onglet « Algorithmes de tri »."""

from __future__ import annotations

import random

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from algovis.algorithms.sorting import ALGORITHMS, COMPARE, PIVOT, SORTED, SWAP, WRITE
from algovis.ui import theme
from algovis.ui.widgets import labeled, make_button, make_card, make_slider


class SortCanvas(QWidget):
    """Dessine le tableau sous forme de barres colorées."""

    def __init__(self) -> None:
        super().__init__()
        self.values: list[int] = []
        self.highlight: dict[int, str] = {}
        self.sorted_idx: set[int] = set()
        self.pivot = -1
        self.setMinimumHeight(320)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def _bar_color(self, index: int, value: int, max_value: int) -> QColor:
        kind = self.highlight.get(index)
        if kind == COMPARE:
            return QColor("#ffffff")
        if kind in (SWAP, WRITE):
            return QColor(theme.DANGER)
        if index == self.pivot and index not in self.sorted_idx:
            return QColor(theme.WARN)
        if index in self.sorted_idx:
            return QColor(theme.OK)
        # dégradé violet -> turquoise selon la valeur
        return QColor.fromHsvF(0.76 - 0.30 * value / max_value, 0.62, 0.96)

    def paintEvent(self, _event) -> None:  # noqa: N802 (API Qt)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor(theme.BG))
        painter.setPen(QColor(theme.BORDER))
        painter.setBrush(QColor(theme.PANEL))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 12, 12)

        n = len(self.values)
        if n == 0:
            return
        painter.setPen(Qt.NoPen)
        margin = 18.0
        width = self.width() - 2 * margin
        height = self.height() - 2 * margin
        bar_w = width / n
        gap = 1.0 if bar_w > 5 else 0.0
        max_value = max(self.values)
        for i, value in enumerate(self.values):
            bar_h = height * value / max_value
            rect = QRectF(margin + i * bar_w, margin + height - bar_h, max(bar_w - gap, 1.0), bar_h)
            painter.setBrush(self._bar_color(i, value, max_value))
            painter.drawRect(rect)


class SortingTab(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.canvas = SortCanvas()
        self._gen = None
        self._initial: list[int] = []
        self._running = False
        self._finished = False
        self._acc = 0.0
        self._comparisons = self._swaps = self._writes = 0

        self.timer = QTimer(self)
        self.timer.setInterval(16)  # ~60 images par seconde
        self.timer.timeout.connect(self._tick)

        self._build_ui()
        self._on_algo_changed()
        self.new_array()

        QShortcut(QKeySequence(Qt.Key_Space), self, activated=self.toggle)

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        self.algo_box = QComboBox()
        self.algo_box.addItems(list(ALGORITHMS))
        self.algo_box.setCursor(Qt.PointingHandCursor)
        self.algo_box.currentIndexChanged.connect(self._on_algo_changed)

        self.size_slider = make_slider(10, 300, 70)
        self.size_label = QLabel("70")
        self.size_label.setObjectName("stats")
        self.size_slider.valueChanged.connect(self._on_size_changed)

        self.speed_slider = make_slider(1, 100, 55)

        self.btn_run = make_button("Lancer", primary=True, tooltip="Lancer / mettre en pause (Espace)")
        self.btn_step = make_button("Pas à pas", tooltip="Avancer d'une seule opération")
        self.btn_reset = make_button("Même tableau", tooltip="Rejouer sur le même tableau mélangé")
        self.btn_shuffle = make_button("Nouveau mélange")
        self.btn_run.clicked.connect(self.toggle)
        self.btn_step.clicked.connect(self.step_once)
        self.btn_reset.clicked.connect(self.restore)
        self.btn_shuffle.clicked.connect(self.new_array)

        size_box = QWidget()
        size_box.setObjectName("row")
        size_layout = QHBoxLayout(size_box)
        size_layout.setContentsMargins(0, 0, 0, 0)
        size_layout.addWidget(self.size_slider)
        size_layout.addWidget(self.size_label)

        controls = make_card()
        row = QHBoxLayout(controls)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(18)
        row.addWidget(labeled("Algorithme", self.algo_box))
        row.addWidget(labeled("Taille du tableau", size_box))
        row.addWidget(labeled("Vitesse", self.speed_slider))
        row.addStretch(1)
        row.addWidget(self.btn_shuffle)
        row.addWidget(self.btn_reset)
        row.addWidget(self.btn_step)
        row.addWidget(self.btn_run)

        self.info_label = QLabel()
        self.info_label.setObjectName("muted")
        self.stats_label = QLabel()
        self.stats_label.setObjectName("stats")
        legend = QLabel(
            f"<span style='color:#ffffff'>■</span> comparaison &nbsp; "
            f"<span style='color:{theme.DANGER}'>■</span> échange / écriture &nbsp; "
            f"<span style='color:{theme.WARN}'>■</span> pivot &nbsp; "
            f"<span style='color:{theme.OK}'>■</span> à sa place"
        )
        legend.setObjectName("muted")

        footer = QHBoxLayout()
        footer.addWidget(self.stats_label)
        footer.addStretch(1)
        footer.addWidget(legend)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(controls)
        layout.addWidget(self.canvas, 1)
        layout.addWidget(self.info_label)
        layout.addLayout(footer)

    # -------------------------------------------------------------- données
    def new_array(self) -> None:
        values = list(range(1, self.size_slider.value() + 1))
        random.shuffle(values)
        self._initial = values
        self.restore()

    def restore(self) -> None:
        """Remet le tableau mélangé initial (permet de comparer deux algorithmes)."""
        self._gen = None
        self._finished = False
        self._acc = 0.0
        self._comparisons = self._swaps = self._writes = 0
        self.canvas.values = list(self._initial)
        self.canvas.highlight = {}
        self.canvas.sorted_idx = set()
        self.canvas.pivot = -1
        self._set_running(False)
        self._update_stats()
        self.canvas.update()

    def _ensure_generator(self) -> None:
        if self._gen is None:
            algo = ALGORITHMS[self.algo_box.currentText()]
            self._gen = algo.func(self.canvas.values)

    # ------------------------------------------------------------ animation
    def toggle(self) -> None:
        if self._running:
            self._set_running(False)
            return
        if self._finished:
            self.restore()
        self._ensure_generator()
        self._set_running(True)

    def pause(self) -> None:
        if self._running:
            self._set_running(False)

    def step_once(self) -> None:
        self.pause()
        if self._finished:
            self.restore()
        self.advance(1)

    def advance(self, count: int = 1) -> None:
        """Consomme ``count`` opérations de l'algorithme courant."""
        if self._finished:
            return
        self._ensure_generator()
        last = None
        for _ in range(count):
            try:
                step = next(self._gen)
            except StopIteration:
                self._finish()
                return
            if step.kind == COMPARE:
                self._comparisons += 1
                last = step
            elif step.kind == SWAP:
                self._swaps += 1
                last = step
            elif step.kind == WRITE:
                self._writes += 1
                last = step
            elif step.kind == PIVOT:
                self.canvas.pivot = step.i
            elif step.kind == SORTED:
                self.canvas.sorted_idx.add(step.i)
        self.canvas.highlight = {}
        if last is not None:
            self.canvas.highlight[last.i] = last.kind
            if last.j >= 0:
                self.canvas.highlight[last.j] = last.kind
        self._update_stats()
        self.canvas.update()

    def _tick(self) -> None:
        # Vitesse exponentielle : de ~6 opérations/s à ~15 000 opérations/s.
        self._acc += 0.1 * 10 ** (self.speed_slider.value() / 100 * 3.4)
        count = int(self._acc)
        self._acc -= count
        if count:
            self.advance(count)

    def _finish(self) -> None:
        self._finished = True
        self.canvas.highlight = {}
        self.canvas.pivot = -1
        self.canvas.sorted_idx = set(range(len(self.canvas.values)))
        self._set_running(False)
        self._update_stats()
        self.canvas.update()

    def _set_running(self, running: bool) -> None:
        self._running = running
        if running:
            self.timer.start()
            self.btn_run.setText("Pause")
        else:
            self.timer.stop()
            started = self._gen is not None and not self._finished
            self.btn_run.setText("Reprendre" if started else "Lancer")

    # ---------------------------------------------------------------- infos
    def _on_algo_changed(self) -> None:
        algo = ALGORITHMS[self.algo_box.currentText()]
        self.info_label.setText(algo.summary)
        if hasattr(self, "canvas") and self._initial:
            self.restore()

    def _on_size_changed(self, value: int) -> None:
        self.size_label.setText(str(value))
        self.new_array()

    def _update_stats(self) -> None:
        text = f"Comparaisons : {self._comparisons}"
        if self._swaps:
            text += f"     Échanges : {self._swaps}"
        if self._writes:
            text += f"     Écritures : {self._writes}"
        if self._finished:
            text += "     ✔ Trié"
        self.stats_label.setText(text)
