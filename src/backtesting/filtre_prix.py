"""Rejeu apparié chronologique des seuils à 60 séances, hors carnet et BPA."""
import csv
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import fmean

from ..strategie.prix_spec import VERSION_PRIX, controler
from ..infrastructure.ecriture import ecrire_json_atomique
from ..infrastructure.paths import chemin_data
from .entrees_spec import charger_cache, FIN, ecrire
from ..strategie.veille_cloture import FAMILLES


def construire(dossier):
    series = {c:[b for b in s if b.volume>0 and b.close>0 and b.date.date()<=FIN]
              for c,s in charger_cache().items()}
    dates = sorted({b.date.date() for s in series.values() for b in s})
    indices = {d:i for i,d in enumerate(dates)}
    rang = {c:{b.date.date():i for i,b in enumerate(s)} for c,s in series.items()}
    cas = defaultdict(list)
    with (dossier/"temoins.csv").open(encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f,delimiter=";"):
            if r["Séances"]!="60":
                continue
            code = r["Titre"]
            d = date.fromisoformat(r["Date"])
            s = series[code]
            i = rang[code][d]
            fin = dates[indices[d]+60]
            ratio = s[rang[code][fin]].close/s[i].close
            cas[r["Signal"]].append((d,fin,ratio,code,i,float(r["Net"]),float(r["Stress"])))
    facteurs,details,bilan = {},[],[]
    for k in FAMILLES:
        facteurs[k] = fmean(x[2] for x in cas[k])
        for an in range(2023,2027):
            seuil = date(an,1,1)
            train = [x[2] for x in cas[k] if x[1]<seuil]
            if len(train)<100:
                continue
            m = dict(version=VERSION_PRIX,fin=str(date(an-1,12,31)),facteurs={k:fmean(train)})
            gains = []
            for d,fin,ratio,c,i,net,stress in cas[k]:
                if d.year!=an:
                    continue
                s = series[c]
                prix = controler(s[i-89:i+1],d,[k],{},m)
                ouverture = s[i+1].open
                ok = (prix.get("estimation",False) and prix["statut"] != "INVALIDÉ"
                      and prix["support"] <= ouverture <= prix["plafond"])
                gains.append((net,net if ok else 0,stress if ok else 0,ok))
                motif = "support" if ouverture < prix.get("support",0) else prix["motif"]
                details.append((k,d,c,prix["statut"],prix["plafond"],ouverture,ok,net,net if ok else 0,motif))
            if gains:
                bilan.append((k,an,len(gains),sum(x[3] for x in gains),
                              *(fmean(x[j] for x in gains) for j in range(3))))
    ecrire(dossier/"filtre_prix.csv","Famille Année N Retenus Référence Net_filtré Stress_filtré",bilan)
    ecrire(dossier/"filtre_detail.csv","Famille Date Code Diagnostic Plafond Ouverture Retenu Référence Net_filtré Borne",details)
    ecrire_json_atomique(chemin_data("prix_spec_v1.json"),dict(version=VERSION_PRIX,fin=str(FIN),
                              facteurs=facteurs,validation_independante=False))


if __name__=="__main__":
    construire(Path(sys.argv[1]))
