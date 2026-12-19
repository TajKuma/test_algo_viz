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
- **Un coureur parcourt le chemin** (purement visuel) : il ralentit visiblement dans la boue, ce qui rend le « coût » concret
- Statistiques : cases explorées (et part de la grille), longueur du chemin (**pas** et **coût**), et **efficacité** (coût optimal ÷ coût trouvé : BFS, DFS et glouton chutent sous 100 % dès qu'il y a de la boue)
- Classement des algorithmes sur la grille courante (coût du chemin, puis cases explorées)

**Vitesse** : curseur continu à échelle exponentielle, de 2 op/s (on suit chaque geste) à 20 000 op/s (quasi instantané), calé sur le temps réel (indépendant de la puissance de la machine et du nombre d'images par seconde). Le changement s'applique immédiatement, sans perdre ni sauter d'étape ; le pas à pas ne dépend pas de la vitesse.

**Sons** : chaque opération joue une petite note, dans une gamme pentatonique pour que ça reste mélodieux même à ×100.
- Tri : la hauteur suit la valeur des barres comparées (grave = petite, aiguë = grande), un timbre plus mordant pour les échanges
- Pathfinding : la note monte à mesure que l'exploration se rapproche de l'arrivée, arpège pendant le tracé du chemin, bruit sourd dans la boue, jingle à l'arrivée (ou petite mélodie triste si aucun chemin n'existe)
- **Son musical** : la mélodie suit la gamme de la mineur sur une grille d'accords (Am - F - C - G), avance par petits intervalles vers la hauteur visée (valeur des barres en tri, proximité de l'arrivée en pathfinding), avec une basse à chaque mesure et des jingles pour les événements importants. Le rythme est fixé par un métronome indépendant de la vitesse de visualisation : à ×100, il n'y a pas plus de notes qu'à ×1.
- Bouton **Son** et volume en haut à droite, touche `M` pour couper. Les notes sont synthétisées à la volée : aucun fichier audio à distribuer. Sans sortie audio, l'application reste simplement silencieuse (variable `ALGOVIS_NO_SOUND=1` pour forcer le silence)

## Mode Aventure

Bouton **Aventure** en haut de la fenêtre (le **Laboratoire** reste accessible séparément).

- **4 mondes, 20 niveaux** : Vallée de l'Éveil (tutoriel : BFS, DFS, glouton, énergie), Marais de Dijkstra, Cimes de l'Heuristique (A*), Cité des Livraisons. Chaque monde se termine par un **mini-boss** qui réévalue ses leçons ; le dernier est le **boss final**. Missions de pathfinding (terrains à coûts, énergie limitée, zones dangereuses, étapes dont il faut choisir l'ordre, labyrinthes sous contrainte), défis « choisir le bon algorithme » et « prédire le chemin ».
- **Étoiles = compréhension** : 0 = échec, 1 = arrivé sans maîtrise, 2 = bonne base, 3 = leçon comprise. Les critères (qualité du chemin, algorithme qui garantit l'optimum, exploration économe, zones dangereuses évitées, questions avant la mission…) sont visibles dans le panneau de gauche. Jamais la vitesse de calcul.
- **Allure imposée** : chaque niveau a sa durée (6 à 10 s selon la longueur du trajet) et sa propre petite musique.
- **Colis du jour** : un colis à livrer sur un terrain nouveau chaque jour (marais, rivière, zone toxique, chantier, forêt, labyrinthe…), identique pour tous les joueurs ce jour-là. Prime à la première livraison, bonus par étoile, série de jours consécutifs.
- **Progression** : colis livrés et perdus, titre de livreur selon les colis livrés, pièces gagnées à chaque progrès (rejouer ne rapporte presque rien). Les pièces se dépensent dans la **boutique** pour personnaliser Volt (carrosserie, yeux, accessoire).
- **Pédagogie** : l'écran de fin affiche une courte leçon ; les explications sont calculées sur la partie réelle (coût comparé à l'optimum, cases explorées par A* contre Dijkstra, ordre de visite idéal…). Les propriétés des algorithmes ne sont pas simplifiées : BFS n'est optimal qu'à coûts uniformes, le glouton n'a aucune garantie, A* est optimal avec une heuristique admissible.
- **Sauvegarde** locale dans `~/.algovis/progress.json` (variable `ALGOVIS_SAVE_DIR` pour changer le dossier).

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
├── animation.py       # moteur de cadence : curseur -> opérations/s, Pacer (Python pur)
├── music.py           # composition : gamme, accords, mélodie (Python pur)
├── sound.py           # synthèse des notes + métronome + lecture (QSoundEffect)
├── game/              # logique du mode Aventure, sans interface
│   ├── terrain.py, mapgen.py, levels.py   # cartes et campagne (20 niveaux validés)
│   ├── daily.py, shop.py                  # colis du jour (par date), boutique de Volt
│   ├── rules.py       # tentative, énergie, étoiles, coureur, explications
│   ├── quiz.py, progress.py               # défis de savoir, progression et sauvegarde
└── ui/                # PySide6
    ├── sorting_tab.py, pathfinding_tab.py # laboratoire
    ├── adventure/     # carte des mondes, mission, plateau, résultats, boutique, dessin de Volt
    ├── widgets.py     # curseur de vitesse, tuiles de stats, classement
    ├── theme.py       # palette et feuille de style
    └── main_window.py
```

Le principe clé : **chaque algorithme est un générateur Python** qui émet une étape à chaque opération élémentaire (`yield Step(COMPARE, i, j)`).
L'interface consomme simplement ce générateur au rythme voulu, ce qui donne gratuitement la pause, le pas à pas et le réglage de vitesse, sans mélanger algorithme et affichage. Les sons se branchent au même endroit : les opérations de chaque image sont signalées au compositeur, qui décide des notes au rythme de son propre métronome.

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
