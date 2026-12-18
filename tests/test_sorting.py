import random

import pytest

from algovis.algorithms.sorting import ALGORITHMS, SORTED, Step


def _run(algo, data):
    values = list(data)
    steps = list(algo.func(values))
    return values, steps


CASES = {
    "vide": [],
    "un_element": [1],
    "deja_trie": list(range(1, 30)),
    "inverse": list(range(30, 0, -1)),
    "doublons": [3, 1, 3, 2, 1, 2, 3, 3, 1],
    "aleatoire": random.Random(42).sample(range(1, 200), 80),
}


@pytest.mark.parametrize("name", list(ALGORITHMS))
@pytest.mark.parametrize("case", list(CASES))
def test_trie_correctement(name, case):
    data = CASES[case]
    result, _ = _run(ALGORITHMS[name], data)
    assert result == sorted(data)


@pytest.mark.parametrize("name", list(ALGORITHMS))
def test_tous_les_elements_finissent_marques_tries(name):
    data = random.Random(7).sample(range(1, 100), 50)
    _, steps = _run(ALGORITHMS[name], data)
    marked = {s.i for s in steps if s.kind == SORTED}
    assert marked == set(range(len(data)))


@pytest.mark.parametrize("name", list(ALGORITHMS))
def test_les_etapes_sont_valides(name):
    data = random.Random(1).sample(range(1, 60), 25)
    _, steps = _run(ALGORITHMS[name], data)
    assert steps and all(isinstance(s, Step) for s in steps)
    assert all(0 <= s.i < len(data) for s in steps)
    assert all(s.j == -1 or 0 <= s.j < len(data) for s in steps)


def test_le_generateur_est_paresseux():
    values = [5, 4, 3, 2, 1]
    gen = ALGORITHMS["Tri à bulles"].func(values)
    assert values == [5, 4, 3, 2, 1]  # rien n'a bougé avant le premier next()
    next(gen)
    next(gen)
    assert values != [5, 4, 3, 2, 1]
