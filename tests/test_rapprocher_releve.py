from datetime import date
from decimal import Decimal as D

import pytest

from scripts.rapprocher_releve import bilan, tri


def test_cout_apres_vente_et_division():
    avant, apres = date(2026, 9, 1), date(2026, 11, 2)
    q, cout, gains, div, totaux, marche = bilan([
        (avant, "achat", "SNTS", 3, D(-900)),
        (avant, "vente", "SNTS", 1, D(305)),
        (apres, "vente", "SNTS", 2, D(75)),
        (apres, "dividende", "SNTS", 0, D(8))], {"SNTS": D(40)})
    assert (q["SNTS"], cout["SNTS"], gains["SNTS"], div["SNTS"]) == (18, 540, 20, 8)
    assert marche["SNTS"] + sum(totaux.values()) == 208


def test_tri_ignore_les_apports_comme_gain():
    flux = [(date(2026, 1, 2), 100), (date(2026, 6, 5), 300), (date(2026, 9, 3), -50)]
    assert tri(flux, 350, date(2026, 12, 14)) == pytest.approx(0, abs=1e-10)
    assert tri([(date(2025, 1, 1), 100)], 110, date(2026, 1, 1)) == pytest.approx(.1)


def test_vente_sans_titre_refusee():
    with pytest.raises(ValueError):
        bilan([(date(2026, 4, 17), "vente", "X", 2, D(35))], {})
