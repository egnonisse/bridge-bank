from types import SimpleNamespace

import pytest

from src.strategie.paliers_sortie import simuler_paliers


@pytest.mark.parametrize("mode", ["duree", "stop", "paliers", "suiveur"])
@pytest.mark.parametrize("depart", [1, 4, 7])
def test_fenetre_equivalente(mode, depart):
    cours = [85, 100, 125, 140, 130, 100, 85, 99, 110]
    serie = [SimpleNamespace(date=f"2025-01-{i:02}", close=c) for i, c in enumerate(cours, 1)]
    assert simuler_paliers(serie[depart:depart + 5], 0, 4, mode) == simuler_paliers(
        serie, depart, 4, mode)
