import json
from datetime import date

import pytest

from src.collecte.enrichissement_spec import contexte


J = date(2026, 12, 14)


def simuler(p, **mods):
    base = dict(code="TEST", source="BRVM", connu_le="2026-12-14T15:10:00Z",
                publie_le="2026-06-23T14:00:00Z", seance=J.isoformat(), indice="BRVM-C",
                observe_le="2026-12-14T14:55:00Z", bpa=400, dps=120, exercice=2025,
                bid=100, ask=101, q_bid=90, q_ask=10, cloture=400)
    base.update(mods)
    for f in ("composite_officiel", "carnet_historique", "fondamentaux_publies"):
        (p / (f+".json")).write_text(json.dumps([base]), encoding="utf8")
    return contexte("test", J, p)


def test_complet(tmp_path):
    r = simuler(tmp_path)
    assert r["complet"] and r["carnet"]["desequilibre"] == pytest.approx(.8)
    assert r["composite"]["cloture"] == 400
    assert r["fondamentaux"]["exercice"] == 2025


@pytest.mark.parametrize("changement", [
    {"connu_le":"2026-12-14T15:31Z"}, {"connu_le":"2026-12-14T15:10"},
    {"observe_le":"2026-12-14T12:30Z"}, {"publie_le":"2026-12-16T10:00Z"},
    {"source":""}, {"indice":"AUTRE"}, {"bid":120}, {"q_bid":0, "q_ask":0},
    {"cloture":float("nan")}, {"exercice":2030}, {"code":"XXX"}])
def test_exclusions(tmp_path, changement):
    assert not simuler(tmp_path, **changement)["complet"]


def test_donnees_incompletes(tmp_path):
    (tmp_path/"fondamentaux_historiques.json").write_text(json.dumps({
        "ABC":{"bpa":{"2025":760}, "dividendes":[{"paiement":"2026-12-14","montant":99},
        {"paiement":"2026-12-11","montant":11}]}}), encoding="utf8")
    r = contexte("ABC", J, tmp_path)
    assert len(r["manquants"]) == 3
    assert r["dernier_dividende"]["montant"] == 11
    assert not r["complet"]
