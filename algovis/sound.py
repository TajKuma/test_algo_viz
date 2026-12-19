"""Moteur sonore : synthèse des notes, métronome et lecture.

Les notes sont générées en mémoire (aucun fichier audio à distribuer), écrites
dans un dossier temporaire au format WAV puis jouées avec ``QSoundEffect``.

La musique elle-même est décidée par :mod:`algovis.music`. Ici, on s'occupe de :

* la synthèse (``make_tone``) : Python pur, testable sans carte son ;
* le **métronome** : un ``QTimer`` léger qui ne tourne que lorsque quelque chose
  se passe, et demande une double-croche au compositeur à cadence fixe, quelle que
  soit la vitesse de visualisation ;
* la lecture, avec volume, sourdine et un petit nombre de voix par note.

Si Qt ne trouve aucune sortie audio, le moteur devient silencieux sans jamais
lever d'erreur.
"""

from __future__ import annotations

import atexit
import io
import math
import os
import shutil
import tempfile
import time
import wave
from array import array
from typing import Dict, List, Tuple

from PySide6.QtCore import QObject, QTimer, QUrl

from algovis import music
from algovis.animation import Pacer
from algovis.music import NOTE_COUNT, Composer, Note, pitch_to_index, scale_freq, scale_semitone

try:  # QtMultimedia est fourni avec la roue « PySide6 » complète
    from PySide6.QtMultimedia import QMediaDevices, QSoundEffect
except ImportError:  # pragma: no cover - installation partielle
    QMediaDevices = QSoundEffect = None

SAMPLE_RATE = 22050

# timbre -> (partiels (rapport de fréquence, amplitude), durée en s, extinction, gain, attaque en s)
# Les partiels très proches (1,0 et 1,004) créent un léger « chorus » synthétique.
TIMBRES: Dict[str, Tuple[Tuple[Tuple[float, float], ...], float, float, float, float]] = {
    "soft": (((1.0, 1.0), (1.004, 0.7), (2.0, 0.06)), 0.40, 8.0, 0.50, 0.018),  # mélodie douce
    "pluck": (((1.0, 1.0), (1.003, 0.5), (2.0, 0.18)), 0.28, 13.0, 0.50, 0.010),  # échange
    "bell": (((1.0, 1.0), (2.01, 0.16), (3.98, 0.05)), 0.85, 4.5, 0.50, 0.010),  # réussite
    "pad": (((1.0, 1.0), (1.005, 0.8), (0.5, 0.4)), 1.20, 2.0, 0.45, 0.12),  # basse tenue
    "thud": (((1.0, 1.0), (0.5, 0.6)), 0.24, 16.0, 0.50, 0.012),  # boue, erreur
}

# Petites mélodies : (délai en ms, timbre, degré de la gamme, intensité)
# Gamme de la mineur : degré 0 = la3, 7 = la4, 14 = la5.
JINGLES: Dict[str, List[Tuple[int, str, int, float]]] = {
    # Un jingle distinct par résultat : plus il y a d'étoiles, plus la phrase est longue et lumineuse.
    "win3": [(0, "bell", 4, 0.55), (130, "bell", 7, 0.6), (260, "bell", 9, 0.65), (390, "bell", 11, 0.7),
             (390, "pad", 0, 0.45), (600, "bell", 7, 0.45), (600, "bell", 9, 0.45), (600, "bell", 11, 0.55)],
    "win2": [(0, "bell", 4, 0.5), (150, "bell", 7, 0.55), (300, "bell", 9, 0.6), (300, "pad", 0, 0.4)],
    "win1": [(0, "bell", 4, 0.5), (200, "bell", 7, 0.5)],
    # Échec : trois notes qui descendent doucement, puis une basse tenue.
    "fail": [(0, "soft", 9, 0.45), (200, "soft", 7, 0.42), (400, "soft", 4, 0.4), (400, "pad", 0, 0.45)],
    "check": [(0, "bell", 7, 0.5), (120, "bell", 9, 0.55)],  # étape intermédiaire atteinte
    "unlock": [(0, "bell", 4, 0.45), (100, "bell", 7, 0.5), (200, "bell", 9, 0.55)],
    "star": [(0, "bell", 9, 0.55)],
    "click": [(0, "soft", 7, 0.3)],
    "error": [(0, "thud", 0, 0.5)],
}

WIN_JINGLES = {3: "win3", 2: "win2", 1: "win1", 0: "fail"}


def result_jingle(stars: int) -> str:
    """Jingle d'un résultat : 3, 2 et 1 étoiles ont chacun le leur, 0 étoile (échec) aussi."""
    return WIN_JINGLES[max(0, min(3, stars))]


NOTE_COUNT = music.NOTE_COUNT


def note_index(t: float) -> int:
    """Convertit une hauteur normalisée (0 = grave, 1 = aigu) en degré de la gamme."""
    return pitch_to_index(t)


def note_freq(index: int) -> float:
    """Fréquence du degré ``index`` de la gamme (la mineur, à partir de la3)."""
    return scale_freq(index)


def make_tone(freq: float, timbre: str = "soft") -> bytes:
    """Un fichier WAV (mono, 16 bits) contenant une note courte, sans clic ni saturation."""
    partials, duration, decay, gain, attack_s = TIMBRES[timbre]
    count = int(SAMPLE_RATE * duration)
    attack = max(1, int(SAMPLE_RATE * attack_s))
    release = int(SAMPLE_RATE * 0.015)
    norm = sum(amp for _, amp in partials)
    samples = array("h")
    for n in range(count):
        t = n / SAMPLE_RATE
        value = sum(amp * math.sin(2 * math.pi * freq * ratio * t) for ratio, amp in partials) / norm
        envelope = math.exp(-decay * t)
        if n < attack:
            envelope *= n / attack
        if n > count - release:
            envelope *= (count - n) / release
        samples.append(int(32767 * gain * envelope * value))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(samples.tobytes())
    return buffer.getvalue()


def audio_available() -> bool:
    """Vrai si Qt voit au moins une sortie audio (et que le son n'est pas coupé par l'environnement)."""
    if os.environ.get("ALGOVIS_NO_SOUND") or QSoundEffect is None:
        return False
    try:
        return len(QMediaDevices.audioOutputs()) > 0
    except Exception:  # pragma: no cover - pilote audio défaillant
        return False


class SoundEngine(QObject):
    """Joue la musique ; à créer une fois que la ``QApplication`` existe.

    API pour les onglets :

    * :meth:`feed` : « l'algorithme vient d'effectuer N opérations visant telle hauteur » ;
    * :meth:`jingle` : une courte mélodie pour un événement important ;
    * :meth:`play` : une note immédiate (retour d'interface).
    """

    VOICES = 2  # deux instances par note pour laisser les queues de notes se chevaucher
    TICK_MS = 20
    SLEEP_AFTER = 3.0  # secondes sans activité avant d'arrêter le métronome

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.available = audio_available()
        self.muted = False
        self.volume = 0.35
        self.min_interval = 0.02  # pour play() : au plus ~50 notes par seconde
        self.composer = Composer()
        self._pacer = Pacer()
        self._last_play = 0.0
        self._last_tick = time.monotonic()
        self._voice = 0
        self._effects: Dict[Tuple[str, int, int], "QSoundEffect"] = {}
        self._dir = ""
        self._warm: List[Tuple[str, int]] = []
        self.timer = QTimer(self)
        self.timer.setInterval(self.TICK_MS)
        self.timer.timeout.connect(self._on_timer)
        if self.available:
            self._dir = tempfile.mkdtemp(prefix="algovis-")
            atexit.register(shutil.rmtree, self._dir, ignore_errors=True)
            QTimer.singleShot(0, self._start_prewarm)

    # ------------------------------------------------------------ réglages
    def set_muted(self, muted: bool) -> None:
        self.muted = muted
        if muted:
            self.composer.reset()
            self.timer.stop()

    def set_volume(self, volume: float) -> None:
        self.volume = max(0.0, min(1.0, volume))

    def start_piece(self, seed: int, key: int = 0) -> None:
        """Nouvelle partition : même tonalité et même graine -> même petite musique (une par niveau)."""
        self.composer.reseed(seed, key)
        self._pacer.reset()

    def set_key(self, semitones: int) -> None:
        """Transpose toute la musique (utilisé pour donner une couleur à chaque monde)."""
        self.composer.key = semitones

    # ------------------------------------------------------- activité -> notes
    def feed(self, kind: str, pitch: float, weight: int = 1) -> None:
        """Signale de l'activité (coût O(1), appelable à chaque image quelle que soit la vitesse)."""
        if self.muted or not self.available:
            return
        self.composer.feed(kind, pitch, weight)
        if not self.timer.isActive():
            self._last_tick = time.monotonic()
            self.timer.start()

    def pump(self, dt: float) -> None:
        """Avance le temps musical de ``dt`` secondes (appelé par le timer ; direct dans les tests)."""
        for _ in range(self._pacer.feed(dt, music.STEP_RATE)):
            for note in self.composer.tick():
                self._emit(note.timbre, note.semitone, note.velocity)

    def _on_timer(self) -> None:
        now = time.monotonic()
        dt = now - self._last_tick
        self._last_tick = now
        self.pump(dt)
        if self.composer.idle:
            self.timer.stop()

    # --------------------------------------------------------------- lecture
    def play(self, timbre: str, t: float) -> None:
        """Joue tout de suite une note de hauteur ``t`` (0 à 1), en respectant la cadence maximale."""
        if self.muted or not self.available:
            return
        now = time.monotonic()
        if now - self._last_play < self.min_interval:
            return
        self._last_play = now
        self._emit(timbre, scale_semitone(note_index(t), self.composer.key), 0.8)

    def jingle(self, name: str) -> None:
        """Joue une courte mélodie (``win``, ``fail``, ``check``, ``victory``...)."""
        if self.muted or not self.available:
            return
        key = self.composer.key
        for delay, timbre, degree, velocity in JINGLES[name]:
            semitone = scale_semitone(degree, key)
            if delay == 0:
                self._emit(timbre, semitone, velocity)
            else:
                QTimer.singleShot(delay, lambda k=timbre, s=semitone, v=velocity: self._emit_if_audible(k, s, v))

    def _emit_if_audible(self, timbre: str, semitone: int, velocity: float) -> None:
        if not self.muted:
            self._emit(timbre, semitone, velocity)

    def _emit(self, timbre: str, semitone: int, velocity: float = 1.0) -> None:
        self._voice = (self._voice + 1) % self.VOICES
        effect = self._effect(timbre, semitone, self._voice)
        effect.setVolume(max(0.0, min(1.0, self.volume * velocity)))
        effect.play()

    # ----------------------------------------------------------- ressources
    def _effect(self, timbre: str, semitone: int, voice: int) -> "QSoundEffect":
        key = (timbre, semitone, voice)
        effect = self._effects.get(key)
        if effect is None:
            path = os.path.join(self._dir, f"{timbre}_{semitone}.wav")
            if not os.path.exists(path):
                with open(path, "wb") as handle:
                    handle.write(make_tone(music.semitone_freq(semitone), timbre))
            effect = QSoundEffect(self)
            effect.setSource(QUrl.fromLocalFile(path))
            self._effects[key] = effect
        return effect

    def _start_prewarm(self) -> None:
        """Prépare les notes de la mélodie une par une, sans bloquer l'interface au démarrage."""
        self._warm = [("soft", scale_semitone(i, self.composer.key)) for i in range(NOTE_COUNT)]
        self._warm += [("pluck", scale_semitone(i, self.composer.key)) for i in range(NOTE_COUNT)]
        self._warm += [("bell", scale_semitone(i, self.composer.key)) for i in range(NOTE_COUNT)]
        QTimer.singleShot(0, self._prewarm_one)

    def _prewarm_one(self) -> None:
        if not self._warm:
            return
        timbre, semitone = self._warm.pop(0)
        self._effect(timbre, semitone, 0)
        QTimer.singleShot(4, self._prewarm_one)
