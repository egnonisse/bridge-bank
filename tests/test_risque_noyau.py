import pytest

from scripts.mesurer_risque_noyau import ratios


def test_serie_plate():
    assert ratios({"2025-01-01": 1, "2025-06-01": 1, "2026-01-01": 1}) == (0, None, None)


def test_variations_symetriques():
    annuel, sharpe, sortino = ratios({"2025-01-01": 100, "2025-06-01": 110, "2026-01-01": 99})
    assert annuel == pytest.approx(-1, abs=.001)
    assert sharpe == pytest.approx(0)
    assert sortino == pytest.approx(0)


def test_serie_incomplete():
    with pytest.raises(ValueError):
        ratios({})
