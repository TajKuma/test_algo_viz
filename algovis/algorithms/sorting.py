"""Algorithmes de tri écrits sous forme de générateurs.

Chaque algorithme modifie la liste *en place* et émet un :class:`Step` à chaque
opération élémentaire (comparaison, échange, écriture...). L'interface n'a plus
qu'à consommer le générateur à la vitesse voulue pour animer le tri.

Ce module ne dépend d'aucune bibliothèque graphique : il se teste tout seul.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, Iterator, List

COMPARE = "compare"  # deux éléments sont comparés (i, j)
SWAP = "swap"  # deux éléments sont échangés (i, j)
WRITE = "write"  # l'élément i vient d'être écrit (tri fusion)
PIVOT = "pivot"  # l'élément i est choisi comme pivot (tri rapide)
SORTED = "sorted"  # l'élément i est à sa place définitive


@dataclass(frozen=True)
class Step:
    """Une opération élémentaire émise par un algorithme de tri."""

    kind: str
    i: int
    j: int = -1


SortGen = Iterator[Step]


# --------------------------------------------------------------------------- #
# Tris quadratiques
# --------------------------------------------------------------------------- #
def bubble_sort(a: List[int]) -> SortGen:
    n = len(a)
    for end in range(n - 1, 0, -1):
        swapped = False
        for i in range(end):
            yield Step(COMPARE, i, i + 1)
            if a[i] > a[i + 1]:
                a[i], a[i + 1] = a[i + 1], a[i]
                swapped = True
                yield Step(SWAP, i, i + 1)
        yield Step(SORTED, end)
        if not swapped:  # déjà trié : on s'arrête plus tôt
            for k in range(end):
                yield Step(SORTED, k)
            return
    if n:
        yield Step(SORTED, 0)


def insertion_sort(a: List[int]) -> SortGen:
    n = len(a)
    for i in range(1, n):
        j = i
        while j > 0:
            yield Step(COMPARE, j - 1, j)
            if a[j - 1] > a[j]:
                a[j - 1], a[j] = a[j], a[j - 1]
                yield Step(SWAP, j - 1, j)
                j -= 1
            else:
                break
    for k in range(n):
        yield Step(SORTED, k)


def selection_sort(a: List[int]) -> SortGen:
    n = len(a)
    for i in range(n):
        smallest = i
        for j in range(i + 1, n):
            yield Step(COMPARE, smallest, j)
            if a[j] < a[smallest]:
                smallest = j
        if smallest != i:
            a[i], a[smallest] = a[smallest], a[i]
            yield Step(SWAP, i, smallest)
        yield Step(SORTED, i)


# --------------------------------------------------------------------------- #
# Tris « diviser pour régner » et variantes
# --------------------------------------------------------------------------- #
def merge_sort(a: List[int]) -> SortGen:
    yield from _merge_sort(a, 0, len(a) - 1)
    for k in range(len(a)):
        yield Step(SORTED, k)


def _merge_sort(a: List[int], lo: int, hi: int) -> SortGen:
    if lo >= hi:
        return
    mid = (lo + hi) // 2
    yield from _merge_sort(a, lo, mid)
    yield from _merge_sort(a, mid + 1, hi)

    left, right = a[lo : mid + 1], a[mid + 1 : hi + 1]
    i = j = 0
    k = lo
    while i < len(left) and j < len(right):
        yield Step(COMPARE, lo + i, mid + 1 + j)
        if left[i] <= right[j]:
            a[k] = left[i]
            i += 1
        else:
            a[k] = right[j]
            j += 1
        yield Step(WRITE, k)
        k += 1
    while i < len(left):
        a[k] = left[i]
        i += 1
        yield Step(WRITE, k)
        k += 1
    while j < len(right):
        a[k] = right[j]
        j += 1
        yield Step(WRITE, k)
        k += 1


def quick_sort(a: List[int]) -> SortGen:
    """Tri rapide (partition de Lomuto), sans récursion pour éviter tout débordement."""
    stack = [(0, len(a) - 1)]
    while stack:
        lo, hi = stack.pop()
        if lo >= hi:
            if lo == hi:
                yield Step(SORTED, lo)
            continue
        yield Step(PIVOT, hi)
        pivot = a[hi]
        store = lo
        for j in range(lo, hi):
            yield Step(COMPARE, j, hi)
            if a[j] < pivot:
                if store != j:
                    a[store], a[j] = a[j], a[store]
                    yield Step(SWAP, store, j)
                store += 1
        if store != hi:
            a[store], a[hi] = a[hi], a[store]
            yield Step(SWAP, store, hi)
        yield Step(SORTED, store)
        stack.append((lo, store - 1))
        stack.append((store + 1, hi))


def _sift_down(a: List[int], root: int, end: int) -> SortGen:
    while True:
        child = 2 * root + 1
        if child > end:
            return
        if child + 1 <= end:
            yield Step(COMPARE, child, child + 1)
            if a[child] < a[child + 1]:
                child += 1
        yield Step(COMPARE, root, child)
        if a[root] < a[child]:
            a[root], a[child] = a[child], a[root]
            yield Step(SWAP, root, child)
            root = child
        else:
            return


def heap_sort(a: List[int]) -> SortGen:
    n = len(a)
    for start in range(n // 2 - 1, -1, -1):
        yield from _sift_down(a, start, n - 1)
    for end in range(n - 1, 0, -1):
        a[0], a[end] = a[end], a[0]
        yield Step(SWAP, 0, end)
        yield Step(SORTED, end)
        yield from _sift_down(a, 0, end - 1)
    if n:
        yield Step(SORTED, 0)


def shell_sort(a: List[int]) -> SortGen:
    n = len(a)
    gap = n // 2
    while gap > 0:
        for i in range(gap, n):
            j = i
            while j >= gap:
                yield Step(COMPARE, j - gap, j)
                if a[j - gap] > a[j]:
                    a[j - gap], a[j] = a[j], a[j - gap]
                    yield Step(SWAP, j - gap, j)
                    j -= gap
                else:
                    break
        gap //= 2
    for k in range(n):
        yield Step(SORTED, k)


# --------------------------------------------------------------------------- #
# Catalogue utilisé par l'interface
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class SortAlgorithm:
    name: str
    func: Callable[[List[int]], SortGen]
    best: str
    average: str
    worst: str
    space: str
    stable: bool

    @property
    def summary(self) -> str:
        stable = "stable" if self.stable else "non stable"
        return (
            f"Meilleur cas {self.best}  ·  Moyen {self.average}  ·  "
            f"Pire cas {self.worst}  ·  Mémoire {self.space}  ·  {stable}"
        )


ALGORITHMS: Dict[str, SortAlgorithm] = {
    algo.name: algo
    for algo in (
        SortAlgorithm("Tri à bulles", bubble_sort, "O(n)", "O(n²)", "O(n²)", "O(1)", True),
        SortAlgorithm("Tri par insertion", insertion_sort, "O(n)", "O(n²)", "O(n²)", "O(1)", True),
        SortAlgorithm("Tri par sélection", selection_sort, "O(n²)", "O(n²)", "O(n²)", "O(1)", False),
        SortAlgorithm("Tri de Shell", shell_sort, "O(n log n)", "~O(n^1,5)", "O(n²)", "O(1)", False),
        SortAlgorithm("Tri fusion", merge_sort, "O(n log n)", "O(n log n)", "O(n log n)", "O(n)", True),
        SortAlgorithm("Tri rapide", quick_sort, "O(n log n)", "O(n log n)", "O(n²)", "O(log n)", False),
        SortAlgorithm("Tri par tas", heap_sort, "O(n log n)", "O(n log n)", "O(n log n)", "O(1)", False),
    )
}
