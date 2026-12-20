import pytest

from src.strategie.nominal import rebaser
from src.taxation import rendement_entree, entry_price_for_net


def test_sonatel():
    ordre = dict(nominal_du="2026-10-25", limit=35745, quantity=3,
                 alerted_price=40000, min=30000, max=44000, change_pct=5)
    assert rebaser("SNTS", ordre, "2026-10-25") == ordre
    apres = rebaser("SNTS", ordre, "2026-10-26")
    assert apres == dict(nominal_du="2026-10-26", limit=3574.5, quantity=30,
                         alerted_price=4000, min=3000, max=4400, change_pct=5)
    assert rebaser("SNTS", apres, "2026-12-14") == apres
    assert all(p > apres["limit"] for p in (4700, 4480, 4200, 4050))


def test_alerte_sans_nominal():
    with pytest.raises(ValueError):
        rebaser("SNTS", dict(limit=35745, alerted_at="2026-11-12"), "2026-12-14")


def test_frontiere():
    prix = entry_price_for_net(500)
    assert rendement_entree(500 / prix) == pytest.approx(.04)
    assert rendement_entree(500 / (prix + 1)) < .04


def test_retour_apres_frais_et_coupon():
    from src.backtesting.horizons import rendement
    assert rendement(100, 100, 2.8) == pytest.approx(0)
    assert rendement(100, 100) == pytest.approx(-2.8 / 1.014)
