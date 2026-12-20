from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from src.strategie import spec_veille as sv
from src.strategie.veille_cloture import analyser, FAMILLES
from src.backtesting.robustesse import intervalle


def donnees():
    t = datetime(2026, 12, 11, 16, tzinfo=timezone.utc)
    h = {str(i): [SimpleNamespace(date=t-timedelta(days=89-j), close=100+j/10,
                                  volume=100) for j in range(90)] for i in range(10)}
    h["0"][-1].volume = 200
    h["0"][-1].close = 140
    return t, h


def test_volume_et_regime():
    t,h = donnees()
    assert FAMILLES[0] in analyser(h["0"], .1)
    assert FAMILLES[2] in analyser(h["0"], .1)
    assert FAMILLES[2] not in analyser(h["0"], 0)
    h["0"][-1].volume = 199
    assert FAMILLES[0] not in analyser(h["0"], .1)


def test_date_cooldown_et_position():
    t,h = donnees()
    r = sv.selection(h,t,[],{})
    f,msg,key = next(x for x in r if x[0].code=="0")
    assert f.verdict == "VEILLE" and "achat" in msg and "vends" not in msg
    assert not sv.selection(h,t+timedelta(days=3),[],{})
    assert not sv.selection(h,t.replace(hour=10),[],{})
    assert not any(x[0].code=="0" for x in sv.selection(h,t,[],{key:"2026-12-10"}))
    pos = SimpleNamespace(closed=False,code="0")
    assert not any(x[0].code=="0" for x in sv.selection(h,t,[pos],{}))
    assert sv.seance(t+timedelta(days=2)) == t.date()


def test_journal_sans_doublon(monkeypatch,tmp_path):
    monkeypatch.setattr(sv,"DATA",tmp_path)
    t,h = donnees()
    r = sv.selection(h,t,[],{})
    sv.journaliser(r)
    p = tmp_path/"veille_spec_v1.json"
    avant = p.read_bytes()
    sv.journaliser(r)
    assert avant == p.read_bytes()


def test_blocs():
    assert intervalle([], 3) == ("","")
    lignes = [(None,datetime(2020+i,1,1),0,3) for i in range(6)]
    assert intervalle(lignes,3) == (3,3)
