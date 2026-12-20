from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from src.backtesting.variantes import (CAPITAL, confirmation, decisions, portefeuille,
                                       simuler, sorties)


def barre(prix=100, haut=100, bas=100):
    return SimpleNamespace(open=prix, close=prix, high=haut, low=bas)


def test_verdict_par_titre_et_suite():
    messages = [dict(id=1, date_unixtime="100", text="🔎 CANDIDAT ABC Verdict : ❌ 🔎 CANDIDAT DEF"),
                dict(id=2, date_unixtime="110", text="Verdict : ✅")]
    a, b = decisions(messages)
    assert (a[1], a[3], b[1], b[3], b[4]) == ("ABC", "❌", "DEF", "✅", 2)
    messages[1]["date_unixtime"] = "900"
    assert len(list(decisions(messages))) == 1


def test_clotures_consecutives():
    assert confirmation("Cassure", [100]*250, [101, 99, 102, 103])[0] == 4
    assert confirmation("Rebond", [100]*60, [111, 109])[0] is None
    assert confirmation("Rebond", [100]*60, [111, 112])[0] == 2
    assert confirmation("Panique", list(range(100, 70, -1)), [70, 100])[0] == 2


def test_priorite_stop_et_gap():
    ventes, _, _ = sorties(barre(80, 160, 75), 100, 85, 0, 9, 9)
    assert ventes == [(9, 80, "stop")]


def test_paliers_et_reliquat():
    ventes, stop, rang = sorties(barre(100, 140, 90), 100, 85, 0, 10, 10)
    assert [v[0] for v in ventes] == [3, 3]
    assert stop == 126 and rang == 2
    assert sorties(barre(135, 151, 130), 100, stop, rang, 10, 4)[0][0][0] == 4


J = [date(2026, 10, 23)+timedelta(days=i) for i in (0, 3, 4)]


def essai(flux=(), plafond=0, stress=False, spec=False, depart=J[0]):
    return simuler(J, dict.fromkeys(J, barre()), flux, lambda d: 10 if d == J[0] else 1,
                   depart, plafond, spec, stress)


def test_fractionnement_et_dividende():
    a = essai()
    assert a[1] == pytest.approx(-980*100*.028)
    assert "achat 98 × 1000" in a[3] and "fin 980 × 100" in a[3]
    assert essai([(J[0], J[1], 5)])[1] == a[1]
    assert essai([(J[1], J[2], 5)])[1] == pytest.approx(a[1]+4900)
    assert essai([(J[1], J[2]+timedelta(days=1), 5)])[1] == a[1]


def test_cout_et_attente():
    assert essai(plafond=99)[1] == essai(depart=None)[1] == 0
    assert essai(stress=True)[1] < essai()[1]
    assert essai(spec=True)[1] == essai()[1]


def test_concentration_et_baisse():
    cas = [("ABC", essai()), ("ABC", essai(depart=None))]
    baisse, poids = portefeuille(cas, 1)
    assert baisse == pytest.approx(essai()[1]/(2*CAPITAL)*100)
    assert 49 < poids < 50


def test_pas_de_vente_fictive():
    with pytest.raises(ValueError):
        simuler(J, {J[0]: barre()}, [], lambda d: 1, J[0], 0, False, False)
