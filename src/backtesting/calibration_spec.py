"""Probabilité empirique de rendement net positif à 60 séances."""
import csv
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import fmean, median

from ..collecte.history_io import charger_cache
from ..strategie.veille_cloture import FAMILLES, VERSION
from ..infrastructure.ecriture import ecrire_json_atomique


def facteurs(s, marche):
    prix = s[-1].close
    volatilite = fmean(abs(b.close/a.close-1) for a,b in zip(s[-21:-1],s[-20:]))
    montant = median(b.close*b.volume for b in s[-20:])
    return (marche, prix/s[-21].close-1, volatilite, montant)


def ajuster(rows):
    """Un seul découpage binaire appris sur le passé, avec régularisation."""
    p = fmean(y for x,y in rows)
    best = (0, -1, 0, p, p)
    for j in range(4):
        seuil = median(x[j] for x,y in rows)
        bas = [y for x,y in rows if x[j] <= seuil]
        haut = [y for x,y in rows if x[j] > seuil]
        if min(len(bas),len(haut)) < 30:
            continue
        a,b = [(sum(g)+20*p)/(len(g)+20) for g in (bas,haut)]
        gain = len(bas)*(a-p)**2+len(haut)*(b-p)**2
        if gain > best[0]:
            best = gain,j,seuil,a,b
    _,j,seuil,a,b = best
    return dict(n=len(rows), indice=j, seuil=seuil, bas=a, haut=b, reference=p)


def probabilite(m, x):
    return m["bas"] if x[m["indice"]] <= m["seuil"] else m["haut"]


def calibrer(rows):
    controles = []
    for an in range(2023,2027):
        train = [(x,y) for d,x,y in rows if (date(an,1,1)-d).days > 120]
        test = [(x,y) for d,x,y in rows if d.year == an]
        if len(train)<100 or not test:
            continue
        m = ajuster(train)
        controles.append(dict(an=an, n=len(test),
            brier=fmean((probabilite(m,x)-y)**2 for x,y in test),
            constant=fmean((m["reference"]-y)**2 for x,y in test)))
    modele = ajuster([(x,y) for d,x,y in rows])
    modele.update(controles=controles, valide=len(controles)==4 and
                  sum(a["n"] for a in controles)>=100 and
                  all(a["brier"] < a["constant"] for a in controles))
    return modele


def construire(dossier):
    h = charger_cache()
    contexte = defaultdict(list)
    fenetres = {}
    for c,s in h.items():
        barres = [b for b in s if b.volume>0 and b.close>0 and b.date.year>=2017]
        for i in range(20,len(barres)):
            d = barres[i].date.date()
            contexte[d].append(barres[i].close/barres[i-20].close-1)
            fenetres[c,d] = (barres,i)
    rows = defaultdict(list)
    with (dossier/"temoins.csv").open(encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f,delimiter=";"):
            if r["Séances"] != "60":
                continue
            d = date.fromisoformat(r["Date"])
            if d > date(2026,12,11):
                raise ValueError("Lot de calibration non figé")
            s,i = fenetres[r["Titre"],d]
            x = facteurs(s[i-20:i+1],median(contexte[d]))
            rows[r["Signal"]].append((d,x,int(float(r["Net"])>0)))
    return dict(version=VERSION, fin="2026-12-11", horizon=60,
                modeles={g:calibrer(rows[g]) for g in FAMILLES})


if __name__=="__main__":
    resultat = construire(Path(sys.argv[1]))
    ecrire_json_atomique(Path(sys.argv[1])/"calibration.json",resultat)
    print(json.dumps(resultat["modeles"],ensure_ascii=False))
