import json
from datetime import date
import pytest

from src.strategie.suivi_veille import actualiser, HORIZONS, net


def test_suivi(make_bars, tmp_path):
    hist = {str(i): make_bars([100]*121) for i in range(6)}
    hist["0"] = make_bars([100,100,90,110,105,105]+[100]*115)
    p = tmp_path/"veille_spec_v1.json"
    p.write_text(json.dumps({"A":{"date":"2026-01-01","code":"0",
                                   "emis_utc":"2026-01-02T08:59:00Z"}}))
    def run(fin):
        return actualiser(hist,fin,tmp_path)["observations"]["A"]["horizons"]
    h = run(date(2026,1,6))
    assert h["5"]["statut"] == "mesure"
    assert h["5"]["net_pct"] == pytest.approx(net(1.05))
    assert h["5"]["marche_pct"] == pytest.approx(net(1))
    assert h["5"]["mfe_pct"] == pytest.approx(10)
    assert h["5"]["mae_pct"] == pytest.approx(-10)
    assert h["10"]["statut"] == "attente"
    assert h == run(date(2026,1,6))
    assert all(run(date(2026,6,1))[str(n)]["statut"]=="mesure" for n in HORIZONS)
    hist["0"].pop(2)
    assert run(date(2026,1,6))["5"]["statut"] == "incomplet"


def test_emission_tardive(make_bars,tmp_path):
    p = tmp_path/"veille_spec_v1.json"
    p.write_text(json.dumps({"x":{"date":"2026-01-01","code":"A",
                                    "emis_utc":"2026-01-02T09:00:00Z"}}))
    x = actualiser({"A": make_bars([100,100,110])},date(2026,1,3),tmp_path)["observations"]["x"]
    assert x["entree"] == "2026-01-03"
    assert x["horizons"]["1"]["statut"] == "plafond_depasse"
