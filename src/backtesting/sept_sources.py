"""Rapport de recherche. Ne modifie ni la qualification ni les alertes."""
import csv
import json
import hashlib
import pickle
from ..infrastructure.ecriture import ecrire_json_atomique
import sys
from collections import Counter, defaultdict
from datetime import date,datetime,timezone,time
from statistics import fmean
from math import isfinite
from ..collecte.archives_brvm import ROOT
from ..collecte.backtest import CACHE_BRUT
from .entrees_spec import charger_cache, ecrire, net, periode, valide, FIN
from .prix_entree import remplir
from ..strategie.veille_cloture import FAMILLES


def tables(manifeste):
    for nom,info in json.loads(manifeste.read_text(encoding="utf8")).items():
        path = manifeste.parent/info["fichier"]
        if hashlib.sha256(path.read_bytes()).hexdigest()!=info["sha256"]:
            raise ValueError(nom)
        with path.open(encoding="utf-8-sig",newline="") as f:
            yield nom,list(csv.DictReader(f))


def comptes(rows):
    for r in rows:
        if (not r["published_date"] or r["published_date_imputed"]!="false"
                or r.get("pit_excluded","false")!="false" or r["restated_values"] not in ("","false")
                or r["confidence"] not in ("high","medium") or not r["net_income"]):
            continue
        jour = date.fromisoformat(r["published_date"])
        if int(float(r["fiscal_year"])) <= jour.year and isfinite(float(r["net_income"])):
            yield r["symbol"],jour,r


def choix(passe,path,famille):
    p = passe[-1].close
    yield "Ouverture",(0,path[0].open)
    for pct in (1,2,3):
        yield f"Repli-{pct}",remplir(path,p*(1-pct/100),3,True)
    seuil=max(b.close for b in passe[-21:])
    j=next((i for i in range(3) if path[i].close>seuil),None)
    yield "Confirmation",None if j is None else (j+1,path[j+1].open)
    atr=fmean(max(b.high-b.low,abs(b.high-a.close),abs(b.low-a.close))
              for a,b in zip(passe[-15:-1],passe[-14:]))
    coef=dict(zip(FAMILLES,(.5,-.5,.25)))[famille]
    yield "ATR",remplir(path,min(p*1.03,p+coef*atr),1,False)


def observations(t):
    carnet={}
    for r in t["boc_order_book"]:
        if r["market"]!="equities":
            continue
        bid,ask,qb,qa=[float(r[k] or 0) for k in ("buy_price","sell_price","buy_quantity","sell_quantity")]
        if 0<bid<=ask and min(qb,qa)>0:
            carnet[r["symbol"],date.fromisoformat(r["trading_date"])]=qb>qa
    intra={}
    for r in t["intra_equity_quotes"]:
        ts=datetime.fromisoformat(r["snapshot_ts"]).astimezone(timezone.utc)
        key=r["symbol"],ts.date()
        a,b=float(r["price_open"] or 0),float(r["price_last"] or 0)
        if min(a,b)>0 and time(9)<=ts.time()<=time(15) and (key not in intra or intra[key][0]<ts):
            intra[key]=ts,b>a
    return carnet,{k:v[1] for k,v in intra.items()}


def court_terme(series,dates,carnet,intra):
    # Test descriptif sur tout l'univers, distinct de la cohorte à 60 séances.
    for nom,table in [("Carnet",carnet),("Intrajournalier",intra)]:
        groupes=defaultdict(lambda: defaultdict(list))
        n=0
        for i,d in enumerate(dates[:-6]):
            for c,s in series.items():
                if (c,d) not in table:
                    continue
                trajet=[s.get(j) for j in dates[i+2:i+7]]
                if not all(b and valide(b) for b in trajet):
                    continue
                gain=net([trajet[-1].close/trajet[0].open],5)
                groupes[d][table[c,d]].append(gain)
                n+=1
        paires=[(fmean(g[True]),fmean(g[False])) for g in groupes.values()
                if len(g[True])>=3 and len(g[False])>=3]
        if paires:
            a,b=map(fmean,zip(*paires))
            yield nom,n,len(paires),a,b,a-b
        else:
            yield nom,n,0,None,None,None


def apport(cas):
    for k in sorted({v for x in cas for v in x[3]}):
        scores=[]
        for an in range(2023,2027):
            seuil=date(an,1,1)
            bins=defaultdict(list)
            for d,fin,g,vals,y in cas:
                if fin<seuil and vals[k] is not None:
                    bins[g, None].append(y)
                    bins[g, vals[k]].append(y)
            for d,fin,g,vals,y in cas:
                if d.year!=an or vals[k] is None:
                    continue
                base,cond=bins[g,None],bins[g,vals[k]]
                if len(base)>=100 and len(cond)>=30:
                    scores.append(((fmean(base)-y)**2,(fmean(cond)-y)**2))
        if scores:
            a,b=map(fmean,zip(*scores))
            yield k,len(scores),a,b,a-b
        else:
            yield k,0,None,None,None


def run(manifeste,autre):
    dest=ROOT.parent/"sept"
    dest.mkdir(exist_ok=True)
    t=dict(tables(manifeste))
    bfin={(r["symbol"],date.fromisoformat(r["session_date"])):float(r["price_close"])
          for r in dict(tables(autre))["bfin_security_sessions"]
          if r["asset_class"]=="equities" and r["session_date"]>="2017-01-01" and float(r["price_close"])>0}
    cal=sorted({d for c,d in bfin if d.year==2017})
    idx={}
    for r in t["boc_indices"]:
        if r["index_name"]=="BRVM COMPOSITE":
            d=date.fromisoformat(r["trading_date"])
            p=float(r["value"])
            if d in idx or not isfinite(p) or p<=0:
                raise ValueError(str(d))
            idx[d]=p
    if len(idx)<2217:
        raise ValueError("Composite incomplet")
    from ..collecte.boc2017 import extraire
    non_lus=[]
    for f in sorted((ROOT/"boc2017").glob("*.json")):
        d=date.fromisoformat(f.stem)
        x=extraire(json.loads(f.read_text(encoding="utf8"))["texte"],d)
        if x:
            idx[d]=x
        else:
            non_lus.append(d)
    from ..collecte.boc2017 import precedent
    indirect={}
    for a,b in zip(cal,cal[1:]):
        if a not in idx and b in idx:
            src=ROOT/"boc2017"/(str(b)+".json")
            avant=precedent(json.loads(src.read_text(encoding="utf8"))["texte"],idx[b])
            if avant:
                indirect[a]=b
                idx[a]=avant
    ecrire(dest/"composite.csv","Date Clôture Source",
           [(d,idx[d],"BOC "+str(indirect.get(d,d)) if d.year==2017 else "brvmdata") for d in sorted(idx)])
    series={c:{b.date.date():b for b in s if b.volume>0 and b.close>0 and b.date.date()<=FIN}
            for c,s in charger_cache().items()}
    dates=sorted(set().union(*series.values()))
    rang={j:i for i,j in enumerate(dates)}
    manques=[d for d in sorted(set(dates)|set(cal)) if d.year>=2017 and d not in idx]
    ecrire(dest/"lacunes.csv","Date Diagnostic",[(d,"lecture" if d in non_lus else "absent") for d in manques])
    with CACHE_BRUT.open("rb") as fp:
        raw={(c,b.date.date()):b.close for c,s in pickle.load(fp).items() for b in s if b.volume>0}
    stats=Counter()
    stats.update(dict(bfin_2017=len(cal),indirect=len(indirect)))
    ecarts=[]
    ok=set()
    for r in t["boc_equities"]:
        c,d=r["symbol"],date.fromisoformat(r["trading_date"])
        a=raw.get((c,d))
        b=float(r["close_price"] or 0)
        if not a or not b or not float(r["volume"] or 0):
            stats["non_comparables"]+=1
        elif abs(a-b)>.01:
            tiers=bfin.get((c,d))
            motif=("BFIN_absent" if not tiers else "BFIN_Bridge" if abs(tiers-a)<=.01
                   else "BFIN_BOC" if abs(tiers-b)<=.01 else "trois_distincts")
            stats[motif]+=1
            ecarts.append((d,c,a,b,tiers,motif))
        else:
            ok.add((c,d))
    ecrire(dest/"ecarts.csv","Date Titre Bridge Bulletin BFIN Accord",ecarts)
    fonds=defaultdict(list)
    for nom in ("fund_annual","fund_quarterly"):
        for c,d,r in comptes(t[nom]):
            fonds[c,nom].append((d,r))
            stats[nom]+=1
        ecrire(dest/(nom+".csv"),"Code Publication Exercice Période Résultat_millions Source",
               [(c,d,r["fiscal_year"],r["period"],r["net_income"],r["source"])
                for (c,n),lot in fonds.items() if n==nom for d,r in lot])
    carnet,intra=observations(t)
    stats.update(dict(carnets_valides=len(carnet),intra_jours_titres=len(intra)))
    ecrire(dest/"exploration5.csv","Source Cas Jours_paires Groupe_positif Autres Différence",
           court_terme(series,dates,carnet,intra))
    cas=[]
    resultats=defaultdict(list)
    traces=[]
    with (ROOT.parent/"temoins.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f,delimiter=";"):
            if r["Séances"]!="60":
                continue
            d=date.fromisoformat(r["Date"])
            c,g=r["Titre"],r["Signal"]
            s=series[c]
            i=rang[d]
            path=[s.get(j) for j in dates[i+1:i+61]]
            passe=[s[j] for j in sorted(s) if j<=d][-21:]
            if len(path)!=60 or len(passe)<21 or not all(b and valide(b) for b in passe+path):
                stats["sans_echange" if None in path else "OHLC_invalide"]+=1
                stats["trajets_exclus"]+=1
                continue
            fin=dates[i+60]
            base=net([path[-1].close/path[0].open],60)
            if abs(base-float(r["Net"]))>.00001:
                raise ValueError((d,c,base,r["Net"]))
            marche=100*(idx[fin]/idx[d]-1) if d in idx and fin in idx else None
            vals={"Composite20":idx[d]>idx[dates[i-20]] if d in idx and dates[i-20] in idx else None,
                  "Volume":passe[-1].volume>2*fmean(b.volume for b in passe[:-1]),
                  "Carnet":carnet.get((c,d)),"Intrajournalier":intra.get((c,d))}
            for nom in ("fund_annual","fund_quarterly"):
                anciens=[(j,v) for j,v in fonds[c,nom] if 0<(d-j).days<=450]
                item=max(anciens,key=lambda x:x[0])[1] if anciens else None
                vals[nom]=float(item["net_income"])>0 if item else None
            cas.append((d,fin,g,vals,base>0))
            verifie=all((c,jj) in ok for jj in dates[i-20:i+61])
            for methode,entree in choix(passe,path,g):
                gain=stress=0.
                baisse=None
                if entree:
                    j,p=entree
                    ratio=path[-1].close/p
                    gain=net([ratio],60-j)
                    stress=net([ratio],60-j,True)
                    baisse=min(0,100*(min(b.low for b in path[j:])/p-1))
                traces.append((c,d,g,fin,methode,dates[i+1+j] if entree else None,
                               p if entree else None,gain,stress,baisse,marche))
                lots=[(periode(d),g),(periode(d),"Toutes"),("Total","Toutes")]
                if verifie:
                    lots.append(("Clôtures concordantes","Toutes"))
                for lot,fam in lots:
                    resultats[lot,fam,methode].append((entree is not None,gain,stress,baisse,marche,base))
    ecrire(dest/"traces.csv","Code Signal Famille Fin Méthode Entrée Prix Net Stress Baisse Composite",traces)
    bilan=[]
    for cle,obs in sorted(resultats.items()):
        baisses=[x[3] for x in obs if x[0]]
        exces=[x[1]-x[4] for x in obs if x[4] is not None]
        bilan.append((*cle,len(obs),len(baisses),fmean(x[1] for x in obs),fmean(x[2] for x in obs),
                      min(baisses,default=None),sum(not x[0] and x[5]>0 for x in obs),
                      sum(not x[0] and x[5]<0 for x in obs),len(exces),fmean(exces) if exces else None))
    ecrire(dest/"comparatif.csv","Période Famille Méthode N Entrées Net Stress Pire_baisse Gains_manqués Pertes_évitées N_composite Excès",bilan)
    ecrire(dest/"apport.csv","Variable N Brier_base Brier_avec Amélioration",apport(cas))
    stats.update(dict(indices=len(idx),annee2017=sum(d.year==2017 for d in idx),
                      manques=len(manques),accords=len(ok),ecarts=len(ecarts),cas=len(cas)))
    stats["sans_controle_signal"]=sum((c,d) not in ok for c,d,_,_,m,*_ in traces if m=="Ouverture")
    stats["manques_2017"]=sum(d.year==2017 for d in manques)
    stats["non_lus"]=len(non_lus)
    print(stats)
    ecrire_json_atomique(dest/"controle.json",dict(stats,manifeste=str(manifeste),autre=str(autre)))


if __name__=="__main__":
    run(ROOT/sys.argv[1],ROOT/sys.argv[2])
