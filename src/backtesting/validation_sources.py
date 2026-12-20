"""Contrôles des livrables réels, sans modification des séries."""
from pathlib import Path
import json
import csv
import math
from statistics import fmean
from ..collecte.archives_brvm import ROOT
from ..infrastructure.ecriture import ecrire_json_atomique


def lire(p):
    with p.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f,delimiter=";"))


def verifier(dest):
    info=json.loads((dest/"controle.json").read_text(encoding="utf8"))
    idx=lire(dest/"composite.csv")
    dates=[r["Date"] for r in idx]
    ecarts=lire(dest/"ecarts.csv")
    lignes=lire(dest/"traces.csv")
    total=[x for x in lire(dest/"comparatif.csv") if x["Période"]=="Total"]
    checks={
        "Composite_2018_2026":sum(d>="2018" for d in dates)==2217 and dates==sorted(set(dates))
                               and all(0<float(x["Clôture"])<math.inf for x in idx),
        "Composite_2017":info["manques_2017"]==0 and info["annee2017"]==info["bfin_2017"]==247,
        "Ecarts_documentes":len(ecarts)==info["ecarts"] and all(x["Accord"]=="BFIN_BOC" for x in ecarts),
        "Comptes":all(len(lire(dest/(k+".csv")))==info[k]>0 for k in ("fund_annual","fund_quarterly")),
        "Quatre_methodes":len(total)==6 and len(lignes)==6*info["cas"],
        "Dates":all(x["Signal"]<x["Entrée"]<=x["Fin"] if x["Entrée"]
                    else float(x["Net"])==0 for x in lignes),
        "Recalcul":all(abs(fmean(float(x["Net"]) for x in lignes if x["Méthode"]==m["Méthode"])
                           -float(m["Net"]))<.00002 for m in total),
        "Repli":all(int(a["Entrées"])>=int(b["Entrées"]) for a,b in zip(total[3:],total[4:])),
        "Archive":info["carnets_valides"]>0 and info["intra_jours_titres"]>0
    }
    limites={
        "Séances_manquantes_2017":info["manques_2017"],
        "Séances_manquantes_après_2017":info["manques"]-info["manques_2017"],
        "Variables_sans_validation_60": [x["Variable"] for x in lire(dest/"apport.csv") if not int(x["N"])],
        "Séances_avec_écarts":len({x["Date"] for x in ecarts}),
        "Suivi_prospectif_indépendant":False,
    }
    rapport=dict(controles=checks,limites=limites,activation=False)
    ecrire_json_atomique(dest/"validation.json",rapport)
    if not all(checks.values()):
        raise ValueError(rapport)
    return rapport


if __name__=="__main__":
    print(verifier(ROOT.parent/"sept"))
