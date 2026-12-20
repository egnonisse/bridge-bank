from datetime import date, timedelta

import pytest

from src.backtesting.plan_corrections import bilan, charger, retenir


def cas(n, titres=5, net=1, ecart=.5):
    for i in range(n):
        d = date(2020, 1, 1) + timedelta(days=i*31)
        yield d, str(i), str(i % titres), d+timedelta(days=30), net, ecart


def test_rappels():
    a, b = cas(2)
    assert list(retenir([b, a, a])) == [a, b]


@pytest.mark.parametrize("lignes,attendu", [
    (cas(0), "En attente"), (cas(29), "insuffisant"),
    (cas(30, 1), "insuffisant"), (cas(30, net=0), "manqués"),
    (cas(30, ecart=-1), "manqués"), (cas(30), "À examiner"),
])
def test_conditions(lignes, attendu):
    assert bilan(lignes).endswith(attendu)


def test_export_incomplet(tmp_path):
    p = tmp_path / "partiel.csv"
    p.write_text("ID;Titre;Famille;Jours;État\n1;ABC;Value;30;Indisponible\n", encoding="utf8")
    with pytest.raises(ValueError, match="incomplets"):
        charger(p)
