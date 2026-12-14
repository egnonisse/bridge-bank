from dataclasses import replace

import pytest

from src.analyse.fondamentaux_historiques import TitreFondamentaux
from src.backtesting.base_noyau import aligner_snts


def test_conversion_unique_sans_mutation():
    titre = TitreFondamentaux(code="SNTS", bpa={"2025": 3419.63}, dividendes=[
        dict(ex_date="2026-05-22", montant=1740), dict(ex_date="2027-05-22", montant=180)])
    corrige = aligner_snts(titre, 10)
    assert corrige.bpa["2025"] == pytest.approx(341.963)
    assert [d["montant"] for d in corrige.dividendes] == [174, 180]
    assert titre.dividendes[0]["montant"] == 1740
    assert aligner_snts(corrige, 10) == corrige
    with pytest.raises(ValueError):
        aligner_snts(replace(titre, bpa={"2025": 900}), 10)


def test_coupon_douteux_isole_sans_ecarter_une_future_correction():
    from src.backtesting.base_noyau import isoler_coupon_etit
    t = TitreFondamentaux(code="ETIT", dividendes=[
        dict(ex_date="2022-06-16", montant=100.8944), dict(ex_date="2026-06-29", montant=.9184)])
    with pytest.warns(UserWarning, match="ETIT"):
        assert isoler_coupon_etit(t).dividendes == t.dividendes[1:]
    t.dividendes[0]["montant"] = 1
    assert isoler_coupon_etit(t) == t
