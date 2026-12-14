from datetime import date
from types import SimpleNamespace

import pytest

from scripts.controle_financier import anomalies
from src.portfolio import DividendPosition, record_dividend
from src.taxation import IRVM_DIVIDEND_TAX


def test_donnees_incoherentes():
    jour = date(2025, 1, 1)
    barre = SimpleNamespace(date=jour, close=float("nan"))
    coupon = dict(ex_date=str(jour), montant=10)
    assert anomalies([barre, barre], [coupon, coupon, {}], jour) == {
        "dates_non_croissantes": 1, "cours_invalides": 2,
        "dividendes_identiques": 1, "dividendes_invalides": 1}


@pytest.mark.parametrize("prix", [0, 1, 123, 100000])
def test_conservation_dividendes(prix):
    p = DividendPosition("X", "Test", 100, 20, 45, per_open=10)
    for _ in range(3):
        avant = p.quantity
        cash, achats, reste = record_dividend(p, prix)
        assert cash == pytest.approx(avant * 45 * (1 - IRVM_DIVIDEND_TAX))
        assert achats * prix + reste == pytest.approx(cash)
        assert p.quantity == avant + achats
        assert (p.quantity - 20) * prix + p.cash_residual == pytest.approx(p.dividends_earned)
