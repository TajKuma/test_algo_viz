"""Moteur d'animation : testé sans Qt."""

import pytest

from algovis import animation as an


def test_echelle_exponentielle_monotone_et_bornee():
    rates = [an.speed_to_rate(v) for v in range(an.SPEED_MIN, an.SPEED_MAX + 1)]
    assert rates == sorted(rates) and len(set(rates)) == len(rates)
    assert rates[0] == pytest.approx(an.RATE_MIN)
    assert rates[-1] == pytest.approx(an.RATE_MAX)
    ratios = [b / a for a, b in zip(rates, rates[1:])]
    assert max(ratios) / min(ratios) == pytest.approx(1.0)  # chaque cran multiplie par le même facteur
    assert max(ratios) > 1.05  # et chaque cran est donc perceptible


def test_les_valeurs_hors_limites_sont_bornees():
    assert an.speed_to_rate(-50) == an.speed_to_rate(an.SPEED_MIN)
    assert an.speed_to_rate(10**6) == an.speed_to_rate(an.SPEED_MAX)


def test_le_cadenceur_ne_perd_ni_ne_cree_d_operation():
    pacer = an.Pacer()
    total = sum(pacer.feed(1 / 60, 37.0) for _ in range(600))  # 10 s à 37 op/s
    assert total == 370 or total == 369


def test_basse_vitesse_une_operation_au_bon_moment():
    pacer = an.Pacer()
    assert [pacer.feed(0.1, 2.0) for _ in range(4)] == [0, 0, 0, 0]  # 0,4 s écoulée : rien n'est dû
    assert pacer.feed(0.1, 2.0) == 1  # à 0,5 s : exactement une opération
    assert pacer.feed(0.1, 2.0) == 0


def test_le_resultat_ne_depend_pas_du_nombre_d_images():
    def run(fps):
        pacer = an.Pacer()
        return sum(pacer.feed(1 / fps, 500.0) for _ in range(fps * 2))  # 2 s

    assert abs(run(30) - run(144)) <= 1


def test_un_trou_de_temps_est_plafonne():
    pacer = an.Pacer()
    assert pacer.feed(30.0, 1000.0) == int(1000 * an.MAX_FRAME_DT)


def test_cadence_d_une_rafale_apres_changement_de_vitesse():
    pacer = an.Pacer()
    pacer.feed(0.05, 2.0)
    assert pacer.feed(0.016, an.RATE_MAX) >= 300  # effet immédiat


def test_facteur_du_coureur_borne():
    assert an.walk_factor(an.SPEED_DEFAULT) == pytest.approx(1.0)
    assert an.walk_factor(an.SPEED_MIN) == 0.25
    assert an.walk_factor(an.SPEED_MAX) == 20.0


@pytest.mark.parametrize("rate,text", [(2.0, "2,0 op/s"), (303.4, "303 op/s"), (3400, "3,4 k op/s")])
def test_format_rate(rate, text):
    assert an.format_rate(rate) == text
