import json
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace as NS

import pytest
from src.strategie.prix_spec import controler, plafond_net, VERSION_PRIX
from src.strategie import spec_veille as sv
from src.strategie.suivi_veille import actualiser
from src import main

D = date(2026,12,14)


def bars():
    return [NS(date=datetime(2026,12,14)-timedelta(days=89-i),open=100,low=98,
               high=102,close=100,volume=100) for i in range(90)]


def modele():
    return {"version":VERSION_PRIX,"fin":"2026-12-11","facteurs":{"Cassure volume":1.15}}


def test_plafond():
    assert plafond_net(10400) == pytest.approx(10400*.986/(1.014*1.03))
    s=bars()
    def calc(ctx, m=None):
        return controler(s,D,["Cassure volume"],ctx,modele() if m is None else m)
    assert calc({})["admissible"]
    assert calc({"fondamentaux":{"bpa":4}})["statut"]=="INVALIDÉ"
    assert not calc({"carnet":{"ask":105,"q_ask":30}})["admissible"]
    assert not calc({},dict(modele(),fin=str(D)))["admissible"]
    s[-1].high=s[-1].close=130
    assert calc({})["statut"]=="PRIX EXCESSIF"
    avant=calc({})
    s.append(NS(date=datetime(2026,12,15),volume=2))
    assert calc({})==avant


def test_suivi_double(tmp_path):
    s=bars()
    s.append(NS(date=datetime(2026,12,15),open=102,close=102,low=100,high=104,volume=10))
    p=tmp_path/"veille_spec_v1.json"
    x=dict(code="A",date=str(D),emis_utc="2026-12-14T16:00:00Z",
           prix_entree=dict(version=VERSION_PRIX,estimation=True,ratio_min=.95,ratio_max=1.01))
    p.write_text(json.dumps({"x":x}))
    obs=actualiser({"A":s},date(2026,12,15),tmp_path)["observations"]["x"]
    assert obs["filtre"]["1"]["statut"]=="plafond_depasse"
    assert obs["horizons"]["1"]["statut"]=="mesure"


@pytest.mark.parametrize("voie",["specveille","alert","screen","close","relais"])
def test_envoi_simule(voie,tmp_path,monkeypatch,capsys):
    import datetime as dt
    from scripts import close_check
    from src.strategie import speculation
    class Horloge(datetime):
        @classmethod
        def now(cls,tz=None):
            return cls(2026,12,15,9,50,tzinfo=timezone.utc)
    monkeypatch.setattr(dt,"datetime",Horloge)
    h={str(i):bars() for i in range(11)}
    h["0"][-1].close=h["0"][-1].high=130
    h["0"][-1].volume=300
    monkeypatch.setattr(sv,"DATA",tmp_path)
    monkeypatch.setattr(sv,"STATE_FILE",tmp_path/"seen.json")
    monkeypatch.setattr(sv,"load_all_history",lambda:h)
    monkeypatch.setattr(speculation,"load_positions",lambda:[])
    (tmp_path/"prix_spec_v1.json").write_text(json.dumps(modele()))
    envois=[]
    monkeypatch.setattr(main,"load_config",lambda:{})
    monkeypatch.setattr(main,"get_notifier",lambda cfg:NS(enabled=True,send=lambda m:envois.append(m) or True))
    monkeypatch.setattr(close_check,"check_open_spec_positions",lambda *a:None)
    if voie=="close":
        close_check.main()
    elif voie in ("alert","screen"):
        main.cmd_spec(NS(action=voie,min=3))
    else:
        main.cmd_specveille(NS(print_only=voie=="relais"))
    texte=capsys.readouterr().out
    assert "PRIX EXCESSIF" in texte and "échue" in texte and "score non validé" in texte
    journal=tmp_path/"veille_spec_v1.json"
    if voie=="screen":
        assert not journal.exists() and not envois
    else:
        ligne=next(iter(json.loads(journal.read_text(encoding="utf8")).values()))
        assert ligne["prix_entree"]["tardif"] and ligne["simulation"]["quantite"]==0
        assert all(not v["revue"] for v in ligne["revues"].values())
        if voie!="relais":
            assert len(envois)==1 and "PRIX EXCESSIF" in envois[0]


def test_rejeu_historique_incoherent(tmp_path, monkeypatch):
    from src.backtesting import filtre_prix as fp
    import csv
    monkeypatch.chdir(tmp_path)
    (tmp_path/"data").mkdir()
    debut = datetime(2021,1,1)
    s = [NS(date=debut+timedelta(days=i),volume=10,close=100,open=100,high=99,low=98)
         for i in range(820)]
    monkeypatch.setattr(fp,"charger_cache",lambda:{"A":s})
    monkeypatch.setattr(fp,"FAMILLES",["Repli"])
    with (tmp_path/"temoins.csv").open("w",encoding="utf8",newline="") as flux:
        writer=csv.writer(flux,delimiter=";")
        writer.writerow(["Séances","Titre","Date","Signal","Net","Stress"])
        for i in [*range(100,201),740]:
            writer.writerow([60,"A",s[i].date.date(),"Repli",2,1])
    fp.construire(tmp_path)
    with (tmp_path/"filtre_detail.csv").open(encoding="utf-8-sig") as flux:
        ligne,=csv.DictReader(flux,delimiter=";")
    assert ligne["Retenu"]=="False" and float(ligne["Net_filtré"])==0
