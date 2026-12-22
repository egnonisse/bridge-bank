"""Comparaison à durée fixe des simulations B du rapport Telegram, cours ajustés."""
import csv
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import mean, median

from ..collecte.history_io import charger_cache
from ..taxation import BROKERAGE_FEE
from ..infrastructure.paths import FUNDAMENTALS_HISTORIQUES

HORIZONS = (30, 60, 90, 180, 365)


def rendement(achat, vente, coupons=0, taux=BROKERAGE_FEE):
    return 100 * ((vente * (1 - taux) + coupons) / (achat * (1 + taux)) - 1)


def comparer(dossier, fin):
    hist = charger_cache()
    cours = {c: {b.date.date(): b for b in bars
                 if b.date.date() <= fin and b.volume > 0 and b.close > 0}
             for c, bars in hist.items()}
    calendrier = sorted(set().union(*cours.values()))
    paiements = json.loads((dossier / "coupons.json").read_text(encoding="utf8"))
    fonds = json.loads(FUNDAMENTALS_HISTORIQUES.read_text(encoding="utf8"))
    flux = defaultdict(list)
    for c, fiche in fonds.items():
        for div in fiche.get("dividendes", []):
            pay = div["paiement"]
            if pay in paiements.get(c, {}) and div.get("ex_date"):
                flux[c].append((div["ex_date"], pay, paiements[c][pay][0]))
    # Date de détachement suppléée pour le coupon SDSC du relevé 2026.
    if not any(p == "2026-10-27" for _, p, _ in flux["SDSC"]):
        flux["SDSC"].append(("2026-10-26", "2026-10-27", 92))

    def mesurer(code, entree, sortie, taux=BROKERAGE_FEE):
        a, b = cours[code].get(entree), cours[code].get(sortie)
        if a and b and a.open > 0:
            cp = sum(v for ex, pay, v in flux[code] if str(entree) < ex <= pay <= str(sortie))
            return rendement(a.open, b.close, cp, taux)

    with (dossier / "alertes.csv").open(encoding="utf-8-sig", newline="") as f:
        lignes = list(csv.DictReader(f, delimiter=";"))
    groupes = defaultdict(list)
    vus = {}
    with (dossier / "horizons.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["ID", "Titre", "Famille", "Entrée", "Jours", "Sortie", "Net %", "Médiane autres %", "Sans frais %", "État"])
        for r in lignes:
            if r["Scénario"] != "B" or r["Catégorie"] not in ("Entrée", "Veille"):
                continue
            c, famille = r["Titre"], r["Famille"]
            for h in HORIZONS:
                cle = (famille, h)
                groupes[cle]
                prefixe = [r["ID"], c, famille, r["Entrée"], h]
                if not r["Entrée"] or r["Statut"] == "Au-dessus du seuil":
                    w.writerow(prefixe + ["", "", "", "", r["Statut"]])
                    continue
                debut = date.fromisoformat(r["Entrée"])
                cible = debut + timedelta(days=h)
                fin_h = next((d for d in calendrier if d >= cible), None)
                if not fin_h:
                    w.writerow(prefixe + ["", "", "", "", "Horizon non atteint"])
                    continue
                net = mesurer(c, debut, fin_h)
                if net is None:
                    w.writerow(prefixe + [fin_h, "", "", "", "Cotation absente"])
                    continue
                pairs = [v for autre in cours if autre != c
                         and (v := mesurer(autre, debut, fin_h)) is not None]
                ref = median(pairs)
                brut = mesurer(c, debut, fin_h, 0)
                unique = debut > vus.get((cle, c), date.min)
                if unique:
                    vus[cle, c] = fin_h
                groupes[cle].append((net, ref, brut, unique))
                w.writerow(prefixe + [fin_h, round(net, 4), round(ref, 4), round(brut, 4),
                                      "Indépendant dans la série" if unique else "Chevauchement"])
    with (dossier / "strategies.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Famille", "Jours", "N", "Gains", "Net moyen %", "Médiane pairs moyenne %",
                    "Sans frais %", "N sans chevauchement", "Net sans chevauchement %", "Écart pairs sans chevauchement (points)"])
        for (famille, h), obs in sorted(groupes.items()):
            if not obs:
                w.writerow([famille, h, 0] + [""] * 7)
                continue
            seuls = [x for x in obs if x[3]]
            w.writerow([famille, h, len(obs), sum(x[0] > 0 for x in obs),
                        *(round(mean(x[i] for x in obs), 3) for i in range(3)), len(seuls),
                        round(mean(x[0] for x in seuls), 3), round(mean(x[0]-x[1] for x in seuls), 3)])


if __name__ == "__main__":
    import sys
    comparer(Path(sys.argv[1]), date.fromisoformat(sys.argv[2]))
