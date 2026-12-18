import pytest

from algovis.algorithms.pathfinding import (
    ALGORITHMS,
    MUD_COST,
    PATH,
    VISIT,
    Grid,
    generate_maze,
    maze_endpoints,
    path_cost,
    random_mud,
    random_walls,
)


def _solve(name, grid, start, goal):
    events = list(ALGORITHMS[name].func(grid, start, goal))
    path = [e.cell for e in events if e.kind == PATH]
    visited = [e.cell for e in events if e.kind == VISIT]
    return path, visited


def _assert_valid_path(grid, path, start, goal):
    assert path[0] == start and path[-1] == goal
    for a, b in zip(path, path[1:]):
        assert abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1
    assert not any(c in grid.walls for c in path)


@pytest.mark.parametrize("name", list(ALGORITHMS))
def test_chemin_valide_sur_grille_vide(name):
    grid = Grid(10, 15)
    start, goal = (1, 1), (8, 13)
    path, _ = _solve(name, grid, start, goal)
    _assert_valid_path(grid, path, start, goal)


@pytest.mark.parametrize("name", ["A*", "Dijkstra", "BFS (largeur)"])
def test_longueur_optimale_sur_grille_vide(name):
    grid = Grid(10, 15)
    path, _ = _solve(name, grid, (1, 1), (8, 13))
    assert len(path) - 1 == 7 + 12


@pytest.mark.parametrize("name", list(ALGORITHMS))
def test_pas_de_chemin_si_arrivee_enfermee(name):
    grid = Grid(8, 8)
    goal = (4, 4)
    grid.walls = {(3, 4), (5, 4), (4, 3), (4, 5)}
    path, visited = _solve(name, grid, (0, 0), goal)
    assert path == []
    assert goal not in visited


@pytest.mark.parametrize("name", list(ALGORITHMS))
def test_contourne_un_mur(name):
    grid = Grid(7, 7)
    grid.walls = {(r, 3) for r in range(6)}  # mur vertical avec une ouverture en bas
    path, _ = _solve(name, grid, (0, 0), (0, 6))
    _assert_valid_path(grid, path, (0, 0), (0, 6))


def test_dijkstra_et_astar_trouvent_le_meme_cout_avec_de_la_boue():
    grid = Grid(15, 25)
    grid.walls = random_walls(15, 25, 0.2, avoid=[(1, 1), (13, 23)], seed=3)
    grid.weights = random_mud(15, 25, grid.walls, patches=8, seed=3)
    d, _ = _solve("Dijkstra", grid, (1, 1), (13, 23))
    a, _ = _solve("A*", grid, (1, 1), (13, 23))
    if d:  # la grille aléatoire peut être infranchissable
        assert path_cost(grid, d) == path_cost(grid, a)


def test_dijkstra_evite_la_boue_quand_c_est_rentable():
    grid = Grid(3, 5)
    # Ligne du milieu pleine de boue : il vaut mieux faire le tour.
    for c in range(1, 4):
        grid.weights[(1, c)] = MUD_COST
    path, _ = _solve("Dijkstra", grid, (1, 0), (1, 4))
    assert path_cost(grid, path) < MUD_COST * 3 + 1
    bfs_path, _ = _solve("BFS (largeur)", grid, (1, 0), (1, 4))
    assert len(bfs_path) <= len(path)  # BFS prend le chemin le plus court en pas


def test_astar_explore_moins_que_dijkstra():
    grid = Grid(25, 45)
    _, visited_astar = _solve("A*", grid, (12, 5), (12, 39))
    _, visited_dijkstra = _solve("Dijkstra", grid, (12, 5), (12, 39))
    assert len(visited_astar) < len(visited_dijkstra)


@pytest.mark.parametrize("seed", range(5))
def test_labyrinthe_toujours_resolvable(seed):
    rows, cols = 25, 45
    grid = Grid(rows, cols)
    grid.walls = generate_maze(rows, cols, seed=seed)
    start, goal = maze_endpoints(rows, cols)
    assert start not in grid.walls and goal not in grid.walls
    path, _ = _solve("BFS (largeur)", grid, start, goal)
    _assert_valid_path(grid, path, start, goal)
