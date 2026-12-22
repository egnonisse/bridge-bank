"""Rejeu de l'export Telegram, sans accès au courtier."""
import argparse
import csv
import hashlib
import json
import re
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import mean, median

from ..collecte.history_io import charger_cache
from ..collecte.divisions_officielles import charger
from ..strategie.spec_profiles import rsi
from ..strategie.speculation import STOP_LOSS, TAKE_1, TAKE_2, TAKE_3, TRAILING
from ..taxation import commission, BROKERAGE_FEE, CUSTODY_ANNUAL
from ..infrastructure.paths import FUNDAMENTALS_HISTORIQUES
from .plan_corrections import FAMILLES, DEBUT, retenir
from .horizons import HORIZONS

GROUPES = {k: nom for nom, famille in FAMILLES.items() for k in famille}
CAPITAL = 100_000


def lire(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def decisions(messages):
    """Seul le bloc du candidat courant peut fournir son verdict."""
    actif = None
    for m in messages:
        t = "".join(z if isinstance(z, str) else z["text"] for z in m["text"])
        heure = datetime.fromtimestamp(int(m["date_unixtime"]), timezone.utc)
        if actif and (m["id"] != actif[0]+1 or (heure-actif[2]).total_seconds() > 600):
            actif = None
        for match in re.finditer(r"🔎 CANDIDAT ([A-Z]+)\b|Verdict\s*:\s*(✅|❌|⚠)", t):
            if match[1]:
                actif = (m["id"], match[1], heure)
            elif actif:
                yield actif[0], actif[1], heure.date(), match[2], m["id"]
                actif = None


def confirmation(groupe, avant, apres):
    """Indice d'ouverture admissible après confirmation à la clôture."""
    if groupe == "Panique":
        valeurs = rsi(avant + apres)
        for i in range(len(avant), len(valeurs)):
            if valeurs[i-1] is not None and valeurs[i-1] < 30 < valeurs[i]:
                return i-len(avant)+1, "RSI repasse au-dessus de 30"
        return None, "RSI sans franchissement"
    n = 250 if groupe == "Cassure" else 60
    if len(avant) < n:
        return None, "historique court"
    seuil = max(avant[-n:]) if n == 250 else min(avant[-n:])*1.10
    for i in range(1, len(apres)):
        if min(apres[i-1:i+1]) > seuil:
            return i+1, f"deux clôtures > {seuil:.3f}"
    return None, f"pas de double clôture > {seuil:.3f}"


def sorties(bar, prix, stop, palier, initial, reste):
    """Stop prioritaire si le chemin intrajournalier est inconnu."""
    if bar.low <= stop:
        return [(reste, min(bar.open, stop), "stop")], stop, palier
    ordres = []
    for j, seuil in enumerate((TAKE_1, TAKE_2, TAKE_3)):
        cible = prix*(1+seuil)
        if j < palier or bar.high < cible:
            continue
        q = reste if j == 2 else initial//3
        if q:
            ordres.append((q, cible, f"palier {j+1}"))
            reste -= q
        palier = j+1
        stop = max(stop, prix)
    if palier >= 2:
        stop = max(stop, bar.high*(1-TRAILING))
    return ordres, stop, palier


def simuler(jours, bars, flux, facteur, depart, plafond, spec, stress):
    frais = commission if stress else lambda x: x*BROKERAGE_FEE
    glisse = .005 if stress else 0
    cash = CAPITAL
    journal, courbe = [], {}
    q = initial = palier = 0
    motif = "liquidités"
    dernier = 0
    for d in jours:
        b = bars.get(d)
        if d == depart:
            if not b or not b.open:
                raise ValueError(f"Ouverture absente {d}")
            prix = b.open*(1+glisse)
            if plafond and prix > plafond:
                motif = "plafond dépassé"
            else:
                lot = facteur(d)
                initial = int(cash//(prix*lot))*lot
                while initial and initial*prix + frais(initial*prix) > cash:
                    initial -= lot
                q = initial
                if q:
                    cash -= q*prix + frais(q*prix)
                    stop = prix*(1-STOP_LOSS)
                    journal.append(f"{d} achat {q/lot:g} × {prix*lot:.3f}")
                    motif = "investi"
                else:
                    motif = "budget insuffisant"
        if q:
            if b:
                dernier = b.close
            if (not b and d == jours[-1]) or (spec and (not b or min(b.low, b.high, b.open) <= 0)):
                raise ValueError(f"Cotation absente {d}")
            for ex, pay, montant in flux:
                if depart < ex == d and pay <= jours[-1]:
                    cash += q*montant
                    journal.append(f"droit {d} payé {pay} +{q*montant:.2f}")
            if stress:
                cash -= q*dernier*CUSTODY_ANNUAL/250
            ventes = []
            if spec:
                ventes, stop, palier = sorties(b, prix, stop, palier, initial, q)
            if d == jours[-1]:
                ventes.append((q-sum(x[0] for x in ventes), b.close, "fin"))
            for nb, cours, raison in ventes:
                if nb:
                    produit = nb*cours*(1-glisse)
                    cash += produit-frais(produit)
                    q -= nb
                    journal.append(f"{d} {raison} {nb/facteur(d):g} × {cours*facteur(d)*(1-glisse):.3f}")
        valeur = q*dernier if q else 0
        courbe[d] = (cash+valeur, valeur)
    return motif, cash-CAPITAL, courbe, " / ".join(journal)


def portefeuille(cas, index):
    """Capital affecté dès le début, une enveloppe par occurrence, sans levier."""
    capital = sommet = len(cas)*CAPITAL
    perte = poids = 0
    for d in sorted({j for x in cas for j in x[index][2]}):
        total = capital
        positions = defaultdict(float)
        for x in cas:
            _, gain, trajet, _ = x[index]
            if d in trajet:
                v, position = trajet[d]
                total += v-CAPITAL
                positions[x[0]] += position
            elif d > max(trajet):
                total += gain
        sommet = max(sommet, total)
        perte = min(perte, total/sommet-1)
        poids = max(poids, max(positions.values(), default=0)/total)
    return perte*100, poids*100


def lancer(root, telegram, fin):
    source = root/"alertes.csv"
    with source.open(encoding="utf-8-sig", newline="") as f:
        lignes = [x for x in csv.DictReader(f, delimiter=";") if x["Scénario"] == "B"
                  and x["Catégorie"] in ("Entrée", "Veille")]
    lignes.sort(key=lambda r: (r["UTC"], int(r["ID"])))
    if not lignes or len({(r["ID"], r["Titre"]) for r in lignes}) != len(lignes):
        raise ValueError("Export vide ou dupliqué")
    decisions_lues = list(decisions(lire(telegram)["messages"]))
    hist = charger_cache()
    marches = {c: {b.date.date(): b for b in bars if b.volume and b.close > 0 and b.date.date() <= fin}
               for c, bars in hist.items()}
    calendrier = sorted(set().union(*marches.values()))
    operations = charger()
    fonds = FUNDAMENTALS_HISTORIQUES
    coupons = lire(root/"coupons.json")
    flux = defaultdict(list)
    for c, fiche in lire(fonds).items():
        for div in fiche.get("dividendes", []):
            pay = div["paiement"]
            if pay in coupons.get(c, {}) and div.get("ex_date"):
                flux[c].append((date.fromisoformat(div["ex_date"]), date.fromisoformat(pay),
                                coupons[c][pay][0]))
    if not any(p == date(2026, 10, 27) for _, p, _ in flux["SDSC"]):
        flux["SDSC"].append((date(2026, 10, 26), date(2026, 10, 27), 92))
    if fin > date.today() or fin > max(calendrier):
        raise ValueError("Clôture finale non disponible")
    details = []
    temoins = {}
    groupes = defaultdict(list)
    for h in HORIZONS:
        for stress in (False, True):
            occupe = {}
            for r in lignes:
                c = r["Titre"]
                g = GROUPES[r["Famille"]]
                signal = date.fromisoformat(r["UTC"][:10])
                lot = "initial" if signal < DEBUT else "prospectif"
                cout = "stress" if stress else "normal"
                cle = (lot, g, h, cout)
                ligne = [*cle, r["ID"], c, signal]
                details.append(ligne)
                suivant = next((d for d in calendrier if d > signal), None)
                if not suivant:
                    ligne.append("ouverture future")
                    continue
                terme = next((d for d in calendrier if d >= suivant+timedelta(days=h)), None)
                if not terme:
                    ligne.append("horizon incomplet")
                    continue
                jours = [d for d in calendrier if suivant <= d <= terme]
                bars = marches[c]
                if suivant not in bars or terme not in bars:
                    ligne.append("cotation absente")
                    continue

                def facteur(d, code=c):
                    f = 1
                    for op in operations.get(code, []):
                        if op.date > d.isoformat():
                            f *= op.facteur
                    if f < 1 or int(f) != f:
                        raise ValueError("Parité non entière")
                    return int(f)

                limite = float((r["Seuil"] or "0").replace(",", "."))/facteur(signal)
                depart, regle = suivant, "contrôle nominal et coupon"
                if g in ("Panique", "Cassure", "Rebond"):
                    avant = [b.close for d, b in bars.items() if d < signal]
                    dates = [d for d in bars if signal <= d < terme]
                    apres = [bars[d].close for d in dates]
                    index, regle = confirmation(g, avant, apres)
                    depart = next((d for d in jours if index and d > dates[index-1]), None)
                    if g == "Cassure" and len(avant) >= 250:
                        rechute = any(bars[d].close <= max(avant[-250:]) for d in jours[:5] if d in bars)
                        regle += f" / retour sous sommet à 5 séances = {rechute}"
                if g == "Renforcement":
                    if signal <= occupe.get((lot, c), date.min):
                        depart, regle = None, "rappel pendant position"
                    else:
                        regle = "premier signal"
                if g in ("Value", "Radar"):
                    preuves = [(d, avis, ident) for _, code, d, avis, ident in decisions_lues
                               if code == c and int(r["ID"]) <= ident and signal <= d < terme]
                    depart, regle = None, "aucun verdict archivé"
                    if preuves:
                        d, avis, ident = min(preuves, key=lambda z: (z[0], z[2]))
                        regle = f"verdict {ident} {avis}"
                        if avis == "✅":
                            depart = next((j for j in jours if j > d), None)
                if g == "Spéculation":
                    regle = "stop et paliers"
                try:
                    args = jours, bars, flux[c], facteur
                    base = simuler(*args, suivant, limite, False, stress)
                    variante = simuler(*args, depart, limite, g == "Spéculation", stress)
                except ValueError as ex:
                    ligne.append(str(ex))
                    continue
                if g == "Renforcement" and variante[0] == "investi":
                    occupe[lot, c] = terme
                ref = (suivant, terme, c, stress)
                if ref not in temoins:
                    autres = []
                    for code, serie in marches.items():
                        if code == c or suivant not in serie or terme not in serie:
                            continue
                        try:
                            autres.append(simuler(jours, serie, flux[code], lambda d: facteur(d, code),
                                                   suivant, 0, False, stress)[1])
                        except ValueError:
                            continue
                    temoins[ref] = median(autres)
                groupes[cle].append((c, base, variante, suivant, r["ID"], terme, temoins[ref]))
                ligne.extend(["mesuré", suivant, terme, regle, base[0], variante[0],
                              round(base[1], 2), round(variante[1], 2), round(variante[1]-base[1], 2),
                              base[3], variante[3], round(temoins[ref], 2)])
    with (root/"rejeu.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow("Lot Groupe Jours Coûts ID Titre Signal Statut Début Fin Règle Base Variante Net_base_F Net_variante_F Delta_F Journal_base Journal_variante Médiane_pairs_F".split())
        w.writerows(details)
    rapport = ["# Comparaison des variantes", "", f"Clôtures jusqu’au {fin}. {len(lignes)} signaux. "
               "Une enveloppe de 100 000 F par signal, liquidités incluses. "
               "Les écarts sont des points de rendement moyen. Les baisses maximales sont mesurées en clôture sur le portefeuille du groupe.",
               "", "Les répétitions sont conservées pour mesurer leur coût. Aucun résultat ne vaut autorisation de mise en production."]
    for lot in ("initial", "prospectif"):
        for cout in ("normal", "stress"):
            rapport += ["", f"## Lot {lot} • {cout}", "",
                        "| Groupe | J | Cas | Achats base → variante | Base % | Variante % | Écart | Baisse max % base → variante | Poids max % base → variante |",
                        "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
            for g in FAMILLES:
                for h in HORIZONS:
                    cas = groupes[lot, g, h, cout]
                    if not cas:
                        rapport.append(f"| {g} | {h} | 0 | — | — | — | — | — | — |")
                        continue
                    a, b = [mean(x[i][1] for x in cas)*100/CAPITAL for i in (1, 2)]
                    (da, pa), (db, pb) = [portefeuille(cas, i) for i in (1, 2)]
                    na, nb = [sum(x[i][0] == "investi" for x in cas) for i in (1, 2)]
                    rapport.append(f"| {g} | {h} | {len(cas)} | {na} → {nb} | {a:.2f} | {b:.2f} | "
                                   f"{b-a:+.2f} | {da:.2f} → {db:.2f} | {pa:.2f} → {pb:.2f} |")
    rapport += ["", "## Contrôle sans chevauchement", "",
                "Uniquement les achats de la variante. Écart moyen à la médiane des autres titres "
                "achetés dès le départ de la fenêtre. Aucune promotion automatique.",
                "", "| Lot | Coûts | Groupe | J | Achats retenus | Titres | Net % | Écart pairs (points) |",
                "|---|---|---|---:|---:|---:|---:|---:|"]
    for (lot, g, h, cout), cas in sorted(groupes.items()):
        achats = list(retenir((j, ident, c, fin_j, v[1], v[1]-ref)
                             for c, _, v, j, ident, fin_j, ref in cas if v[0] == "investi"))
        if achats:
            net = mean(x[4] for x in achats)*100/CAPITAL
            ecart = mean(x[5] for x in achats)*100/CAPITAL
            rapport.append(f"| {lot} | {cout} | {g} | {h} | {len(achats)} | "
                           f"{len({x[2] for x in achats})} | {net:.2f} | {ecart:+.2f} |")
    rapport += ["", "## Empreintes SHA-256"]
    for p in (source, telegram, root/"coupons.json", fonds, Path(__file__), root/"rejeu.csv"):
        rapport.append(f"- {p.name}  `{hashlib.sha256(p.read_bytes()).hexdigest()}`")
    (root/"variantes.md").write_text("\n".join(rapport)+"\n", encoding="utf8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("dossier", type=Path)
    cli.add_argument("telegram", type=Path)
    cli.add_argument("fin", type=date.fromisoformat)
    args = cli.parse_args()
    lancer(args.dossier, args.telegram, args.fin)
