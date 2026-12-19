"""Écran de mission : briefing, plateau, contrôles, défis de savoir et écran de résultat."""

from __future__ import annotations

import zlib
from datetime import date
from typing import List, Optional, Set

from PySide6.QtCore import QElapsedTimer, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy,
    QStackedWidget, QVBoxLayout, QWidget,
)

from algovis.algorithms.pathfinding import manhattan
from algovis.animation import Pacer, run_duration, search_duration
from algovis.game import quiz
from algovis.game.daily import daily_level
from algovis.game.levels import WORLDS, get_level
from algovis.game.model import CHOOSE, MISSION, PREDICT, Level
from algovis.game.progress import Gain, Progress
from algovis.game.rules import AttemptRunner, Attempt, Context, Courier, Result, explain, run_attempt, score_attempt
from algovis.game.terrain import TERRAINS
from algovis.sound import SoundEngine, result_jingle
from algovis.ui.adventure.board import OVERLAY_COLORS, Board

from algovis.ui.adventure.parts import EnergyBar, StarsWidget
from algovis.ui.widgets import labeled, make_button

WORLD_KEYS = {0: 2, 1: 0, 2: 3, 3: 5, 4: -2}  # une tonalité par monde (demi-tons) ; 0 : carte du jour
BOSS_COLOR = "#fb4d6d"
DAILY_COLOR = "#fbbf24"


def resolve_level(level_id: str) -> Level:
    """Niveau de la campagne, ou carte du jour (« daily-AAAA-MM-JJ »)."""
    if level_id.startswith("daily-"):
        return daily_level(date.fromisoformat(level_id[6:]))
    return get_level(level_id)

def _wrap(text: str, name: str = "body") -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setWordWrap(True)
    label.setTextFormat(Qt.RichText)
    return label


class ResultOverlay(QFrame):
    """Écran de fin : voile sombre sur le plateau et, au centre, une carte sobre (résultat, étoiles, leçon, 3 boutons)."""

    retry = Signal()
    nextLevel = Signal()
    toMap = Signal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("overlay")
        self.hide()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 20, 20, 20)
        self.card = QFrame()
        self.card.setObjectName("resultCard")
        self.card.setMaximumWidth(520)
        outer.addStretch(1)
        outer.addWidget(self.card, 0, Qt.AlignHCenter)
        outer.addStretch(1)

        lay = QVBoxLayout(self.card)
        lay.setContentsMargins(30, 26, 30, 24)
        lay.setSpacing(12)
        self.kicker = QLabel()
        self.kicker.setObjectName("resultKicker")
        self.kicker.setAlignment(Qt.AlignCenter)
        self.stars = StarsWidget(54)
        self.lesson = _wrap("", "resultLesson")
        self.lesson.setAlignment(Qt.AlignCenter)
        self.chip = QLabel()
        self.chip.setObjectName("resultChip")
        self.chip.setAlignment(Qt.AlignCenter)
        self.chip.setTextFormat(Qt.RichText)
        self.chip.setWordWrap(True)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.btn_map = make_button("Carte")
        self.btn_map.setObjectName("btnMap")
        self.btn_retry = make_button("↻  Rejouer")
        self.btn_retry.setObjectName("btnRetry")
        self.btn_next = make_button("Niveau suivant  →")
        self.btn_next.setObjectName("btnNext")
        for btn in (self.btn_map, self.btn_retry, self.btn_next):
            buttons.addWidget(btn, 1)

        lay.addWidget(self.kicker)
        lay.addWidget(self.stars, 0, Qt.AlignHCenter)
        lay.addWidget(self.lesson)
        lay.addWidget(self.chip)
        lay.addSpacing(4)
        lay.addLayout(buttons)
        self.btn_map.clicked.connect(self.toMap)
        self.btn_retry.clicked.connect(self.retry)
        self.btn_next.clicked.connect(self.nextLevel)

    def present(self, win: bool, kicker: str, stars: int, lesson: str, chip: str, can_next: bool,
                boss: bool = False) -> None:
        accent = "#fbbf24" if (boss and win) else "#34d399" if win else "#fb4d6d"
        self.kicker.setText(kicker)
        self.kicker.setStyleSheet(f"color: {accent};")
        self.lesson.setText(lesson)
        self.lesson.setVisible(bool(lesson))
        self.chip.setText(chip)
        self.chip.setVisible(bool(chip))
        self.btn_retry.setText("↻  Rejouer" if win else "↻  Réessayer")
        self.btn_next.setVisible(win and can_next)
        self.stars.setVisible(win)  # un échec n'affiche pas trois étoiles vides
        self.stars.show_earned(stars, animate=stars > 0)
        self.reposition()
        self.show()
        self.raise_()

    def reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        self.setGeometry(parent.rect())
        width = max(320, min(520, parent.width() - 60))
        self.card.setFixedWidth(width)
        layout = self.card.layout()
        layout.activate()
        height = layout.totalHeightForWidth(width)  # le texte long passe à la ligne
        self.card.setFixedHeight(height if height > 0 else self.card.sizeHint().height())


class PlayScreen(QWidget):
    backToMap = Signal()
    levelRequested = Signal(str)
    progressChanged = Signal()

    def __init__(self, progress: Progress, sound: Optional[SoundEngine]) -> None:
        super().__init__()
        self.progress, self.sound = progress, sound
        self.level: Optional[Level] = None
        self.phase = "idle"  # idle | search | run | done   (« pretest » : questions avant la mission)
        self.runner: Optional[AttemptRunner] = None
        self.courier: Optional[Courier] = None
        self.attempt: Optional[Attempt] = None
        self.result: Optional[Result] = None
        self.gain: Optional[Gain] = None
        self.report: List[str] = []
        self.pacer = Pacer()
        self.search_rate = 100.0  # imposé par le niveau (opérations par seconde)
        self.run_scale = 1.0  # secondes de trajet (1 par unité de coût) écoulées par seconde réelle
        self.mistakes = 0
        self.question = None
        self.tried: Set[str] = set()
        self.pretest_index = 0
        self.pretest_mistakes = 0
        self.pretest_done = True
        self.quiz_mode = ""
        self._clock = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self._on_timer)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 6, 0, 0)
        root.setSpacing(14)
        root.addWidget(self._build_briefing())
        root.addLayout(self._build_stage(), 1)

        self.overlay = ResultOverlay(self.board_host)
        self.overlay.retry.connect(self.restart)
        self.overlay.toMap.connect(self._leave)
        self.overlay.nextLevel.connect(self._go_next)
        self.board_host.installEventFilter(self)

    # --------------------------------------------------------------- UI
    def _build_briefing(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("panel")
        panel.setFixedWidth(330)
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(8)
        self.btn_back = make_button("← Carte")
        self.btn_back.setObjectName("ghost")
        self.btn_back.clicked.connect(self._leave)
        self.lbl_kicker = QLabel()
        self.lbl_kicker.setObjectName("kicker")
        self.lbl_title = QLabel()
        self.lbl_title.setObjectName("advH2")
        self.lbl_title.setWordWrap(True)
        self.lbl_brief = _wrap("")
        self.lbl_tip = _wrap("", "lesson")
        self.lbl_goals = _wrap("")
        self.lbl_legend = _wrap("")
        self.energy = EnergyBar()
        self.lbl_stats = _wrap("", "stats")
        lay.addWidget(self.btn_back, 0, Qt.AlignLeft)
        lay.addWidget(self.lbl_kicker)
        lay.addWidget(self.lbl_title)
        lay.addWidget(self.lbl_brief)
        lay.addWidget(self.lbl_tip)
        cap = QLabel("ÉTOILES")
        cap.setObjectName("caption")
        lay.addWidget(cap)
        lay.addWidget(self.lbl_goals)
        cap2 = QLabel("TERRAINS")
        cap2.setObjectName("caption")
        lay.addWidget(cap2)
        lay.addWidget(self.lbl_legend)
        lay.addStretch(1)
        lay.addWidget(self.energy)
        lay.addWidget(self.lbl_stats)
        return panel

    def _build_stage(self) -> QVBoxLayout:
        stage = QVBoxLayout()
        stage.setSpacing(10)
        self.board = Board()
        self.board_host = QFrame()
        self.board_host.setObjectName("panel")
        host_lay = QVBoxLayout(self.board_host)
        host_lay.setContentsMargins(6, 6, 6, 6)
        host_lay.addWidget(self.board)
        stage.addWidget(self.board_host, 1)
        self.board.cellClicked.connect(self._on_cell)

        self.controls = QStackedWidget()
        self.controls.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        self.controls.addWidget(self._build_mission_controls())
        self.controls.addWidget(self._build_quiz_controls())
        stage.addWidget(self.controls)
        return stage

    def _build_mission_controls(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("panel")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(14)
        self.algo_box = QComboBox()
        self.algo_box.setMinimumWidth(190)
        self.lbl_length = QLabel("—")
        self.lbl_length.setObjectName("slot")
        self.lbl_length.setTextFormat(Qt.RichText)
        self.lbl_length.setMinimumWidth(170)
        self.lbl_order = _wrap("", "muted")
        self.btn_run = make_button("▶  Lancer")
        self.btn_run.setObjectName("cta")
        self.btn_run.clicked.connect(self.launch)
        self.btn_reset = make_button("Réinitialiser")
        self.btn_reset.setObjectName("ghost")
        self.btn_reset.clicked.connect(self.restart)
        lay.addWidget(labeled("Choix d'algorithme", self.algo_box))
        lay.addWidget(labeled("Longueur du chemin", self.lbl_length))
        lay.addWidget(self.lbl_order, 1)
        lay.addWidget(self.btn_reset)
        lay.addWidget(self.btn_run)
        return bar

    def _build_quiz_controls(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("panel")
        self.quiz_lay = QVBoxLayout(bar)
        self.quiz_lay.setContentsMargins(16, 12, 16, 12)
        self.quiz_lay.setSpacing(8)
        self.lbl_prompt = _wrap("", "advH3")
        self.quiz_lay.addWidget(self.lbl_prompt)
        self.choices_host = QWidget()
        self.choices_lay = QVBoxLayout(self.choices_host)
        self.choices_lay.setContentsMargins(0, 0, 0, 0)
        self.choices_lay.setSpacing(6)
        self.quiz_lay.addWidget(self.choices_host)
        self.lbl_feedback = _wrap("")
        self.quiz_lay.addWidget(self.lbl_feedback)
        self.btn_finish = make_button("Voir le résultat")
        self.btn_finish.setObjectName("cta")
        self.btn_finish.clicked.connect(self._on_continue)
        self.btn_finish.hide()
        self.quiz_lay.addWidget(self.btn_finish, 0, Qt.AlignRight)
        self.choice_buttons: List[QPushButton] = []
        return bar

    def eventFilter(self, obj, event):  # replace l'overlay quand la zone change de taille
        if obj is self.board_host and event.type() in (event.Type.Resize, event.Type.Show):
            self.overlay.reposition()
        return super().eventFilter(obj, event)

    # ----------------------------------------------------------- chargement
    def load(self, level_id: str, keep: bool = False) -> None:
        """Charge un niveau. ``keep`` : on garde l'historique (réinitialiser ne refait pas les questions)."""
        self.stop()
        lv = resolve_level(level_id)
        same = keep and self.level is not None and self.level.id == level_id
        self.level = lv
        self.overlay.hide()
        self.board.skin = self.progress.skin
        self.mistakes = 0
        self.attempt = self.result = self.gain = self.runner = self.courier = None
        self.report = []
        if not same:
            self.tried = set()
            self.pretest_index = self.pretest_mistakes = 0
            self.pretest_done = not lv.pretest
        if self.sound:
            self.sound.start_piece(zlib.crc32(lv.id.encode()), WORLD_KEYS.get(lv.world, 0))
        if lv.daily:
            color, where = DAILY_COLOR, f"{lv.tag} · {date.fromisoformat(lv.daily).strftime('%d/%m/%Y')}"
        else:
            color, where = BOSS_COLOR if lv.boss else WORLDS[lv.world - 1].color, f"MONDE {lv.world} · NIVEAU {lv.index} · {lv.tag}"
        self.lbl_kicker.setText(where)
        self.lbl_kicker.setStyleSheet(f"color: {color};")
        self.lbl_title.setText(("♛ " if lv.boss else "") + lv.title)
        self.lbl_length.setText("—")
        self.lbl_brief.setText(lv.brief)
        self.lbl_tip.setText(f"<b>Conseil.</b> {lv.tip}")
        self.lbl_goals.setText(self._goals_html(lv))
        self.lbl_legend.setText(self._legend_html(lv))
        self.energy.configure(lv.energy)
        self.board.set_level(lv)
        self.pacer.reset()
        if lv.kind == MISSION:
            self.algo_box.blockSignals(True)
            self.algo_box.clear()
            self.algo_box.addItems(list(lv.allowed))
            self.algo_box.blockSignals(False)
            self.algo_box.setEnabled(len(lv.allowed) > 1)
            self.board.order = [lv.stops[0]] if len(lv.stops) == 1 else []
            self.btn_run.setText("▶  Lancer")
            if self.pretest_done:
                self._enter_mission()
            else:
                self._load_pretest()
        else:
            self.controls.setCurrentIndex(1)
            self._load_quiz(lv)
        self._update_stats()

    def _tier_line(self, stars: str, criteria) -> str:
        return f"<span style='color:#fbbf24'>{stars}</span> " + " · ".join(c.text for c in criteria)

    def _goals_html(self, lv: Level) -> str:
        if lv.kind == CHOOSE:
            return "<span style='color:#fbbf24'>★★★</span> Juste du premier coup<br><span style='color:#fbbf24'>★★</span> Juste au deuxième essai<br><span style='color:#fbbf24'>★</span> Trouvé après plusieurs erreurs"
        if lv.kind == PREDICT:
            return "<span style='color:#fbbf24'>★★★</span> Le bon chemin du premier coup<br><span style='color:#fbbf24'>★★</span> Au deuxième essai<br><span style='color:#fbbf24'>★</span> Après plusieurs erreurs"
        arrive = "Atteindre la destination" + (" avec l'énergie disponible" if lv.energy else "")
        rows = [f"<span style='color:#fbbf24'>★</span> {arrive}"]
        if lv.tier(2):
            rows.append(self._tier_line("★★", lv.tier(2)))
        if lv.tier(3):
            rows.append(self._tier_line("★★★", lv.tier(3)))
        rows.append("<span style='color:#8c94ab'>Une panne ou un blocage : 0 étoile.</span>")
        return "<br>".join(rows)

    def _legend_html(self, lv: Level) -> str:
        if lv.kind != MISSION and not lv.map.has_variable_costs:
            return "Toutes les cases coûtent 1."
        items = []
        for t in lv.map.legend():
            cost = "✕" if t.cost is None else f"{t.cost}"
            items.append(f"<span style='color:{t.color}'>■</span> {t.name} <span style='color:#8c94ab'>({cost})</span>")
        return " &nbsp; ".join(items) or "Toutes les cases coûtent 1."

    # ----------------------------------------------------------- mission
    def _enter_mission(self) -> None:
        self.phase = "idle"
        self.controls.setCurrentIndex(0)
        self._refresh_order()

    def _refresh_order(self) -> None:
        lv = self.level
        n = len(lv.stops)
        if n == 0:
            self.lbl_order.setText("")
        elif len(self.board.order) == n:
            labels = {c: i + 1 for i, c in enumerate(lv.stops)}
            self.lbl_order.setText("Ordre de passage : " + " → ".join(f"<b>{labels[c]}</b>" for c in self.board.order))
        else:
            self.lbl_order.setText(f"Cliquez les étapes sur la carte pour fixer l'ordre de passage ({len(self.board.order)}/{n}).")
        self.btn_run.setEnabled(self.phase == "idle" and len(self.board.order) == n and self.pretest_done)
        self.board.update()

    def _on_cell(self, cell) -> None:
        if self.level is None or self.level.kind != MISSION or self.phase != "idle" or not self.pretest_done:
            return
        if cell not in self.level.stops:
            return
        order = self.board.order
        if cell in order:
            del order[order.index(cell):]
        else:
            order.append(cell)
        if self.sound:
            self.sound.jingle("click")
        self._refresh_order()

    def launch(self) -> None:
        lv = self.level
        if (lv is None or lv.kind != MISSION or self.phase != "idle" or not self.pretest_done
                or len(self.board.order) != len(lv.stops)):
            return
        algo = self.algo_box.currentText()
        self.board.clear_run()
        # Allure imposée : chaque niveau a sa durée (recherche 2-3,5 s, trajet 4-6,5 s), donc sa propre petite musique.
        plan = run_attempt(lv, algo, self.board.order)
        events = plan.explored + sum(len(leg) for leg in plan.legs)
        self.search_rate = max(events, 1) / search_duration(events)
        self.run_scale = max(plan.cost, 1) / run_duration(plan.cost)
        self.tried.add(algo)
        self.runner = AttemptRunner(lv, algo, self.board.order)
        self.phase = "search"
        self.pacer.reset()
        self.algo_box.setEnabled(False)
        self.btn_run.setEnabled(False)
        self.energy.configure(lv.energy)
        self._clock.start()
        self.timer.start()
        if self.sound:
            self.sound.jingle("unlock")

    def restart(self) -> None:
        if self.level is not None:
            self.load(self.level.id, keep=True)

    def stop(self) -> None:
        self.timer.stop()
        self.phase = "idle"

    # ---------------------------------------------------------- animation
    def _on_timer(self) -> None:
        dt = self._clock.restart() / 1000.0
        self.board.pulse += dt
        if self.phase == "search":
            self.step_search(self.pacer.feed(dt, self.search_rate))
        elif self.phase == "run":
            self.step_run(dt * self.run_scale)
        self.board.update()

    def step_search(self, count: int) -> None:
        """Exécute ``count`` explorations (appelé à chaque image ; direct dans les tests)."""
        runner, board = self.runner, self.board
        if runner is None or self.phase != "search":
            return
        report = runner.advance(count)
        board.visited, board.frontier, board.explored = runner.visited, runner.frontier, runner.explored
        board.path = runner.path + (runner.current_path if runner.current_path and not runner.done else [])
        if self.sound and (report.visits or report.path_added):
            goal = runner.points[min(runner.leg + 1, len(runner.points) - 1)]
            reach = max(manhattan(runner.points[runner.leg], goal), 1)
            if report.path_added:
                self.sound.feed("path", min(1.0, len(runner.current_path) / reach), report.path_added)
            else:
                pitch = sum(1.0 - manhattan(c, goal) / reach for c in report.visits) / len(report.visits)
                self.sound.feed("explore", max(0.0, min(1.0, pitch)), len(report.visits))
        self._update_stats()
        if runner.done:
            self._search_done()

    def _search_done(self) -> None:
        self.attempt = self.runner.attempt()
        self.board.path = self.attempt.path
        if not self.attempt.reached:
            self._finish_mission()
            return
        self.courier = Courier(self.level, self.attempt.path)
        self.board.runner = self.courier.position
        self.board.runner_state = "run"
        self.phase = "run"
        if self.sound:
            self.sound.jingle("check")
        if self.courier.status != Courier.RUNNING:  # cas dégénéré : départ = arrivée
            self._finish_mission()

    def step_run(self, seconds: float) -> None:
        courier = self.courier
        if courier is None or self.phase != "run":
            return
        before = self.board.runner
        entered = courier.advance(seconds)
        after = courier.position
        if before is not None and abs(after[1] - before[1]) > 1e-4:
            self.board.runner_dir = 1.0 if after[1] > before[1] else -1.0
        self.board.runner = after
        if self.sound:
            for cell in entered[-3:]:
                if self.level.grid.cost(cell) > 1:
                    self.sound.feed("mud", 0.0)
                else:
                    self.sound.feed("walk", 0.25 + 0.5 * courier.idx / max(len(courier.path), 1))
        if courier.energy_left is not None:
            self.energy.set_value(courier.energy_left)
        self.energy.set_spent(courier.elapsed)
        self._update_stats()
        if courier.status != Courier.RUNNING:
            self._finish_mission()

    def _update_stats(self) -> None:
        r, a = self.runner, self.attempt
        self.lbl_stats.setText(f"Cases explorées <b>{r.explored if r else 0}</b>")
        if a and a.reached:
            self.lbl_length.setText(f"<b>{a.steps} pas</b> · coût <b>{a.cost}</b>")
        else:
            self.lbl_length.setText("—")

    # ----------------------------------------------------------- résultats
    def _world_set(self) -> Set[int]:
        return {w.number for w in WORLDS if self.progress.world_unlocked(w.number)}

    def _register(self, stars: int, score: int) -> List[int]:
        before = self._world_set()
        if self.level.daily:
            self.gain = self.progress.register_daily(date.fromisoformat(self.level.daily), stars)
        else:
            self.gain = self.progress.register(self.level.id, stars, score)
        self.progressChanged.emit()
        return sorted(self._world_set() - before)

    def _finish_mission(self) -> None:
        self.timer.stop()
        self.phase = "done"
        lv, attempt = self.level, self.attempt
        stranded = self.courier is not None and self.courier.status == Courier.STRANDED
        self.board.runner_state = "stranded" if stranded else "arrived"
        if self.courier is not None:
            self.board.runner = self.courier.position
        ctx = Context(frozenset(self.tried), self.pretest_mistakes if lv.pretest else None)
        self.result = res = score_attempt(lv, attempt, ctx)
        new_worlds = self._register(res.stars, res.score)

        self.report = explain(lv, attempt, res)
        if self.sound:
            self.sound.jingle(result_jingle(res.stars))
            if new_worlds:
                QTimer.singleShot(1200, lambda: self.sound.jingle("unlock"))
        win = res.stars > 0
        if lv.final and win:
            kicker = "CAMPAGNE TERMINÉE"
        elif lv.boss:
            kicker = "BOSS VAINCU" if win else "BOSS INVAINCU"
        else:
            kicker = "MISSION ACCOMPLIE" if win else "MISSION ÉCHOUÉE"
        # Une seule petite leçon : celle du niveau si elle est maîtrisée, sinon ce qui s'est réellement passé.
        lesson = lv.lesson if res.stars == 3 else (self.report[0] if self.report else lv.lesson)
        self._show_overlay(win, kicker, lesson, res.stars, new_worlds)

    def _chip_html(self, new_worlds: List[int]) -> str:
        """Une ligne discrète : colis livré/perdu, pièces gagnées, déblocages."""
        g = self.gain
        parts = []
        if g.delivered:
            parts.append("Colis livré" + (f" · <b style='color:#fbbf24'>+{g.coins} pièces</b>" if g.coins else ""))
        else:
            parts.append("Colis perdu")
        if g.title_up:
            parts.append(f"Nouveau titre : <b>{g.title_up}</b>")
        for n in new_worlds:
            parts.append(f"Monde {n} débloqué : <b>{WORLDS[n - 1].name}</b>")
        return "<br>".join(parts)

    def _show_overlay(self, win: bool, kicker: str, lesson: str, stars: int, new_worlds: List[int]) -> None:
        nxt = None if self.level.daily else self.progress.next_level(self.level.id)
        can_next = nxt is not None and self.progress.level_unlocked(nxt)
        self.overlay.present(win, kicker, stars, lesson, self._chip_html(new_worlds), can_next, boss=bool(self.level.boss))

    def _go_next(self) -> None:
        nxt = None if self.level.daily else self.progress.next_level(self.level.id)
        if nxt:
            self.levelRequested.emit(nxt)

    def _leave(self) -> None:
        self.stop()
        self.overlay.hide()
        self.backToMap.emit()

    # --------------------------------------------------------------- quiz
    def _clear_choices(self) -> None:
        while self.choices_lay.count():
            item = self.choices_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.choice_buttons = []

    def _add_choice(self, text: str, index: int, accent: str = "") -> None:
        btn = QPushButton(text)
        btn.setObjectName("choice")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFocusPolicy(Qt.NoFocus)
        if accent:
            btn.setStyleSheet(f"border-left: 5px solid {accent};")
        btn.clicked.connect(lambda _=False, i=index: self.answer(i))
        self.choices_lay.addWidget(btn)
        self.choice_buttons.append(btn)

    def _load_pretest(self) -> None:
        """Questions avant la mission : la compréhension compte pour les étoiles."""
        self.phase = "pretest"
        self.controls.setCurrentIndex(1)
        self.quiz_mode = "pretest"
        self._show_pretest_question()

    def _show_pretest_question(self) -> None:
        lv = self.level
        q = lv.pretest[self.pretest_index]
        self.question = q
        self._clear_choices()
        self.btn_finish.hide()
        n = len(lv.pretest)
        self.lbl_prompt.setText(f"Avant de partir — question {self.pretest_index + 1}/{n} : {q.prompt}")
        for i, (text, _why) in enumerate(q.options):
            self._add_choice(text, i)
        self.lbl_feedback.setText("Répondre sans faute compte pour la dernière étoile.")
        self.btn_run.setEnabled(False)

    def _load_quiz(self, lv: Level) -> None:
        self._clear_choices()
        self.btn_finish.hide()
        self.btn_finish.setText("Voir le résultat")
        self.phase = "idle"
        if lv.kind == CHOOSE:
            self.quiz_mode = "choose"
            self.question = quiz.build_choose(lv)
            self.lbl_prompt.setText(self.question.prompt)
            for i, opt in enumerate(self.question.options):
                self._add_choice(opt.algo, i)
            self.lbl_feedback.setText("Choisissez un algorithme. Chaque mauvaise réponse coûte une étoile, mais elle vous apprend pourquoi.")
        else:
            self.quiz_mode = "predict"
            self.question = quiz.build_predict(lv)
            self.lbl_prompt.setText(self.question.prompt)
            self.board.overlays = [(c.path, OVERLAY_COLORS[i], c.label) for i, c in enumerate(self.question.candidates)]
            for i, c in enumerate(self.question.candidates):
                self._add_choice(f"Chemin {c.label} · {c.steps} pas · coût {c.cost}", i, OVERLAY_COLORS[i])
            self.lbl_feedback.setText("Trois chemins sont proposés : un seul est celui de l'algorithme. Raisonnez sur ce qu'il optimise.")
        self.board.update()

    def _set_state(self, btn: QPushButton, state: str) -> None:
        btn.setProperty("state", state)
        btn.style().unpolish(btn)
        btn.style().polish(btn)

    def answer(self, index: int) -> None:
        """Le joueur choisit l'option ``index`` d'une question (préalable, choix ou prédiction)."""
        if self.level is None or self.btn_finish.isVisible() or self.phase == "done":
            return
        q, lv, mode = self.question, self.level, self.quiz_mode
        if mode == "pretest":
            text, why = q.options[index]
            correct, explanation = index == q.correct, why
        elif mode == "choose":
            opt = q.options[index]
            correct, explanation = opt.correct, opt.explanation
        else:
            cand = q.candidates[index]
            correct = cand.algo == q.target
            explanation = (f"Chemin {cand.label} : coût {cand.cost}, {cand.steps} pas. " +
                           ("C'est bien celui de " + q.target + "." if correct else "Ce n'est pas le chemin de " + q.target + "."))
        btn = self.choice_buttons[index]
        if correct:
            self._set_state(btn, "good")
            for b in self.choice_buttons:
                b.setEnabled(False)
            if self.sound:
                self.sound.jingle("check")
            proof = self._proof_html(q, lv) if mode != "pretest" else ""
            self.lbl_feedback.setText(f"<span style='color:#34d399'><b>Exact.</b></span> {explanation}<br>{proof}")
            if mode == "pretest":
                last = self.pretest_index + 1 >= len(lv.pretest)
                self.btn_finish.setText("Commencer la mission →" if last else "Question suivante →")
            self.btn_finish.show()
        else:
            if mode == "pretest":
                self.pretest_mistakes += 1
            else:
                self.mistakes += 1
            self._set_state(btn, "bad")
            btn.setEnabled(False)
            if self.sound:
                self.sound.jingle("error")
            self.lbl_feedback.setText(f"<span style='color:#fb4d6d'><b>Pas tout à fait.</b></span> {explanation}")

    def _proof_html(self, q, lv: Level) -> str:
        if lv.kind == CHOOSE:
            rows = [f"{s.algo} : {s.steps} pas, coût {s.cost}, {s.explored} cases explorées" for s in q.summaries]
            return "<span style='color:#8c94ab'>Preuve sur la carte, avec les vrais algorithmes — " + " · ".join(rows) + "</span>"
        names = [f"{c.label} = {c.algo}" for c in q.candidates]
        return "<span style='color:#8c94ab'>Réponses : " + " · ".join(names) + "</span>"

    def _on_continue(self) -> None:
        if self.quiz_mode == "pretest":
            self.btn_finish.hide()
            self.pretest_index += 1
            if self.pretest_index >= len(self.level.pretest):
                self.pretest_done = True
                self._enter_mission()
            else:
                self._show_pretest_question()
        else:
            self._finish_quiz()

    def _finish_quiz(self) -> None:
        lv = self.level
        stars = quiz.stars_for_mistakes(self.mistakes)
        score = 400 * stars
        self.phase = "done"
        new_worlds = self._register(stars, score)
        self.btn_finish.hide()
        if self.sound:
            self.sound.jingle(result_jingle(stars))
        self._show_overlay(True, "QUIZ RÉUSSI", lv.lesson, stars, new_worlds)
