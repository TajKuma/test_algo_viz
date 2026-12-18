# AlgoVis

Visualiseur interactif d'**algorithmes de tri** et de **recherche de chemin**, en Python avec PySide6 (Qt).
Regardez chaque algorithme comparer, échanger et explorer en direct, **écoutez-le travailler**, et comparez-les sur le même problème.

![Algorithmes de tri](docs/sorting.png)
![Recherche de chemin](docs/pathfinding.png)

## Fonctionnalités

**Tris** : à bulles, par insertion, par sélection, de Shell, fusion, rapide, par tas.
- Taille du tableau (10 à 300), pas à pas, pause/reprise (`Espace`)
- Statistiques en direct : comparaisons (et par élément), déplacements, opérations totales face aux repères `n log n` et `n²`, et part d'éléments déjà bien placés
- « Même tableau » pour rejouer un autre algorithme sur le même mélange, avec un **classement** des algorithmes déjà passés
- Un balayage vert en musique quand le tableau est trié

**Recherche de chemin** : A\*, Dijkstra, BFS, DFS, glouton (best-first).
- Grille éditable à la souris : **clic gauche** = mur, **Ctrl + clic** = boue, **clic droit** = effacer
- Départ **A** et arrivée **B** déplaçables par glisser-déposer
- Générateurs de labyrinthe, de murs aléatoires et de taches de boue
- Une fois un chemin trouvé, modifier la grille ou changer d'algorithme met le résultat à jour **instantanément**
- **Un coureur parcourt le chemin** : 1 case = 1 seconde, une case de boue = 5 secondes. Il ralentit visiblement dans la boue et un chrono tourne en direct, ce qui rend le « coût » concret
- Statistiques : cases explorées (et part de la grille), longueur, temps de trajet, et **efficacité** (coût optimal ÷ coût trouvé : BFS, DFS et glouton chutent sous 100 % dès qu'il y a de la boue)
- Classement des algorithmes sur la grille courante (temps de trajet, puis cases explorées)

**Vitesse** : ×0,5 · ×1 · ×2 · ×5 · ×10 · ×100, calée sur le temps réel (indépendante de la puissance de la machine).

**Sons** : chaque opération joue une petite note, dans une gamme pentatonique pour que ça reste mélodieux même à ×100.
- Tri : la hauteur suit la valeur des barres comparées (grave = petite, aiguë = grande), un timbre plus mordant pour les échanges
- Pathfinding : la note monte à mesure que l'exploration se rapproche de l'arrivée, arpège pendant le tracé du chemin, bruit sourd dans la boue, jingle à l'arrivée (ou petite mélodie triste si aucun chemin n'existe)
- Bouton **Son** et volume en haut à droite, touche `M` pour couper. Les notes sont synthétisées à la volée : aucun fichier audio à distribuer. Sans sortie audio, l'application reste simplement silencieuse (variable `ALGOVIS_NO_SOUND=1` pour forcer le silence)

## Installation

```bash
git clone https://github.com/<votre-compte>/algo-visualizer.git
cd algo-visualizer
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Python 3.9 ou plus récent. Il faut le paquet complet `PySide6` (et non `PySide6-Essentials`), car le son utilise QtMultimedia. Une fois installé avec `pip install -e .`, la commande `algovis` lance aussi l'application.

## Architecture

```
algovis/
├── algorithms/        # logique pure, sans interface : testable seule
│   ├── sorting.py       # chaque tri est un générateur de Step
│   └── pathfinding.py   # chaque recherche est un générateur d'Event
├── sound.py           # synthèse des notes + lecture (QSoundEffect)
└── ui/                # PySide6
    ├── sorting_tab.py
    ├── pathfinding_tab.py
    ├── widgets.py       # sélecteur de vitesse, tuiles de stats, classement
    ├── theme.py         # palette et feuille de style
    └── main_window.py
```

Le principe clé : **chaque algorithme est un générateur Python** qui émet une étape à chaque opération élémentaire (`yield Step(COMPARE, i, j)`).
L'interface consomme simplement ce générateur au rythme voulu, ce qui donne gratuitement la pause, le pas à pas et les presets de vitesse, sans mélanger algorithme et affichage. Les sons se branchent au même endroit : la dernière étape consommée à chaque image décide de la note.

### Ajouter un algorithme

1. Écrivez un générateur dans `algorithms/sorting.py` (ou `pathfinding.py`) qui émet des `Step` (ou des `Event`).
2. Ajoutez-le au dictionnaire `ALGORITHMS` en bas du fichier.

Il apparaît alors automatiquement dans l'interface, dans le classement, et les tests paramétrés le couvrent dès qu'il figure dans le catalogue.

## Tests

```bash
pip install -e ".[dev]"
QT_QPA_PLATFORM=offscreen python -m pytest
```

Les tests vérifient que chaque tri trie correctement, que les chemins sont valides et optimaux quand l'algorithme le garantit, que le coureur est bien ralenti par la boue, que les notes ont la bonne fréquence et ne « claquent » pas, et que l'interface fonctionne en mode hors écran.

Pour régénérer les captures du README : `python scripts/make_screenshots.py`.

## Idées pour la suite

- Export de l'animation en GIF
- Mode « course » : deux algorithmes côte à côte sur la même grille
- Tri par comptage / radix, algorithmes bidirectionnels, déplacements en diagonale

## Licence

MIT
