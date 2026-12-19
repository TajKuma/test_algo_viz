"""Onglet « Algorithmes de tri »."""

from __future__ import annotations

import math
import random
from typing import Optional

from PySide6.QtCore import QElapsedTimer, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from algovis.animation import Pacer
from algovis.algorithms.sorting import ALGORITHMS, COMPARE, PIVOT, SORTED, SWAP, WRITE
from algovis.sound import SoundEngine
from algovis.ui import theme
from algovis.ui.widgets import (
    SpeedControl,
    StatTile,
    fmt_int,
    labeled,
    make_button,
    make_card,
    make_slider,
    ranking_html,
    stats_row,
)

SWEEP_INTERVAL_MS = 12  # balayage final


class SortCanvas(QWidget):
    """Dessine le tableau sous forme de barres colorées."""

    def __init__(self) -> None:
        super().__init__()
        self.values: list[int] = []
        self.highlight: dict[int, str] = {}
        self.sorted_idx: set[int] = set()
        self.pivot = -1
        self.setMinimumHeight(250)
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
    def __init__(self, sound: Optional[SoundEngine] = None, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.sound = sound
        self.canvas = SortCanvas()
        self._gen = None
        self._initial: list[int] = []
        self._running = False
        self._finished = False
        self.pacer = Pacer()
        self._comparisons = self._swaps = self._writes = 0
        self._scores: dict[str, int] = {}  # algorithme -> opérations, sur le tableau courant
        self._sweep_pos = 0

        self._clock = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.setInterval(16)  # ~60 images par seconde
        self.timer.timeout.connect(self._tick)
        self.sweep_timer = QTimer(self)
        self.sweep_timer.setInterval(SWEEP_INTERVAL_MS)
        self.sweep_timer.timeout.connect(self._sweep_tick)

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

        self.speed_control = SpeedControl()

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
        card_layout = QVBoxLayout(controls)
        card_layout.setContentsMargins(16, 12, 16, 12)
        card_layout.setSpacing(10)
        top = QHBoxLayout()
        top.setSpacing(22)
        top.addWidget(labeled("Algorithme", self.algo_box))
        top.addWidget(labeled("Taille du tableau", size_box))
        top.addWidget(labeled("Vitesse", self.speed_control))
        top.addStretch(1)
        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        bottom.addWidget(self.btn_shuffle)
        bottom.addWidget(self.btn_reset)
        bottom.addStretch(1)
        bottom.addWidget(self.btn_step)
        bottom.addWidget(self.btn_run)
        card_layout.addLayout(top)
        card_layout.addLayout(bottom)

        self.t_compare = StatTile("Comparaisons")
        self.t_moves = StatTile("Déplacements")
        self.t_total = StatTile("Opérations totales")
        self.t_placed = StatTile("Éléments bien placés", with_bar=True)

        self.info_label = QLabel()
        self.info_label.setObjectName("muted")
        self.rank_label = QLabel()
        self.rank_label.setTextFormat(Qt.RichText)
        legend = QLabel(
            f"<span style='color:#ffffff'>■</span> comparaison &nbsp; "
            f"<span style='color:{theme.DANGER}'>■</span> échange / écriture &nbsp; "
            f"<span style='color:{theme.WARN}'>■</span> pivot &nbsp; "
            f"<span style='color:{theme.OK}'>■</span> à sa place"
        )
        legend.setObjectName("muted")

        info_row = QHBoxLayout()
        info_row.addWidget(self.info_label)
        info_row.addStretch(1)
        info_row.addWidget(legend)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(controls)
        layout.addWidget(self.canvas, 1)
        layout.addLayout(stats_row([self.t_compare, self.t_moves, self.t_total, self.t_placed]))
        layout.addLayout(info_row)
        layout.addWidget(self.rank_label)

    # -------------------------------------------------------------- données
    def new_array(self) -> None:
        values = list(range(1, self.size_slider.value() + 1))
        random.shuffle(values)
        self._initial = values
        self._scores.clear()
        self.restore()

    def restore(self) -> None:
        """Remet le tableau mélangé initial (permet de comparer deux algorithmes)."""
        self.sweep_timer.stop()
        self._gen = None
        self._finished = False
        self.pacer.reset()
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
        pitch_sum = 0.0  # hauteur cumulée des opérations de cette image (pour la musique)
        heard = swaps = 0
        values = self.canvas.values
        n = len(values)
        exhausted = False
        for _ in range(count):
            try:
                step = next(self._gen)
            except StopIteration:
                exhausted = True
                break
            if step.kind in (COMPARE, SWAP, WRITE):
                if step.kind == COMPARE:
                    self._comparisons += 1
                elif step.kind == SWAP:
                    self._swaps += 1
                else:
                    self._writes += 1
                last = step
                if self.sound is not None:
                    other = values[step.j] if step.j >= 0 else values[step.i]
                    pitch_sum += (values[step.i] + other) / 2 / n
                    heard += 1
                    swaps += step.kind != COMPARE
            elif step.kind == PIVOT:
                self.canvas.pivot = step.i
            elif step.kind == SORTED:
                self.canvas.sorted_idx.add(step.i)
        self.canvas.highlight = {}
        if last is not None:
            self.canvas.highlight[last.i] = last.kind
            if last.j >= 0:
                self.canvas.highlight[last.j] = last.kind
            if heard:
                # La hauteur suit la valeur des barres touchées : grave = petite, aiguë = grande.
                self.sound.feed("swap" if swaps * 2 > heard else "compare", pitch_sum / heard, heard)
        if exhausted:  # le son du dernier paquet d'opérations est déjà parti
            self._finish()
            return
        self._update_stats()
        self.canvas.update()

    def _tick(self) -> None:
        count = self.pacer.feed(self._clock.restart() / 1000.0, self.speed_control.rate)
        if count:
            self.advance(count)

    def _finish(self) -> None:
        self._finished = True
        self.canvas.highlight = {}
        self.canvas.pivot = -1
        self._set_running(False)
        self._scores[self.algo_box.currentText()] = self._comparisons + self._swaps + self._writes
        self._start_sweep()
        self._update_stats()

    def _start_sweep(self) -> None:
        """Petit balayage de victoire : les barres passent au vert de gauche à droite, en musique."""
        self._sweep_pos = 0
        self.canvas.sorted_idx = set()
        self.sweep_timer.start()

    def _sweep_tick(self) -> None:
        values = self.canvas.values
        n = len(values)
        end = min(n, self._sweep_pos + max(1, n // 50))
        self.canvas.sorted_idx.update(range(self._sweep_pos, end))
        self._sweep_pos = end
        if self.sound is not None and end:
            self.sound.play("bell", values[end - 1] / n)
        if end >= n:
            self.sweep_timer.stop()
            if self.sound is not None:
                self.sound.jingle("win")
        self.canvas.update()

    def _set_running(self, running: bool) -> None:
        self._running = running
        if running:
            self._clock.restart()
            self.timer.start()
            self.btn_run.setText("Pause")
        else:
            self.timer.stop()
            started = self._gen is not None and not self._finished
            self.btn_run.setText("Reprendre" if started else ("Relancer" if self._finished else "Lancer"))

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
        values = self.canvas.values
        n = len(values)
        moves = self._swaps + self._writes
        total = self._comparisons + moves

        self.t_compare.set(
            fmt_int(self._comparisons),
            f"{self._comparisons / n:.1f} par élément" if n else "",
        )
        self.t_moves.set(fmt_int(moves), f"{fmt_int(self._swaps)} échanges · {fmt_int(self._writes)} écritures")
        nlogn = round(n * math.log2(n)) if n > 1 else 0
        self.t_total.set(fmt_int(total), f"repères : n log n ≈ {fmt_int(nlogn)} · n² = {fmt_int(n * n)}")

        placed = sum(1 for i, v in enumerate(values) if v == i + 1)
        done = self._finished
        self.t_placed.set(
            f"{round(100 * placed / n) if n else 0} %",
            "✔ trié !" if done else f"{placed} sur {n}",
            progress=placed / n if n else 0.0,
            color=theme.OK if done else None,
        )

        ranking = sorted(self._scores.items(), key=lambda item: item[1])
        self.rank_label.setText(
            ranking_html(
                [(name, f"{fmt_int(ops)} op.") for name, ops in ranking],
                "Lancez plusieurs algorithmes sur le même tableau (bouton « Même tableau ») pour les comparer.",
            )
        )
