"""Mesures sur les sept cohortes du noyau. Exécution locale sans réseau."""
import csv
import sys
from datetime import date
from math import isclose, sqrt
from statistics import mean, stdev

from scripts.tester_noyau import CAPITAL, COHORTES
from src.backtesting.backtest_noyau import backtester_noyau, valeurs_quotidiennes
from src.backtesting.base_noyau import charger_fondamentaux_noyau
from src.backtesting.challenge_validateur import charger_historique


def ratios(valeurs):
    """Annualisation sur les séances observées, taux de référence et cible nuls."""
    jours = sorted(valeurs)
    if len(jours) < 3 or min(valeurs.values()) <= 0:
        raise ValueError("Trois valeurs positives au minimum sont nécessaires")
    duree = (date.fromisoformat(jours[-1]) - date.fromisoformat(jours[0])).days / 365.25
    rendements = [valeurs[b] / valeurs[a] - 1 for a, b in zip(jours, jours[1:])]
    moyenne = mean(rendements) * sqrt(len(rendements) / duree)
    vol = stdev(rendements)
    baisse = sqrt(mean(min(0, r) ** 2 for r in rendements))
    return (100 * ((valeurs[jours[-1]] / valeurs[jours[0]]) ** (1 / duree) - 1),
            moyenne / vol if vol else None, moyenne / baisse if baisse else None)


def main():
    hist = charger_historique()
    hf = charger_fondamentaux_noyau()
    if not hist or not hf:
        raise SystemExit("Caches incomplets")
    fin = max(str(b.date)[:10] for bars in hist.values() for b in bars)
    sortie = csv.writer(sys.stdout, lineterminator="\n")
    sortie.writerow(["debut", "fin", "titres", "prix_pct", "avec_cash_pct", "total_pct",
                     "drawdown_pct", "annualise_pct", "sharpe", "sortino",
                     "entrees_volume_insuffisant_ou_inconnu"])
    for debut in COHORTES:
        res = backtester_noyau(hist, hf, debut, fin, CAPITAL)
        if not res.positions:
            raise ValueError(f"Aucune ligne pour {debut}")
        valeurs = dict(valeurs_quotidiennes(hist, res.positions, debut, fin, res.liquidites))
        if not isclose(valeurs[max(valeurs)], res.valeur_finale):
            raise ValueError(f"Écart de valorisation pour {debut}")
        alertes = 0
        for p in res.positions:
            barre = next(b for b in hist[p.code] if str(b.date)[:10] == p.date_entree)
            if (barre.volume or 0) < p.capital_initial / p.cours_entree:
                alertes += 1
        mesures = (res.rendement_vs_prix_seul_pct, res.rendement_sans_reinvestissement_pct,
                   res.rendement_total_pct, res.drawdown_max_pct, *ratios(valeurs))
        sortie.writerow([debut, fin, res.nb_titres,
                         *(round(v, 3) if v is not None else "" for v in mesures), alertes])


if __name__ == "__main__":
    main()
