# AlgoVis

Visualiseur interactif d'**algorithmes de tri** et de **recherche de chemin**, en Python avec PySide6 (Qt).
Regardez chaque algorithme comparer, échanger et explorer en direct, et comparez-les sur le même problème.

![Algorithmes de tri](docs/sorting.png)
![Recherche de chemin](docs/pathfinding.png)

## Fonctionnalités

**Tris** : à bulles, par insertion, par sélection, de Shell, fusion, rapide, par tas.
- Taille du tableau (10 à 300) et vitesse réglables, pas à pas, pause/reprise (`Espace`)
- Compteurs de comparaisons, d'échanges et d'écritures
- « Même tableau » pour rejouer un autre algorithme sur le même mélange
- Complexités (meilleur cas, moyen, pire cas, mémoire, stabilité) affichées pour chaque algorithme

**Recherche de chemin** : A\*, Dijkstra, BFS, DFS, glouton (best-first).
- Grille éditable à la souris : **clic gauche** = mur, **Ctrl + clic** = boue (coût 5), **clic droit** = effacer
- Départ **A** et arrivée **B** déplaçables par glisser-déposer
- Générateurs de labyrinthe, de murs aléatoires et de taches de boue
- Une fois un chemin trouvé, modifier la grille ou changer d'algorithme met le résultat à jour **instantanément**, ce qui permet de comparer A\* et Dijkstra d'un clic
- Statistiques : cases explorées, longueur et coût du chemin

## Installation

```bash
git clone https://github.com/<votre-compte>/algo-visualizer.git
cd algo-visualizer
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Python 3.9 ou plus récent. Une fois installé avec `pip install -e .`, la commande `algovis` lance aussi l'application.

## Architecture

```
algovis/
├── algorithms/        # logique pure, sans interface : testable seule
│   ├── sorting.py       # chaque tri est un générateur de Step
│   └── pathfinding.py   # chaque recherche est un générateur d'Event
└── ui/                # PySide6
    ├── sorting_tab.py
    ├── pathfinding_tab.py
    ├── theme.py         # palette et feuille de style
    └── main_window.py
```

Le principe clé : **chaque algorithme est un générateur Python** qui émet une étape à chaque opération élémentaire (`yield Step(COMPARE, i, j)`).
L'interface consomme simplement ce générateur au rythme voulu, ce qui donne gratuitement la pause, le pas à pas et le réglage de vitesse, sans mélanger algorithme et affichage.

### Ajouter un algorithme

1. Écrivez un générateur dans `algorithms/sorting.py` (ou `pathfinding.py`) qui émet des `Step` (ou des `Event`).
2. Ajoutez-le au dictionnaire `ALGORITHMS` en bas du fichier.

Il apparaît alors automatiquement dans l'interface, et les tests paramétrés le couvrent dès qu'il figure dans le catalogue.

## Tests

```bash
pip install -e ".[dev]"
QT_QPA_PLATFORM=offscreen python -m pytest
```

Les tests vérifient que chaque tri trie correctement (cas vide, doublons, inversé...), que les chemins sont valides et optimaux quand l'algorithme le garantit, que A\* explore moins de cases que Dijkstra, et que l'interface fonctionne en mode hors écran.

Pour régénérer les captures du README : `python scripts/make_screenshots.py`.

## Idées pour la suite

- Export de l'animation en GIF
- Tri par comptage / radix, et algorithmes bidirectionnels
- Déplacements en diagonale, grilles plus grandes
- Mode « course » : deux algorithmes côte à côte

## Licence

MIT
