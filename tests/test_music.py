"""Composition : déterministe, testée sans Qt."""

import random

import pytest

from algovis import music
from algovis.music import Composer, NOTE_COUNT, SCALE, STEPS_PER_BAR


def _play(composer, steps, pitch=lambda step: 0.5, weight=3, kind="compare"):
    out = []
    for step in range(steps):
        composer.feed(kind, pitch(step), weight)
        out.append(composer.tick())
    return out


def _melody(batches):
    return [n for notes in batches for n in notes if n.timbre in ("soft", "pluck", "bell") and n.velocity > 0.3]


def test_toutes_les_notes_sont_dans_la_gamme():
    composer = Composer()
    rng = random.Random(1)
    for notes in _play(composer, 400, pitch=lambda _s: rng.random(), weight=5):
        for note in notes:
            assert note.semitone % 12 in SCALE or note.semitone % 12 in {(x - 12) % 12 for x in SCALE}


def test_continuite_melodique_meme_avec_une_cible_chaotique():
    composer = Composer()
    rng = random.Random(3)
    positions = []
    for _ in range(300):
        composer.feed("compare", rng.random(), 4)
        composer.tick()
        positions.append(composer.position)
    leaps = [abs(b - a) for a, b in zip(positions, positions[1:])]
    # Les temps forts se posent sur une note d'accord : le saut y reste petit, jamais une cascade.
    assert max(leaps) <= 4
    assert sum(leaps) / len(leaps) < 2.2


def test_la_melodie_suit_la_hauteur_visee():
    low, high = Composer(), Composer()
    _play(low, 80, pitch=lambda _s: 0.0)
    _play(high, 80, pitch=lambda _s: 1.0)
    assert low.position <= 2
    assert high.position >= NOTE_COUNT - 3


def test_silence_sans_activite():
    composer = Composer()
    assert all(notes == [] for notes in [composer.tick() for _ in range(50)])
    assert composer.idle


def test_au_plus_une_note_melodique_par_pas_quelle_que_soit_l_activite():
    composer = Composer()
    for weight in (1, 50, 20000):
        composer.feed("compare", 0.5, weight)
        melody = [n for n in composer.tick() if n.timbre == "soft"]
        assert len(melody) <= 2  # mélodie + éventuelle harmonie, jamais une rafale


def test_le_rythme_ne_depend_pas_de_la_vitesse_d_execution():
    slow, fast = Composer(), Composer()
    n_slow = sum(len(n) for n in _play(slow, 160, weight=1))
    n_fast = sum(len(n) for n in _play(fast, 160, weight=5000))
    assert n_fast <= 2.1 * n_slow  # à ×100 la densité sonore reste du même ordre


def test_basse_a_chaque_mesure_et_accords_qui_tournent():
    composer = Composer()
    bars = _play(composer, STEPS_PER_BAR * 8)
    pads = [(i, n) for i, notes in enumerate(bars) for n in notes if n.timbre == "pad"]
    assert [i for i, _ in pads] == [k * STEPS_PER_BAR for k in range(8)]
    assert len({n.semitone for _, n in pads}) == 4  # Am, F, C, G


def test_sur_les_temps_forts_la_melodie_est_une_note_de_l_accord():
    composer = Composer()
    rng = random.Random(9)
    for step in range(STEPS_PER_BAR * 12):
        composer.feed("compare", rng.random(), 3)
        chord = composer.chord
        composer.tick()
        if step % music.STEPS_PER_BEAT == 0:
            assert composer.position % len(SCALE) in chord


def test_le_chemin_monte():
    composer = Composer()
    composer.position = 2
    positions = []
    for _ in range(6):
        composer.feed("path", 0.5, 1)
        composer.tick()
        positions.append(composer.position)
    assert positions[-1] > positions[0]


def test_la_boue_donne_un_coup_sourd():
    composer = Composer()
    composer.feed("mud", 0.0, 1)
    notes = composer.tick()
    assert [n.timbre for n in notes] == ["thud"]


def test_transposition():
    a, b = Composer(), Composer(key=3)
    na = _play(a, 20)
    nb = _play(b, 20)
    assert all(y.semitone - x.semitone == 3 for xs, ys in zip(na, nb) for x, y in zip(xs, ys))


def test_determinisme():
    assert _play(Composer(seed=1), 100) == _play(Composer(seed=1), 100)


def test_velocites_valides():
    for notes in _play(Composer(), 200, weight=99999):
        assert all(0 < n.velocity <= 1 for n in notes)
