import json
from datetime import date
from types import SimpleNamespace as NS
import pytest
from src.collecte.archives_brvm import archiver, verifier
from src.collecte.boc2017 import extraire
from src.backtesting.sept_sources import choix, comptes, observations, apport, tables, FAMILLES


def test_lecture():
    txt="2 janvier 2017 BRVM 10 BRVM Composite Ouverture Clôture 260,01 250,00 292,01 285,18 285,18"
    assert extraire(txt,date(2017,1,2))==285.18
    assert extraire(txt,date(2017,1,3)) is None
    assert extraire(txt[:-6],date(2017,1,2)) is None


def test_archive(tmp_path):
    def get(url,timeout):
        data=("snapshot_ts,symbol,price_open,price_last,volume\n2026-12-11T11:00:00Z,X,10,10,1" if "intra" in url else
              "trading_date,symbol,buy_quantity,sell_quantity,buy_price,sell_price,market\n2026-12-11,X,2,1,90,100,equities")
        return NS(content=data.encode(),raise_for_status=lambda:None)
    f=archiver(tmp_path,get=get)
    assert len(dict(tables(f)))==2
    archiver(tmp_path,get=get)
    assert len(list(tmp_path.rglob("*.csv")))==2
    next(tmp_path.rglob("*.csv")).write_bytes(b"!")
    with pytest.raises(ValueError):
        dict(tables(f))
    with pytest.raises(ValueError):
        verifier("boc_indices",b"<html>")
    with pytest.raises(RuntimeError):
        archiver(tmp_path,get=lambda *a,**kw:None)


def test_publication():
    r=dict(symbol="X",published_date="2020-02-01",published_date_imputed="false",fiscal_year="2019",
           confidence="high",net_income="42",pit_excluded="false",restated_values="")
    assert len(list(comptes([r])))==1
    for k in ("pit_excluded","restated_values","published_date_imputed"):
        assert not list(comptes([dict(r,**{k:"true"})]))


def test_entrees():
    b=NS(open=100,close=100,low=99,high=101)
    path=[NS(open=100,close=102,low=97,high=102),NS(open=104,close=104,low=103,high=104),b,b]
    x=dict(choix([b]*21,path,FAMILLES[0]))
    assert x["Confirmation"]==(1,104)
    assert x["Repli-2"]==(0,98) and x["Repli-3"] is None
    assert x["Ouverture"]==x["ATR"]==(0,100)
    assert dict(choix([b]*21,path,FAMILLES[1]))["ATR"] is None


def test_intra():
    a=dict(symbol="X",snapshot_ts="2026-10-10T14:30:00Z",price_open=100,price_last=105)
    _,r=observations(dict(boc_order_book=[],intra_equity_quotes=[a,dict(a,snapshot_ts="2026-10-10T15:45:00Z",price_last=90)]))
    assert r["X",date(2026,10,10)]


def test_aucun_futur():
    g="Repli"
    x=(date(2022,12,1),date(2023,1,5),g,{"vol":True},True)
    y=(date(2023,1,2),date(2023,3,3),g,{"vol":True},True)
    assert list(apport([x]*100+[y]))[0][1]==0


def test_relais_quotidien(tmp_path,monkeypatch):
    from scripts import daily_check
    from src import main
    from src.collecte import archives_brvm
    calls=[]
    monkeypatch.setattr(daily_check,"LOG",tmp_path/"test.log")
    monkeypatch.setattr(main,"load_dotenv",lambda:None)
    monkeypatch.setattr(main,"cmd_daily",lambda args:calls.append("veille"))
    monkeypatch.setattr(archives_brvm,"archiver",lambda:calls.append("archives"))
    daily_check.main()
    assert calls==["veille","archives"]
    def erreur():
        raise ValueError("indisponible")
    monkeypatch.setattr(archives_brvm,"archiver",erreur)
    with pytest.raises(SystemExit):
        daily_check.main()
    assert calls[-1]=="veille" and "indisponible" in daily_check.LOG.read_text(encoding="utf8")

def test_precedent_et_decimales():
    from src.collecte.boc2017 import precedent
    s="14 février 2017 BRVM 10 BRVM Composite Ouverture Clôture 251.46 251.60 281.07 281.30 BRVM Composite à 281,30 points contre 281,06 points précédemment"
    assert extraire(s,date(2017,2,14))==281.30
    assert precedent(s,281.30)==281.06
    assert precedent(s,281.31) is None


def test_court_terme():
    from src.backtesting.sept_sources import court_terme
    dates=list(range(7))
    series={i:{j:NS(open=100,close=105 if i<3 else 95,volume=1,low=95,high=105)
               for j in dates if j>=2} for i in range(6)}
    a,b=list(court_terme(series,dates,{(i,0):i<3 for i in series},{}))
    assert a[2]==1 and a[-1]>0 and b[2]==0


def test_format_decembre():
    s="BRVM Composite 228,10 Variation Jour 1,19 % mardi 19 décembre 2017"
    assert extraire(s,date(2017,12,19))==228.1
    assert extraire(s,date(2017,12,20)) is None
