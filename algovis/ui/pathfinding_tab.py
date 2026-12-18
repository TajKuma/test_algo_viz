"""Onglet « Recherche de chemin » : grille interactive."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from algovis.algorithms.pathfinding import (
    ALGORITHMS,
    FRONTIER,
    MUD_COST,
    PATH,
    VISIT,
    Cell,
    Grid,
    generate_maze,
    manhattan,
    maze_endpoints,
    path_cost,
    random_mud,
    random_walls,
)
from algovis.sound import SoundEngine
from algovis.ui import theme
from algovis.ui.widgets import (
    SpeedSelector,
    StatTile,
    fmt_int,
    fmt_seconds,
    labeled,
    make_button,
    make_card,
    ranking_html,
    stats_row,
)

ROWS, COLS = 25, 45  # impairs : requis par le générateur de labyrinthe
DEFAULT_START: Cell = (ROWS // 2, 6)
DEFAULT_GOAL: Cell = (ROWS // 2, COLS - 7)
PULSE_LENGTH = 40  # nombre de cases « encore brillantes » derrière le front d'exploration

BASE_RATE = 40.0  # cases explorées par seconde à la vitesse ×1
WALK_UNIT = 0.06  # secondes réelles par « seconde de trajet » à la vitesse ×1


class GridCanvas(QWidget):
    """Affiche la grille et gère le dessin à la souris."""

    # Émis à chaque modification ; l'argument vaut True si départ/arrivée ont bougé.
    changed = Signal(bool)

    def __init__(self, grid: Grid, start: Cell, goal: Cell) -> None:
        super().__init__()
        self.grid = grid
        self.start = start
        self.goal = goal
        self.visited: dict[Cell, int] = {}
        self.frontier: set[Cell] = set()
        self.path: list[Cell] = []
        self.path_set: set[Cell] = set()
        self.path_index: dict[Cell, int] = {}
        self.walker: Optional[tuple[float, float]] = None  # position (ligne, colonne) du coureur
        self.walk_idx = -1  # dernière case du chemin déjà atteinte par le coureur
        self.pulse = False
        self._drag: Optional[str] = None
        self._last: Optional[Cell] = None
        self.setMinimumSize(520, 300)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    # ----------------------------------------------------------- géométrie
    def _layout_metrics(self) -> tuple[float, float, float]:
        margin = 16.0
        size = min(
            (self.width() - 2 * margin) / self.grid.cols,
            (self.height() - 2 * margin) / self.grid.rows,
        )
        ox = (self.width() - size * self.grid.cols) / 2
        oy = (self.height() - size * self.grid.rows) / 2
        return size, ox, oy

    def cell_at(self, pos: QPointF) -> Optional[Cell]:
        size, ox, oy = self._layout_metrics()
        if size <= 0:
            return None
        col = int((pos.x() - ox) // size)
        row = int((pos.y() - oy) // size)
        cell = (row, col)
        return cell if pos.x() >= ox and pos.y() >= oy and self.grid.in_bounds(cell) else None

    # --------------------------------------------------------------- souris
    def mousePressEvent(self, event) -> None:  # noqa: N802 (API Qt)
        cell = self.cell_at(event.position())
        if cell is None:
            return
        if event.button() == Qt.LeftButton:
            if cell == self.start:
                self._drag = "start"
            elif cell == self.goal:
                self._drag = "goal"
            elif event.modifiers() & Qt.ControlModifier:
                self._drag = "mud"
            else:
                self._drag = "wall"
        elif event.button() == Qt.RightButton:
            self._drag = "erase"
        else:
            return
        self._last = None
        self._apply_drag(cell)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 (API Qt)
        if self._drag is None:
            return
        cell = self.cell_at(event.position())
        if cell is not None and cell != self._last:
            self._apply_drag(cell)

    def mouseReleaseEvent(self, _event) -> None:  # noqa: N802 (API Qt)
        self._drag = None
        self._last = None

    @staticmethod
    def _line(a: Cell, b: Cell) -> list[Cell]:
        """Cases traversées entre a et b (évite les trous quand la souris va vite)."""
        steps = max(abs(b[0] - a[0]), abs(b[1] - a[1]))
        if steps == 0:
            return [b]
        return [
            (round(a[0] + (b[0] - a[0]) * i / steps), round(a[1] + (b[1] - a[1]) * i / steps))
            for i in range(1, steps + 1)
        ]

    def _apply_drag(self, cell: Cell) -> None:
        cells = self._line(self._last, cell) if self._last else [cell]
        moved = modified = False
        grid = self.grid
        for c in cells:
            if self._drag == "start":
                if c != self.goal and c not in grid.walls and c != self.start:
                    self.start, moved = c, True
            elif self._drag == "goal":
                if c != self.start and c not in grid.walls and c != self.goal:
                    self.goal, moved = c, True
            elif c in (self.start, self.goal):
                continue
            elif self._drag == "wall":
                if c not in grid.walls:
                    grid.walls.add(c)
                    grid.weights.pop(c, None)
                    modified = True
            elif self._drag == "mud":
                if grid.weights.get(c) != MUD_COST:
                    grid.walls.discard(c)
                    grid.weights[c] = MUD_COST
                    modified = True
            elif self._drag == "erase":
                if c in grid.walls or c in grid.weights:
                    grid.walls.discard(c)
                    grid.weights.pop(c, None)
                    modified = True
        self._last = cell
        if moved or modified:
            self.changed.emit(moved)
            self.update()

    # -------------------------------------------------------------- dessin
    def _cell_color(self, cell: Cell, total_visited: int) -> QColor:
        if cell in self.grid.walls:
            return QColor(theme.CELL_WALL)
        if cell in self.path_set:
            color = QColor(theme.CELL_PATH)
            if self.path_index.get(cell, 1 << 30) <= self.walk_idx:  # déjà parcouru par le coureur
                color = theme.lerp(color, QColor("#ffffff"), 0.6)
            if cell in self.grid.weights:  # on garde la boue visible sous le chemin
                color = theme.lerp(color, QColor(theme.CELL_MUD), 0.4)
            return color
        order = self.visited.get(cell)
        if order is not None:
            color = theme.lerp(QColor(theme.ACCENT), QColor(theme.ACCENT_2), order / total_visited)
            if self.pulse:
                age = total_visited - order
                if age < PULSE_LENGTH:
                    color = theme.lerp(color, QColor("#ffffff"), 0.65 * (1 - age / PULSE_LENGTH))
            if cell in self.grid.weights:
                color = theme.lerp(color, QColor(theme.CELL_MUD), 0.45)
            return color
        if cell in self.frontier:
            return QColor(theme.CELL_FRONTIER)
        if cell in self.grid.weights:
            return QColor(theme.CELL_MUD)
        return QColor(theme.CELL_FREE)

    def paintEvent(self, _event) -> None:  # noqa: N802 (API Qt)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor(theme.BG))
        painter.setPen(QColor(theme.BORDER))
        painter.setBrush(QColor(theme.PANEL))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 12, 12)

        size, ox, oy = self._layout_metrics()
        if size <= 0:
            return
        gap = 1.5 if size > 8 else 0.5
        radius = min(4.0, size * 0.22)
        total = max(len(self.visited), 1)
        painter.setPen(Qt.NoPen)
        for r in range(self.grid.rows):
            for c in range(self.grid.cols):
                painter.setBrush(self._cell_color((r, c), total))
                painter.drawRoundedRect(
                    QRectF(ox + c * size + gap / 2, oy + r * size + gap / 2, size - gap, size - gap),
                    radius,
                    radius,
                )

        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(int(size * 0.55), 8))
        painter.setFont(font)
        for cell, color, letter in ((self.start, theme.OK, "A"), (self.goal, theme.DANGER, "B")):
            rect = QRectF(ox + cell[1] * size + 1, oy + cell[0] * size + 1, size - 2, size - 2)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(color))
            painter.drawEllipse(rect)
            painter.setPen(QColor("#0b0d14"))
            painter.drawText(rect, Qt.AlignCenter, letter)

        if self.walker is not None:  # le coureur : une bille blanche avec un halo
            cx = ox + (self.walker[1] + 0.5) * size
            cy = oy + (self.walker[0] + 0.5) * size
            halo = QColor("#ffffff")
            halo.setAlphaF(0.28)
            painter.setPen(Qt.NoPen)
            painter.setBrush(halo)
            painter.drawEllipse(QPointF(cx, cy), size * 0.75, size * 0.75)
            painter.setBrush(QColor("#ffffff"))
            painter.drawEllipse(QPointF(cx, cy), size * 0.36, size * 0.36)


class PathfindingTab(QWidget):
    def __init__(self, sound: Optional[SoundEngine] = None, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.sound = sound
        self.grid = Grid(ROWS, COLS)
        self.canvas = GridCanvas(self.grid, DEFAULT_START, DEFAULT_GOAL)
        self.state = "idle"  # idle | running | paused | done
        self._gen = None
        self._acc = 0.0
        self._instant = False  # vrai pendant un calcul « en direct » (sans animation ni son)
        self._optimal: Optional[int] = None
        self._scores: dict[str, tuple[bool, int, int]] = {}  # algo -> (trouvé, coût, cases explorées)

        # coureur
        self.walking = False
        self._walk_idx = 0
        self._walk_frac = 0.0
        self._walk_time: Optional[float] = None  # secondes de trajet écoulées ; None = pas encore parcouru

        self._clock = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self._tick)
        self._walk_clock = QElapsedTimer()
        self.walk_timer = QTimer(self)
        self.walk_timer.setInterval(16)
        self.walk_timer.timeout.connect(self._walk_tick)
        self.canvas.changed.connect(self._on_canvas_changed)

        self._build_ui()
        self._on_algo_changed()
        QShortcut(QKeySequence(Qt.Key_Space), self, activated=self.toggle)

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        self.algo_box = QComboBox()
        self.algo_box.addItems(list(ALGORITHMS))
        self.algo_box.setCursor(Qt.PointingHandCursor)
        self.algo_box.currentIndexChanged.connect(self._on_algo_changed)
        self.speed_selector = SpeedSelector(default=1.0)

        self.btn_run = make_button("Lancer", primary=True, tooltip="Lancer / mettre en pause (Espace)")
        self.btn_step = make_button("Pas à pas", tooltip="Avancer d'une seule case")
        self.btn_walk = make_button(
            "Parcourir le chemin",
            tooltip=f"Un coureur suit le chemin : 1 case = 1 s, une case de boue = {MUD_COST} s",
        )
        self.btn_run.clicked.connect(self.toggle)
        self.btn_step.clicked.connect(self.step_once)
        self.btn_walk.clicked.connect(self.start_walk)

        self.btn_maze = make_button("Labyrinthe", tooltip="Générer un labyrinthe aléatoire")
        self.btn_walls = make_button("Murs aléatoires")
        self.btn_mud = make_button("Boue", tooltip=f"Ajouter des taches de boue (coût {MUD_COST})")
        self.btn_clear_path = make_button("Effacer le chemin")
        self.btn_clear_all = make_button("Tout effacer")
        self.btn_maze.clicked.connect(self.make_maze)
        self.btn_walls.clicked.connect(self.make_random_walls)
        self.btn_mud.clicked.connect(self.make_mud)
        self.btn_clear_path.clicked.connect(self.reset_search)
        self.btn_clear_all.clicked.connect(self.clear_all)

        top = make_card()
        row = QHBoxLayout(top)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(22)
        row.addWidget(labeled("Algorithme", self.algo_box))
        row.addWidget(labeled("Vitesse", self.speed_selector))
        row.addStretch(1)
        row.addWidget(self.btn_walk)
        row.addWidget(self.btn_step)
        row.addWidget(self.btn_run)

        tools = QHBoxLayout()
        tools.setSpacing(8)
        for button in (self.btn_maze, self.btn_walls, self.btn_mud):
            tools.addWidget(button)
        tools.addStretch(1)
        tools.addWidget(self.btn_clear_path)
        tools.addWidget(self.btn_clear_all)

        self.t_explored = StatTile("Cases explorées")
        self.t_length = StatTile("Longueur du chemin")
        self.t_time = StatTile("Temps de trajet", with_bar=True)
        self.t_efficiency = StatTile("Efficacité")

        self.info_label = QLabel()
        self.info_label.setObjectName("muted")
        self.rank_label = QLabel()
        self.rank_label.setTextFormat(Qt.RichText)
        help_label = QLabel(
            "Clic gauche : mur  ·  Ctrl + clic : boue  ·  Clic droit : effacer  ·  "
            "Glissez A et B pour les déplacer  ·  Espace : lancer / pause"
        )
        help_label.setObjectName("muted")
        legend = QLabel(
            f"<span style='color:{theme.ACCENT}'>■</span> exploré &nbsp; "
            f"<span style='color:{theme.CELL_FRONTIER}'>■</span> frontière &nbsp; "
            f"<span style='color:{theme.CELL_PATH}'>■</span> chemin &nbsp; "
            f"<span style='color:{theme.CELL_MUD}'>■</span> boue (×{MUD_COST})"
        )
        legend.setObjectName("muted")

        info_row = QHBoxLayout()
        info_row.addWidget(self.info_label)
        info_row.addStretch(1)
        info_row.addWidget(legend)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(top)
        layout.addLayout(tools)
        layout.addWidget(self.canvas, 1)
        layout.addLayout(stats_row([self.t_explored, self.t_length, self.t_time, self.t_efficiency]))
        layout.addLayout(info_row)
        layout.addWidget(help_label)
        layout.addWidget(self.rank_label)

    # --------------------------------------------------------- recherche
    def _make_generator(self):
        algo = ALGORITHMS[self.algo_box.currentText()]
        return algo.func(self.grid, self.canvas.start, self.canvas.goal)

    def reset_search(self) -> None:
        self.timer.stop()
        self._stop_walk()
        self._gen = None
        self._acc = 0.0
        self._optimal = None
        self.state = "idle"
        c = self.canvas
        c.visited.clear()
        c.frontier.clear()
        c.path = []
        c.path_set = set()
        c.path_index = {}
        c.pulse = False
        self._sync_ui()

    def toggle(self) -> None:
        if self.state == "running":
            self.state = "paused"
            self.timer.stop()
        else:
            if self.state in ("idle", "done"):
                self.reset_search()
                self._gen = self._make_generator()
            self.state = "running"
            self.canvas.pulse = True
            self._clock.restart()
            self.timer.start()
        self._sync_ui()

    def pause(self) -> None:
        if self.state == "running":
            self.toggle()

    def step_once(self) -> None:
        if self.state == "running":
            self.state = "paused"
            self.timer.stop()
        elif self.state in ("idle", "done"):
            self.reset_search()
            self._gen = self._make_generator()
            self.state = "paused"
        self.canvas.pulse = True
        self.advance(1)

    def advance(self, count: int = 1) -> None:
        """Explore ``count`` cases (les ajouts à la frontière ne comptent pas : ils sont instantanés)."""
        if self._gen is None:
            return
        c = self.canvas
        budget = count
        exhausted = False
        last_visit: Optional[Cell] = None
        path_grew = False
        while budget > 0:
            try:
                event = next(self._gen)
            except StopIteration:
                exhausted = True
                break
            if event.kind == FRONTIER:
                if event.cell not in c.visited:
                    c.frontier.add(event.cell)
                continue
            if event.kind == VISIT:
                c.visited[event.cell] = len(c.visited)
                c.frontier.discard(event.cell)
                last_visit = event.cell
            elif event.kind == PATH:
                c.path_index[event.cell] = len(c.path)
                c.path.append(event.cell)
                c.path_set.add(event.cell)
                path_grew = True
            budget -= 1
        self._play_exploration_sound(last_visit, path_grew)
        if exhausted:
            self._finish()
        else:
            self._sync_ui()

    def _play_exploration_sound(self, last_visit: Optional[Cell], path_grew: bool) -> None:
        if self.sound is None or self._instant:
            return
        c = self.canvas
        if path_grew:  # arpège ascendant pendant le tracé du chemin
            reach = max(manhattan(c.start, c.goal), 1)
            self.sound.play("bell", len(c.path) / reach)
        elif last_visit is not None:  # plus on s'approche de l'arrivée, plus la note monte
            reach = max(manhattan(c.start, c.goal), 1)
            self.sound.play("soft", 1.0 - manhattan(last_visit, c.goal) / reach)

    def _tick(self) -> None:
        dt = min(self._clock.restart() / 1000.0, 0.1)
        self._acc += BASE_RATE * self.speed_selector.value * dt
        count = int(self._acc)
        self._acc -= count
        if count:
            self.advance(count)

    def _finish(self) -> None:
        self.timer.stop()
        self._gen = None
        self.state = "done"
        c = self.canvas
        c.pulse = False
        self._optimal = self._compute_optimal()
        self._scores[self.algo_box.currentText()] = (
            bool(c.path),
            path_cost(self.grid, c.path) if c.path else 0,
            len(c.visited),
        )
        if not self._instant:
            if len(c.path) >= 2:
                self.start_walk()
            elif self.sound is not None:
                self.sound.jingle("fail")
        self._sync_ui()

    def _compute_optimal(self) -> Optional[int]:
        """Coût du meilleur chemin possible (référence pour l'efficacité)."""
        c = self.canvas
        if not c.path:
            return None
        if self.algo_box.currentText() in ("A*", "Dijkstra"):  # déjà optimaux
            return path_cost(self.grid, c.path)
        events = ALGORITHMS["Dijkstra"].func(self.grid, c.start, c.goal)
        best = [e.cell for e in events if e.kind == PATH]
        return path_cost(self.grid, best) if best else None

    def run_instant(self) -> None:
        """Relance l'algorithme sans animation (mode « résultat en direct »)."""
        self.reset_search()
        self._instant = True
        try:
            self._gen = self._make_generator()
            self.advance(10**9)
        finally:
            self._instant = False

    # --------------------------------------------------------------- coureur
    def start_walk(self) -> None:
        """Un coureur suit le chemin : 1 case = 1 s, une case de boue = 5 s."""
        c = self.canvas
        if self.state != "done" or len(c.path) < 2:
            return
        self._stop_walk()
        self.walking = True
        self._walk_idx = 0
        self._walk_frac = 0.0
        self._walk_time = 0.0
        c.walk_idx = 0
        c.walker = (float(c.path[0][0]), float(c.path[0][1]))
        self._walk_clock.restart()
        self.walk_timer.start()
        self._sync_ui()

    def _stop_walk(self) -> None:
        self.walk_timer.stop()
        self.walking = False
        self._walk_time = None
        self._walk_idx = 0
        self._walk_frac = 0.0
        self.canvas.walker = None
        self.canvas.walk_idx = -1

    def _walk_tick(self) -> None:
        dt = min(self._walk_clock.restart() / 1000.0, 0.1)
        self._walk_advance(dt * self.speed_selector.value / WALK_UNIT)

    def _walk_advance(self, seconds: float) -> None:
        """Fait avancer le coureur de ``seconds`` secondes de trajet (pas de temps réel)."""
        c = self.canvas
        path = c.path
        if not self.walking or len(path) < 2:
            return
        entered: Optional[Cell] = None
        while seconds > 1e-9 and self._walk_idx < len(path) - 1:
            nxt = path[self._walk_idx + 1]
            cost = self.grid.cost(nxt)
            remaining = cost * (1.0 - self._walk_frac)
            if seconds >= remaining:
                seconds -= remaining
                self._walk_time += remaining
                self._walk_idx += 1
                self._walk_frac = 0.0
                entered = nxt
            else:
                self._walk_frac += seconds / cost
                self._walk_time += seconds
                seconds = 0.0

        arrived = self._walk_idx >= len(path) - 1
        c.walk_idx = self._walk_idx
        if arrived:
            c.walker = None
        else:
            a, b = path[self._walk_idx], path[self._walk_idx + 1]
            f = self._walk_frac
            c.walker = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)

        if self.sound is not None and entered is not None and not arrived:
            progress = self._walk_idx / (len(path) - 1)
            if self.grid.cost(entered) > 1:  # la boue fait un bruit sourd
                self.sound.play("pluck", 0.02)
            else:
                self.sound.play("soft", 0.25 + 0.5 * progress)
        if arrived:
            self.walk_timer.stop()
            self.walking = False
            if self.sound is not None:
                self.sound.jingle("win")
        self._sync_ui()

    # ------------------------------------------------------------ réactions
    def _on_canvas_changed(self, endpoints_moved: bool) -> None:
        self._scores.clear()  # le classement ne vaut que pour une grille donnée
        if self.state == "done":
            self.run_instant()  # glisser un mur ou A/B met le résultat à jour en direct
        elif self.state in ("running", "paused") and endpoints_moved:
            self.reset_search()
        else:
            self._sync_ui()

    def _on_algo_changed(self) -> None:
        self.info_label.setText(ALGORITHMS[self.algo_box.currentText()].blurb)
        if self.state == "done":
            self.run_instant()  # comparer deux algorithmes d'un clic
        elif self.state != "idle":
            self.reset_search()
        self._sync_ui()

    # --------------------------------------------------------------- outils
    def _grid_edited(self) -> None:
        self._scores.clear()
        self.reset_search()

    def make_maze(self) -> None:
        self.grid.walls = generate_maze(ROWS, COLS)
        self.grid.weights = {}
        self.canvas.start, self.canvas.goal = maze_endpoints(ROWS, COLS)
        self._grid_edited()

    def make_random_walls(self) -> None:
        self.grid.walls = random_walls(ROWS, COLS, avoid=[self.canvas.start, self.canvas.goal])
        for cell in self.grid.walls:
            self.grid.weights.pop(cell, None)
        self._grid_edited()

    def make_mud(self) -> None:
        mud = random_mud(ROWS, COLS, self.grid.walls)
        for cell in (self.canvas.start, self.canvas.goal):
            mud.pop(cell, None)
        self.grid.weights = mud
        self._grid_edited()

    def clear_all(self) -> None:
        self.grid.clear()
        self.canvas.start, self.canvas.goal = DEFAULT_START, DEFAULT_GOAL
        self._grid_edited()

    # ----------------------------------------------------------------- infos
    def _sync_ui(self) -> None:
        text = {"idle": "Lancer", "running": "Pause", "paused": "Reprendre", "done": "Relancer"}
        self.btn_run.setText(text[self.state])
        self.btn_walk.setEnabled(self.state == "done" and len(self.canvas.path) >= 2)
        self._update_tiles()
        self._update_ranking()
        self.canvas.update()

    def _update_tiles(self) -> None:
        c, g = self.canvas, self.grid
        free = g.rows * g.cols - len(g.walls)
        explored = len(c.visited)
        self.t_explored.set(
            fmt_int(explored),
            f"{round(100 * explored / free)} % des cases libres" if free else "",
        )

        if not c.path:
            failed = self.state == "done"
            self.t_length.set("—", "aucun chemin" if failed else "", color=theme.DANGER if failed else None)
            self.t_time.set("—", "")
            self.t_efficiency.set("—", "")
            return

        cost = path_cost(g, c.path)
        steps = len(c.path) - 1
        mud = sum(1 for cell in c.path[1:] if cell in g.weights)
        self.t_length.set(
            f"{steps} pas",
            f"dont {mud} case{'s' if mud > 1 else ''} de boue" if mud else "aucune boue traversée",
        )

        if self._walk_time is None:
            self.t_time.set(fmt_seconds(cost), f"1 case = 1 s · boue = {MUD_COST} s")
        elif self.walking:
            self.t_time.set(fmt_seconds(self._walk_time), f"sur {cost} s", progress=self._walk_time / max(cost, 1))
        else:
            self.t_time.set(fmt_seconds(cost), "arrivé !", progress=1.0, color=theme.OK)

        if self._optimal is not None and cost > 0:
            efficiency = self._optimal / cost
            perfect = efficiency >= 0.9999
            self.t_efficiency.set(
                f"{round(100 * efficiency)} %",
                "chemin optimal" if perfect else f"optimal : {self._optimal} s",
                color=theme.OK if perfect else theme.WARN,
            )
        else:
            self.t_efficiency.set("—", "")

    def _update_ranking(self) -> None:
        ordered = sorted(self._scores.items(), key=lambda item: (not item[1][0], item[1][1], item[1][2]))
        entries = []
        for name, (found, cost, explored) in ordered:
            detail = f"{cost} s · {explored} cases" if found else "aucun chemin"
            entries.append((name, detail))
        self.rank_label.setText(
            ranking_html(
                entries,
                "Lancez plusieurs algorithmes sur la même grille pour les comparer "
                "(temps de trajet, puis nombre de cases explorées).",
                limit=5,
            )
        )
