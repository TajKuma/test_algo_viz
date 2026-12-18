"""Effets sonores : de petites notes synthétisées, jouées à chaque opération.

Les notes sont générées en mémoire (aucun fichier audio à distribuer), écrites
dans un dossier temporaire au format WAV, puis jouées avec ``QSoundEffect``.
Toutes les notes appartiennent à une gamme pentatonique : quelle que soit la
cadence, ça reste mélodieux au lieu de devenir une bouillie de fréquences.

La synthèse (``make_tone``, ``note_freq``...) est du Python pur et se teste
sans carte son. Si Qt ne trouve aucune sortie audio, le moteur devient
silencieux sans jamais lever d'erreur.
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

try:  # QtMultimedia est fourni avec la roue « PySide6 » complète
    from PySide6.QtMultimedia import QMediaDevices, QSoundEffect
except ImportError:  # pragma: no cover - installation partielle
    QMediaDevices = QSoundEffect = None

SAMPLE_RATE = 22050
SCALE = (0, 2, 4, 7, 9)  # gamme pentatonique majeure (demi-tons)
OCTAVES = 3  # de ~200 Hz à ~1 600 Hz : les aigus restent supportables en rafale
BASE_FREQ = 196.0  # sol grave
NOTE_COUNT = len(SCALE) * OCTAVES + 1

# timbre -> (partiels (rapport de fréquence, amplitude), durée en s, vitesse d'extinction, gain)
TIMBRES: Dict[str, Tuple[Tuple[Tuple[float, float], ...], float, float, float]] = {
    "soft": (((1.0, 1.0), (2.0, 0.22)), 0.09, 28.0, 0.80),  # comparaison : doux
    "pluck": (((1.0, 1.0), (2.0, 0.5), (3.0, 0.3), (4.0, 0.15)), 0.11, 26.0, 0.70),  # échange : plus mordant
    "bell": (((1.0, 1.0), (2.01, 0.35), (3.98, 0.15)), 0.40, 8.0, 0.85),  # réussite : cloche
}

# Petites mélodies : (délai en ms, timbre, hauteur entre 0 et 1)
JINGLES: Dict[str, List[Tuple[int, str, float]]] = {
    "win": [(0, "bell", 0.30), (95, "bell", 0.50), (190, "bell", 0.70), (320, "bell", 1.00)],
    "fail": [(0, "pluck", 0.35), (170, "pluck", 0.15)],
}


def note_index(t: float) -> int:
    """Convertit une hauteur normalisée (0 = grave, 1 = aigu) en numéro de note."""
    return round(max(0.0, min(1.0, t)) * (NOTE_COUNT - 1))


def note_freq(index: int) -> float:
    octave, degree = divmod(index, len(SCALE))
    return BASE_FREQ * 2 ** ((12 * octave + SCALE[degree]) / 12)


def make_tone(freq: float, timbre: str = "soft") -> bytes:
    """Un fichier WAV (mono, 16 bits) contenant une note courte, sans clic ni saturation."""
    partials, duration, decay, gain = TIMBRES[timbre]
    count = int(SAMPLE_RATE * duration)
    attack = int(SAMPLE_RATE * 0.004)
    release = int(SAMPLE_RATE * 0.012)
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
    """Joue les notes ; à créer une fois que la ``QApplication`` existe."""

    VOICES = 2  # deux instances par note pour laisser les queues de notes se chevaucher

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.available = audio_available()
        self.muted = False
        self.volume = 0.5
        self.min_interval = 0.02  # au plus ~50 notes par seconde
        self._last_play = 0.0
        self._voice = 0
        self._effects: Dict[Tuple[str, int, int], "QSoundEffect"] = {}
        self._dir = ""
        if self.available:
            self._dir = tempfile.mkdtemp(prefix="algovis-")
            atexit.register(shutil.rmtree, self._dir, ignore_errors=True)
            QTimer.singleShot(0, self._prewarm)  # charge les notes sans ralentir l'ouverture

    # ------------------------------------------------------------ réglages
    def set_muted(self, muted: bool) -> None:
        self.muted = muted

    def set_volume(self, volume: float) -> None:
        self.volume = max(0.0, min(1.0, volume))

    # --------------------------------------------------------------- lecture
    def play(self, timbre: str, t: float) -> None:
        """Joue une note de hauteur ``t`` (0 à 1), en respectant la cadence maximale."""
        if self.muted or not self.available:
            return
        now = time.monotonic()
        if now - self._last_play < self.min_interval:
            return
        self._last_play = now
        self._emit(timbre, note_index(t))

    def jingle(self, name: str) -> None:
        """Joue une courte mélodie (``win``, ``fail``)."""
        if self.muted or not self.available:
            return
        for delay, timbre, t in JINGLES[name]:
            if delay == 0:
                self._emit(timbre, note_index(t))
            else:
                QTimer.singleShot(delay, lambda k=timbre, n=note_index(t): self._emit_if_audible(k, n))

    def _emit_if_audible(self, timbre: str, note: int) -> None:
        if not self.muted:
            self._emit(timbre, note)

    def _emit(self, timbre: str, note: int) -> None:
        self._voice = (self._voice + 1) % self.VOICES
        effect = self._effect(timbre, note, self._voice)
        effect.setVolume(self.volume)
        effect.play()

    # ----------------------------------------------------------- ressources
    def _effect(self, timbre: str, note: int, voice: int) -> "QSoundEffect":
        key = (timbre, note, voice)
        effect = self._effects.get(key)
        if effect is None:
            path = os.path.join(self._dir, f"{timbre}_{note}.wav")
            if not os.path.exists(path):
                with open(path, "wb") as handle:
                    handle.write(make_tone(note_freq(note), timbre))
            effect = QSoundEffect(self)
            effect.setSource(QUrl.fromLocalFile(path))
            self._effects[key] = effect
        return effect

    def _prewarm(self) -> None:
        for timbre in TIMBRES:
            for note in range(NOTE_COUNT):
                self._effect(timbre, note, 0)
