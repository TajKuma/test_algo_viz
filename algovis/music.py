"""Composition : transforme l'activité d'un algorithme en mélodie.

Python pur, déterministe (graine fixe) : testable sans Qt ni carte son.

Principe
--------
* Les algorithmes ne jouent jamais une note par opération. Ils **signalent** leur
  activité (``feed``) : une hauteur souhaitée (0 grave -> 1 aigu), un poids (nombre
  d'opérations) et un type d'action.
* Un **métronome** indépendant de la vitesse d'exécution découpe le temps en
  doubles-croches (``STEP_SECONDS``). À chaque pas, le compositeur transforme
  l'activité accumulée en au plus une note mélodique (et parfois une harmonie ou
  une basse) : à ×100 comme à ×1, il y a le même nombre de notes par seconde.
* La mélodie reste dans la gamme de la tonalité (la mineur naturel), avance par
  petits intervalles vers la hauteur visée (continuité mélodique) et se pose sur
  une note de l'accord en cours sur les temps forts. Une grille d'accords de
  quatre mesures (Am - F - C - G) donne une harmonie qui tourne en boucle.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import List, Optional

SCALE = (0, 2, 3, 5, 7, 8, 10)  # la mineur naturel (demi-tons depuis la tonique)
ROOT_FREQ = 220.0  # la3
NOTE_COUNT = 12  # de la3 (220 Hz) à mi5 (659 Hz) : médium doux, jamais strident

# Grilles d'accords (degrés de la gamme). La graine d'un niveau en choisit une : chaque niveau a ainsi
# sa propre harmonie, tout en restant dans la même tonalité.
PROGRESSIONS = (
    ((0, 2, 4), (5, 0, 2), (2, 4, 6), (6, 1, 3)),  # Am  F   C   G
    ((0, 2, 4), (6, 1, 3), (5, 0, 2), (4, 6, 1)),  # Am  G   F   Em
    ((0, 2, 4), (3, 5, 0), (6, 1, 3), (2, 4, 6)),  # Am  Dm  G   C
    ((0, 2, 4), (2, 4, 6), (3, 5, 0), (4, 6, 1)),  # Am  C   Dm  Em
)
PROGRESSION = PROGRESSIONS[0]
BASS_ROOTS = tuple(chord[0] for chord in PROGRESSION)  # fondamentale de chaque accord (degré)

BPM = 100
STEPS_PER_BEAT = 4  # une double-croche
STEP_SECONDS = 60.0 / BPM / STEPS_PER_BEAT  # 0,15 s : ~6,7 notes/s au maximum
STEPS_PER_BAR = 16
STEP_RATE = 1.0 / STEP_SECONDS

MAX_LEAP = 1  # la mélodie avance par degrés conjoints : elle monte ou descend sans sauter
SMOOTHING = 0.28  # la hauteur visée est lissée : pas de va-et-vient brutal quand les valeurs sautent

# Types d'action -> timbre de la mélodie
KIND_TIMBRE = {
    "compare": "soft",
    "explore": "soft",
    "walk": "soft",
    "swap": "pluck",
    "write": "pluck",
    "path": "bell",
}


def scale_semitone(index: int, key: int = 0) -> int:
    """Numéro de degré de la gamme -> demi-tons au-dessus de la tonique (octaves comprises)."""
    octave, degree = divmod(index, len(SCALE))
    return 12 * octave + SCALE[degree] + key


def semitone_freq(semitone: float) -> float:
    return ROOT_FREQ * 2 ** (semitone / 12)


def scale_freq(index: int, key: int = 0) -> float:
    return semitone_freq(scale_semitone(index, key))


def pitch_to_index(t: float) -> int:
    """Hauteur normalisée (0 grave, 1 aigu) -> degré de la gamme."""
    return round(max(0.0, min(1.0, t)) * (NOTE_COUNT - 1))


@dataclass(frozen=True)
class Note:
    timbre: str
    semitone: int
    velocity: float  # 0..1
    delay: float = 0.0  # secondes (réservé aux arpèges)


class Composer:
    """Machine à états : un appel à :meth:`tick` par double-croche."""

    def __init__(self, seed: int = 7, key: int = 0) -> None:
        self.key = key
        self.seed = seed
        self._set_piece(seed)
        self.reset()

    def _set_piece(self, seed: int) -> None:
        self._rng = random.Random(seed)
        self.progression = PROGRESSIONS[seed % len(PROGRESSIONS)]
        self.ornament = 0.25 + 0.1 * (seed // len(PROGRESSIONS) % 4)  # fréquence des petites notes de passage

    def reseed(self, seed: int, key: Optional[int] = None) -> None:
        """Change de « partition » : chaque niveau a ainsi sa propre petite musique, toujours la même."""
        self.seed = seed
        if key is not None:
            self.key = key
        self._set_piece(seed)
        self.reset()

    def reset(self) -> None:
        self.step = 0
        self.position = 5  # la mélodie démarre sur fa4
        self._smooth = 0.45
        self._sum = 0.0
        self._weight = 0
        self._kinds: dict[str, int] = {}
        self._idle_steps = 0

    # ------------------------------------------------------------ entrée
    def feed(self, kind: str, pitch: float, weight: int = 1) -> None:
        """Signale ``weight`` opérations de type ``kind`` visant la hauteur ``pitch`` (0..1). O(1)."""
        if weight <= 0:
            return
        self._sum += max(0.0, min(1.0, pitch)) * weight
        self._weight += weight
        self._kinds[kind] = self._kinds.get(kind, 0) + weight

    @property
    def pending(self) -> int:
        return self._weight

    @property
    def bar(self) -> int:
        return (self.step // STEPS_PER_BAR) % len(self.progression)

    @property
    def chord(self) -> tuple[int, int, int]:
        return self.progression[self.bar]

    @property
    def idle(self) -> bool:
        """Vrai quand plus rien ne se passe depuis un moment (le moteur peut dormir)."""
        return self._weight == 0 and self._idle_steps > 2 * STEPS_PER_BAR

    # -------------------------------------------------------------- sortie
    def tick(self) -> List[Note]:
        """Avance d'un pas et renvoie les notes à jouer (liste vide = silence)."""
        notes: List[Note] = []
        step = self.step
        beat = step % STEPS_PER_BEAT == 0
        downbeat = step % STEPS_PER_BAR == 0

        if self._weight == 0:
            self._idle_steps += 1
            self.step += 1
            return notes
        self._idle_steps = 0

        count = self._weight
        self._smooth += SMOOTHING * (self._sum / count - self._smooth)
        mean_pitch = self._smooth
        kind = max(self._kinds, key=self._kinds.get)
        kinds = set(self._kinds)
        self._sum, self._weight, self._kinds = 0.0, 0, {}

        # Intensité : 1 opération -> doux ; des centaines -> plein, mais jamais agressif.
        intensity = min(1.0, count / 40.0) ** 0.5
        velocity = 0.26 + 0.2 * intensity + (0.08 if beat else 0.0)

        if "mud" in kinds:  # coup sourd, hors mélodie
            notes.append(Note("thud", scale_semitone(0, self.key) - 12, 0.5))
            if kind == "mud":
                self.step += 1
                return notes

        if downbeat:  # basse tenue à chaque mesure, tant que l'algorithme travaille
            root = self.progression[self.bar][0]
            notes.append(Note("pad", scale_semitone(root, self.key) - 24, 0.4))

        self.position = self._next_position(mean_pitch, beat, kind == "path")
        timbre = KIND_TIMBRE.get(kind, "soft")
        notes.append(Note(timbre, scale_semitone(self.position, self.key), min(1.0, velocity)))

        # Forte activité : une seconde voix, une tierce plus haut dans l'accord, sur les temps.
        if count >= 8 and beat and self.position + 2 < NOTE_COUNT:
            notes.append(Note("soft", scale_semitone(self.position + 2, self.key), 0.18 + 0.12 * intensity))

        self.step += 1
        return notes

    # ---------------------------------------------------------- mélodie
    def _next_position(self, mean_pitch: float, beat: bool, rising: bool) -> int:
        target = pitch_to_index(mean_pitch)
        delta = target - self.position
        move = max(-MAX_LEAP, min(MAX_LEAP, delta))
        if move == 0 and self._rng.random() < self.ornament:  # petite ornementation : évite la note répétée
            move = self._rng.choice((-1, 1))
        if rising and move < 1:
            move = 1
        position = max(0, min(NOTE_COUNT - 1, self.position + move))
        if beat:  # sur les temps forts, on se pose sur une note de l'accord
            chord = self.chord
            candidates = [i for i in range(NOTE_COUNT) if i % len(SCALE) in chord]
            position = min(candidates, key=lambda i: (abs(i - position), abs(i - target)))
        return position
