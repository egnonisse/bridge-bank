from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from src.backtesting import backtest_noyau as b


@pytest.fixture
def simulation(monkeypatch):
    monkeypatch.setattr("src.analyse.fondamentaux_historiques.fondamentaux_a_la_date",
                        lambda *_: dict(net_yield=.06, per=5, payout=.4))
    jours = [str(date(2025, 1, 1) + timedelta(days=i)) for i in range(50)]

    def calcul(n=50, fin=49, baisse=0, coupons=(), retard=False):
        bars = [SimpleNamespace(date=d, close=100 if i < 15 else 100 - baisse)
                for i, d in enumerate(jours[:n])]
        hist = {"A": bars}
        if retard:
            hist["B"] = bars[11:]
        titre = SimpleNamespace(dividendes=[
            dict(ex_date=jours[i], montant=10 / (1 - b.IRVM)) for i in coupons])
        return b.backtester_noyau(hist, dict.fromkeys(hist, titre), jours[0], jours[fin], 1000)
    return calcul


def test_univers_independant_du_futur(simulation):
    assert simulation(30, 10).nb_titres == simulation(31, 10).nb_titres == 1


def test_capital_conserve(simulation):
    assert simulation(fin=10, retard=True).valeur_finale == 1000


def test_detachement_neutre(simulation):
    assert simulation(baisse=10, coupons=[15]).drawdown_max_pct == pytest.approx(0)


def test_trois_rendements(simulation):
    res = simulation(coupons=[30, 15])
    assert res.rendement_vs_prix_seul_pct == 0
    assert res.rendement_sans_reinvestissement_pct == pytest.approx(20)
    assert res.rendement_total_pct == pytest.approx(21)
