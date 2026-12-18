"""Onglet « Recherche de chemin » : grille interactive."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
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
    maze_endpoints,
    path_cost,
    random_mud,
    random_walls,
)
from algovis.ui import theme
from algovis.ui.widgets import labeled, make_button, make_card, make_slider

ROWS, COLS = 25, 45  # impairs : requis par le générateur de labyrinthe
DEFAULT_START: Cell = (ROWS // 2, 6)
DEFAULT_GOAL: Cell = (ROWS // 2, COLS - 7)
PULSE_LENGTH = 40  # nombre de cases « encore brillantes » derrière le front d'exploration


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
        self.pulse = False
        self._drag: str | None = None
        self._last: Cell | None = None
        self.setMinimumSize(520, 340)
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

    def cell_at(self, pos: QPointF) -> Cell | None:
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
            return QColor(theme.CELL_PATH)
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


class PathfindingTab(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.grid = Grid(ROWS, COLS)
        self.canvas = GridCanvas(self.grid, DEFAULT_START, DEFAULT_GOAL)
        self.state = "idle"  # idle | running | paused | done
        self._gen = None
        self._acc = 0.0

        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self._tick)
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
        self.speed_slider = make_slider(1, 100, 60)

        self.btn_run = make_button("Lancer", primary=True, tooltip="Lancer / mettre en pause (Espace)")
        self.btn_step = make_button("Pas à pas", tooltip="Avancer d'une seule case")
        self.btn_run.clicked.connect(self.toggle)
        self.btn_step.clicked.connect(self.step_once)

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
        row.setSpacing(18)
        row.addWidget(labeled("Algorithme", self.algo_box))
        row.addWidget(labeled("Vitesse", self.speed_slider))
        row.addStretch(1)
        row.addWidget(self.btn_step)
        row.addWidget(self.btn_run)

        tools = QHBoxLayout()
        tools.setSpacing(8)
        for button in (self.btn_maze, self.btn_walls, self.btn_mud):
            tools.addWidget(button)
        tools.addStretch(1)
        tools.addWidget(self.btn_clear_path)
        tools.addWidget(self.btn_clear_all)

        self.info_label = QLabel()
        self.info_label.setObjectName("muted")
        self.stats_label = QLabel()
        self.stats_label.setObjectName("stats")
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

        footer = QHBoxLayout()
        footer.addWidget(self.stats_label)
        footer.addStretch(1)
        footer.addWidget(legend)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(top)
        layout.addLayout(tools)
        layout.addWidget(self.canvas, 1)
        layout.addWidget(self.info_label)
        layout.addWidget(help_label)
        layout.addLayout(footer)

    # --------------------------------------------------------- recherche
    def _make_generator(self):
        algo = ALGORITHMS[self.algo_box.currentText()]
        return algo.func(self.grid, self.canvas.start, self.canvas.goal)

    def reset_search(self) -> None:
        self.timer.stop()
        self._gen = None
        self._acc = 0.0
        self.state = "idle"
        c = self.canvas
        c.visited.clear()
        c.frontier.clear()
        c.path = []
        c.path_set = set()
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
        """Consomme ``count`` événements de l'algorithme courant."""
        if self._gen is None:
            return
        c = self.canvas
        for _ in range(count):
            try:
                event = next(self._gen)
            except StopIteration:
                self._finish()
                return
            if event.kind == VISIT:
                c.visited[event.cell] = len(c.visited)
                c.frontier.discard(event.cell)
            elif event.kind == FRONTIER:
                if event.cell not in c.visited:
                    c.frontier.add(event.cell)
            elif event.kind == PATH:
                c.path.append(event.cell)
                c.path_set.add(event.cell)
        self._sync_ui()

    def _tick(self) -> None:
        # ~12 à ~1 900 événements par seconde (échelle exponentielle).
        self._acc += 0.2 * 10 ** (self.speed_slider.value() / 100 * 2.3)
        count = int(self._acc)
        self._acc -= count
        if count:
            self.advance(count)

    def _finish(self) -> None:
        self.timer.stop()
        self._gen = None
        self.state = "done"
        self.canvas.pulse = False
        self._sync_ui()

    def run_instant(self) -> None:
        """Relance l'algorithme sans animation (mode « résultat en direct »)."""
        self.reset_search()
        self._gen = self._make_generator()
        self.advance(10**9)

    # ------------------------------------------------------------ réactions
    def _on_canvas_changed(self, endpoints_moved: bool) -> None:
        if self.state == "done":
            self.run_instant()  # glisser un mur ou A/B met le résultat à jour en direct
        elif self.state in ("running", "paused") and endpoints_moved:
            self.reset_search()

    def _on_algo_changed(self) -> None:
        self.info_label.setText(ALGORITHMS[self.algo_box.currentText()].blurb)
        if self.state == "done":
            self.run_instant()  # comparer deux algorithmes d'un clic
        elif self.state != "idle":
            self.reset_search()
        self._sync_ui()

    # --------------------------------------------------------------- outils
    def make_maze(self) -> None:
        self.grid.walls = generate_maze(ROWS, COLS)
        self.grid.weights = {}
        self.canvas.start, self.canvas.goal = maze_endpoints(ROWS, COLS)
        self.reset_search()

    def make_random_walls(self) -> None:
        self.grid.walls = random_walls(
            ROWS, COLS, avoid=[self.canvas.start, self.canvas.goal]
        )
        for cell in self.grid.walls:
            self.grid.weights.pop(cell, None)
        self.reset_search()

    def make_mud(self) -> None:
        mud = random_mud(ROWS, COLS, self.grid.walls)
        for cell in (self.canvas.start, self.canvas.goal):
            mud.pop(cell, None)
        self.grid.weights = mud
        self.reset_search()

    def clear_all(self) -> None:
        self.grid.clear()
        self.canvas.start, self.canvas.goal = DEFAULT_START, DEFAULT_GOAL
        self.reset_search()

    # ----------------------------------------------------------------- infos
    def _sync_ui(self) -> None:
        text = {"idle": "Lancer", "running": "Pause", "paused": "Reprendre", "done": "Relancer"}
        self.btn_run.setText(text[self.state])
        c = self.canvas
        parts = [f"Cases explorées : {len(c.visited)}"]
        if c.path:
            parts.append(f"Longueur : {len(c.path) - 1} pas")
            parts.append(f"Coût : {path_cost(self.grid, c.path)}")
        elif self.state == "done":
            parts.append("✘ Aucun chemin")
        self.stats_label.setText("     ".join(parts))
        c.update()
