from datetime import date, datetime, timedelta
from types import SimpleNamespace

from src.strategie.budget_spec import dimensionner
from src.strategie.qualification_spec import prospective, evaluer
from src.strategie.veille_cloture import VERSION
from src.backtesting.calibration_spec import calibrer


def serie():
    jour = date(2026,12,15)
    bars = [SimpleNamespace(date=datetime(2026,12,15)-timedelta(days=60-i),
                            volume=10000,close=1000,low=990,high=1010) for i in range(61)]
    budget = dict(date=str(jour),capital=1000000,disponible=200000,risque_existant=0,
                  risque_ligne=.01,risque_total=.05,poids_titre=.2,poids_secteur=.3,
                  poids_correle=.3,part_volume=.01,quantites={},secteurs={"A":"S","B":"T"})
    return jour,dict(A=bars,B=bars),budget


def test_risque():
    j,h,b=serie()
    r=dimensionner("A",h,j,b)
    assert 0<r["quantite"]<=100 and r["perte_stop"]<=10000 and r["debit"]<=200000
    for modif in (dict(disponible=5),dict(secteurs={}),dict(quantites={"B":300}),
                  dict(risque_existant=50000),dict(date="2025-01-01"),dict(part_volume=.00001)):
        assert dimensionner("A",h,j,b|modif)["quantite"]==0


def test_score_constant_refuse():
    m=calibrer([(date(an,1,1),(1,1,1,1),i%2)
                for an in range(2017,2027) for i in range(50)])
    assert len(m["controles"])==4 and not m["valide"]


def test_dedoublonnage():
    mesure=dict(statut="mesure",sortie="2026-08-01",net_pct=5,stress_pct=1,ecart_points=3)
    obs=dict(code="A",motifs={"Repli":"oui"},entree="2026-07-01",horizons={"60":mesure})
    suivi={"observations":{VERSION+":"+str(i):obs for i in range(150)}}
    from src.strategie.prix_spec import VERSION_PRIX
    assert prospective(suivi,"Repli")["n"]==0
    obs.update(version_prix=VERSION_PRIX,filtre={"60":{"statut":"expire"}})
    assert prospective(suivi,"Repli")["n"]==0
    obs.update(filtre={"60":mesure})
    assert prospective(suivi,"Repli")["n"]==1
    assert not prospective(suivi,"Repli")["valide"]


def test_veille_par_defaut(tmp_path):
    j,h,b=serie()
    f=SimpleNamespace(code="A",schemas=["Repli"],blocks={})
    res=evaluer([(f,"Veille","x")],h,j,{},tmp_path)
    assert "score non validé" in res[0][1]
    assert f.blocks["simulation"]["quantite"]==0
    assert not f.blocks["revues"]["Repli"]["revue"]


def test_planchers():
    from src.backtesting.planchers import trajectoires
    assert trajectoires([0], 50) == [0]*4
    assert trajectoires([-100], 50) == [100]*4
