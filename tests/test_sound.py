"""Synthèse sonore : testée sans carte son."""

import io
import os
import wave
from array import array

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from algovis import sound  # noqa: E402


def _decode(data: bytes):
    with wave.open(io.BytesIO(data)) as wav:
        assert wav.getnchannels() == 1 and wav.getsampwidth() == 2
        samples = array("h")
        samples.frombytes(wav.readframes(wav.getnframes()))
        return wav.getframerate(), list(samples)


def test_les_notes_montent_et_restent_dans_une_plage_agreable():
    freqs = [sound.note_freq(i) for i in range(sound.NOTE_COUNT)]
    assert freqs == sorted(freqs)
    assert 150 < freqs[0] < 250
    assert freqs[-1] < 2000  # pas de sifflement strident


def test_note_index_est_borne():
    assert sound.note_index(-5) == 0
    assert sound.note_index(0) == 0
    assert sound.note_index(1) == sound.NOTE_COUNT - 1
    assert sound.note_index(99) == sound.NOTE_COUNT - 1
    assert sound.note_index(0.2) < sound.note_index(0.8)


@pytest.mark.parametrize("timbre", list(sound.TIMBRES))
def test_les_notes_ne_font_ni_clic_ni_saturation(timbre):
    rate, samples = _decode(sound.make_tone(440.0, timbre))
    assert rate == sound.SAMPLE_RATE
    assert max(abs(s) for s in samples) < 32767 * 0.95  # pas d'écrêtage
    assert max(abs(s) for s in samples) > 3000  # et audible
    assert abs(samples[0]) < 200 and abs(samples[-1]) < 200  # démarre et finit à zéro : pas de « clic »


@pytest.mark.parametrize("freq", [220.0, 440.0, 880.0])
def test_la_frequence_produite_est_la_bonne(freq):
    rate, samples = _decode(sound.make_tone(freq, "soft"))
    window = samples[: int(rate * 0.04)]  # début de la note, avant l'extinction
    crossings = sum(1 for a, b in zip(window, window[1:]) if a < 0 <= b)
    measured = crossings / (len(window) / rate)
    assert measured == pytest.approx(freq, rel=0.12)


def test_les_jingles_sont_valides():
    for name, notes in sound.JINGLES.items():
        delays = [d for d, _, _, _ in notes]
        assert delays == sorted(delays) and delays[0] == 0, name
        for _, timbre, degree, velocity in notes:
            assert timbre in sound.TIMBRES
            assert 0 <= degree < sound.NOTE_COUNT
            assert 0 < velocity <= 1


class SpyEngine(sound.SoundEngine):
    """Moteur qui enregistre les notes au lieu de les jouer, et qui avance le temps à la main."""

    def __init__(self):
        super().__init__()
        self.available = True
        self.min_interval = 0.0
        self.calls = []  # (timbre, demi-ton)
        self.velocities = []

    def _emit(self, timbre, semitone, velocity=1.0):
        self.calls.append((timbre, semitone))
        self.velocities.append(velocity)

    def listen(self, seconds):
        """Fait s'écouler ``seconds`` secondes musicales (sans timer, déterministe)."""
        for _ in range(int(seconds / 0.02)):
            self.pump(0.02)


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def test_muet_et_volume(qapp):
    engine = SpyEngine()
    engine.play("soft", 0.5)
    assert len(engine.calls) == 1
    engine.set_muted(True)
    engine.play("soft", 0.5)
    engine.jingle("win")
    assert len(engine.calls) == 1
    engine.set_volume(7)
    assert engine.volume == 1.0


def test_cadence_maximale(qapp):
    engine = SpyEngine()
    engine.min_interval = 10.0
    for _ in range(100):
        engine.play("soft", 0.5)
    assert len(engine.calls) == 1


def test_muet_ignore_aussi_l_activite(qapp):
    engine = SpyEngine()
    engine.set_muted(True)
    engine.feed("compare", 0.5, 10)
    engine.listen(1.0)
    assert engine.calls == []


def test_sans_sortie_audio_le_moteur_est_silencieux(qapp, monkeypatch):
    monkeypatch.setenv("ALGOVIS_NO_SOUND", "1")
    engine = sound.SoundEngine()
    assert not engine.available
    engine.play("soft", 0.5)  # ne doit rien lever
    engine.jingle("win")
