"""Rapprochement du relevé BSTrade du 14 décembre 2026, sans écriture dans data."""
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal as D
from pathlib import Path
import csv
import re
import sys

import pymupdf

from src.infrastructure.paths import PORTFOLIO_FILE, SPEC_POSITIONS, PORTFOLIO_STATE
import json

CODES = {"ECOBANK ETI": "ETIT", "SGB CI": "SGBC", "PALM CI": "PALC",
         "SMB CI": "SMBC", "SOLIBRA CI": "SLBC", "SONATEL SN": "SNTS",
         "ONATEL BF": "ONTBF"}
FIN = date(2026, 12, 14)
SPLIT = date(2026, 10, 26)


def lire_mouvements(doc):
    for page in list(doc)[2:]:
        lignes = defaultdict(list)
        for x, y, _, _, mot, *_ in page.get_text("words"):
            lignes[round(y)].append((x, mot))
        for y, mots in sorted(lignes.items()):
            mots.sort()
            if not re.fullmatch(r"\d\d/\d\d/2026", mots[0][1]):
                continue
            jour = datetime.strptime(mots[0][1], "%d/%m/%Y").date()
            lib = " ".join(m for x, m in mots[1:] if x < 430)
            debit = "".join(m for x, m in mots if 430 <= x < 506)
            credit = "".join(m for x, m in mots if x >= 506)
            if bool(debit) == bool(credit):
                raise ValueError(f"Colonnes ambiguës page {page.number+1}, ligne {y}")
            montant = D(credit) if credit else -D(debit)
            code = next((v for k, v in CODES.items() if k in lib), "")
            qte = re.search(r"(\d+) Actions?", lib)
            nature = next((n for motif, n in [
                ("Acquisitions", "achat"), ("Cessions", "vente"), ("Encaissements", "dividende"),
                ("Versements", "apport"), ("Dépôt", "apport"), ("Retraits", "retrait"),
                ("Frais accès", "web"), ("FRAIS DE TENUE", "tenue"),
                ("Commissions des Droits", "garde"), ("Commissions de valorisation", "valorisation")
            ] if lib.startswith(motif)), None)
            if not nature or (nature in ("achat", "vente", "dividende") and not code):
                raise ValueError(f"Libellé non reconnu page {page.number+1}, ligne {y}")
            if (montant > 0) != (nature in ("apport", "vente", "dividende")):
                raise ValueError("Sens incompatible")
            yield jour, nature, code, int(qte[1]) if qte else 0, montant


def bilan(mouvements, cours):
    q, cout, realise, dividendes, totaux = [Counter() for _ in range(5)]
    split = False
    for jour, nature, c, n, flux in mouvements:
        if not split and jour >= SPLIT:
            q["SNTS"] *= 10
            split = True
        totaux[nature] += flux
        if nature == "achat":
            q[c] += n
            cout[c] -= flux
        elif nature == "vente":
            if not 0 < n <= q[c]:
                raise ValueError(f"Quantité vendue invalide {c}")
            part = cout[c] * n / q[c]
            realise[c] += flux - part
            cout[c] -= part
            q[c] -= n
        elif nature == "dividende":
            dividendes[c] += flux
    if not split and FIN >= SPLIT:
        q["SNTS"] *= 10
    marche = {c: cours[c] * n if n else D(0) for c, n in q.items()}
    return q, cout, realise, dividendes, totaux, marche


def tri(flux, valeur, fin):
    def solde(taux):
        return sum(float(m) * (1 + taux) ** ((fin-j).days / 365) for j, m in flux) - float(valeur)
    a, b = -.9999, 10.
    if solde(a) * solde(b) > 0:
        raise ValueError("TRI non encadré")
    for _ in range(100):
        milieu = (a+b)/2
        if solde(milieu) > 0:
            b = milieu
        else:
            a = milieu
    return (a+b)/2


def positions(doc):
    contenu = " ".join(doc[1].get_text().split())
    cours, quantites, gains = {}, {}, {}
    for titre, code in CODES.items():
        if code == "ETIT":
            continue
        ligne = contenu.split(titre+" ", 1)[1]
        quantites[code] = int(ligne.split()[0])
        chiffres = re.findall(r"-?\d{1,3}(?: \d{3})*\.\d{3}", ligne.split(" ", 1)[1])
        cours[code], gains[code] = [D(x.replace(" ", "")) for x in chiffres[1:3]]
    return cours, quantites, gains


def controler(pdf):
    with pymupdf.open(pdf) as doc:
        if len(doc) != 4 or "14 décembre 2026" not in doc[0].get_text():
            raise ValueError("Relevé du 14/12/2026 requis")
        mouvements = list(lire_mouvements(doc))
        cours, quantites, gains = positions(doc)
        recap = doc[0].get_text().split("ACTIONS COTEES")[-1].split("Compte Titre")[0]
        chiffres = [D(n.replace(" ", "")) for n in re.findall(r"\d[\d ]*\.\d{3}", recap)]
    q, cout, realise, div, totaux, marche = bilan(mouvements, cours)
    solde = sum(totaux.values())
    valeur = sum(marche.values())
    ecart = chiffres[3] - solde
    if (abs(ecart) > D("0.001") or chiffres != [0, valeur, 0, chiffres[3], 0, valeur + chiffres[3]]
            or +q != Counter(quantites)):
        raise ValueError(f"Écart de rapprochement {chiffres} {valeur} {solde} {q}")
    flux = [(j,m) for j,n,_,_,m in mouvements if n in ("apport","retrait")]
    frais = -sum(totaux[k] for k in ("tenue","web","valorisation","garde"))
    resultat = valeur + solde - sum(v for _,v in flux)
    if abs(resultat - (sum(realise.values())+valeur-sum(cout.values())+sum(div.values())-frais)) > D(".001"):
        raise ValueError("Écart sur le résultat")
    return mouvements, cours, gains, flux, resultat + ecart, frais, ecart


def exporter(pdf, destination):
    m, prix, pv, flux, res, frais, ecart = controler(pdf)
    q, cout, realise, div, totaux, marche = bilan(m, prix)
    cash = sum(totaux.values()) + ecart
    valeur = cash + sum(marche.values())
    dossier = Path(destination)
    dossier.mkdir(parents=True, exist_ok=True)
    with (dossier / "mouvements.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["Date", "Nature", "Titre", "Quantité", "Débit", "Crédit", "Solde recalculé"])
        cumul = D(0)
        for j, nature, c, n, v in m:
            cumul += v
            writer.writerow([j, nature, c, n or "", *[str(x).replace(".", ",") for x in
                             (max(-v, 0), max(v, 0), cumul)]])
    local = Counter()
    for chemin in (PORTFOLIO_FILE, SPEC_POSITIONS):
        for titre in json.loads(chemin.read_text(encoding="utf-8")):
            if not titre["closed"]:
                local[titre["code"]] += titre["quantity"]
    etat = json.loads(PORTFOLIO_STATE.read_text(encoding="utf-8"))
    if any(abs(marche[c] - cout[c] - v) > D("0.05") for c, v in pv.items()):
        raise ValueError("Écart entre CMP et plus-values du relevé")
    print(f"{len(m)} mouvements, quantités locales conformes : {local == +q}")
    print(f"Cash du relevé {cash}, écart de calcul {ecart}, écart local {cash - D(str(etat['cash']))}")
    print(f"Valeur {valeur}, gain {res}, frais hors ordres {frais}, TRI annualisé {tri(flux,valeur,FIN):.4%}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("python -m scripts.rapprocher_releve RELEVE.pdf DOSSIER_PRIVE")
    exporter(sys.argv[1], sys.argv[2])
