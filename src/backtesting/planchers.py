"""Stress par blocs de rendements trimestriels, sur capital virtuel."""
import csv
from collections import defaultdict
from datetime import date
from pathlib import Path
from random import Random
from statistics import fmean
import sys

from .entrees_spec import ecrire


def trajectoires(series, n=5000, horizon=20):
    if not series or any(x < -100 for x in series):
        raise ValueError("Série de rendements invalide")
    rng = Random(20261215)
    minimas = []
    for _ in range(n):
        capital = plancher = 1.
        for x in rng.choices(series,k=horizon):
            capital *= 1+x/100
            plancher = min(plancher,capital)
        minimas.append(plancher)
    return [100*fmean(v<=limite for v in minimas) for limite in (.8,.5,.1,0)]


def run(dossier):
    groupes = defaultdict(lambda:defaultdict(list))
    with (dossier/"walk_traces.csv").open(encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f,delimiter=";"):
            d = date.fromisoformat(r["Date"])
            for cout in ("Net","Stress"):
                groupes[r["Signal"],cout][d.year,(d.month-1)//3].append(float(r[cout]))
    lignes = []
    for (nom, cout), trimestres in sorted(groupes.items()):
        blocs = [fmean(t) for t in trimestres.values()]
        lignes.append([nom,cout,len(blocs),*trajectoires(blocs)])
    ecrire(dossier/"planchers.csv","Signal Frais Blocs P_perte20 P_perte50 P_perte90 P_ruine",lignes)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
