from datetime import date
from types import SimpleNamespace

import pytest

from src.backtesting.entrees_spec import chemin, admissible, net, stats, periode, valide


def bar(o=100, h=100, l=100, c=100):
    return SimpleNamespace(open=o, high=h, low=l, close=c, volume=10)


def test_intraday_ambigu():
    haut, bas, brut, avant, result = chemin([bar(h=125, l=80)])
    assert haut == 25 and bas == pytest.approx(-20)
    assert all(brut) and not any(avant)
    assert result[2] == [.85] and result[-1] == [.85]


def test_stop_anteriorite_et_gap():
    _, _, brut, avant, result = chemin([bar(h=105), bar(75, 130, 70, 100)])
    assert all(brut)
    assert avant == [True, True, False, False, False, False]
    assert result[-1] == [.75]
    assert result[4] == [1.05]


def test_ouverture_au_dessus_objectif():
    assert all(chemin([bar(), bar(125, 130, 70)])[3])


def test_ventes_en_tiers():
    ventes = chemin([bar(h=155)])[4][2]
    assert sum(ventes) == pytest.approx(1.35)
    assert net(ventes, 5, True) < net(ventes, 5)


def test_frais_et_pf():
    assert net([1], 10) == pytest.approx(-2.8/1.014)
    assert stats([2,-1,2]) == (1,4)


def test_garde_fous():
    assert admissible(100, 2, 1.3, 1, 1, 1)
    for i, mauvaise in enumerate((99, 0, 1.29, 0, 2, 2)):
        x = [100,2,1.3,1,1,1]
        x[i] = mauvaise
        assert not admissible(*x)


def test_bornes():
    assert periode(date(2022,12,31)) != periode(date(2023,1,1))
    assert periode(date(2025,12,31)) != periode(date(2026,1,1))
    assert not valide(bar(h=99))
