"""Contrôle local du plan. Aucune connexion au courtier."""
import argparse
import csv
import hashlib
import math
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import mean

from .horizons import HORIZONS

FAMILLES = {
    "Noyau": ("Ordre", "Limite"),
    "Renforcement": ("Renfort", "Concentration"),
    "Value": ("Value", "Analyse"),
    "Rebond": ("Rebond", "Début"),
    "Panique": ("Panique",),
    "Cassure": ("Cassure",),
    "Radar": ("Radar", "Éveil"),
    "Spéculation": ("Spéculation", "Pari"),
}
DEBUT = date(2026, 12, 15)
SEUIL = 30
MESURES = {"Indépendant dans la série", "Chevauchement"}
EXCLUS = {"Horizon non atteint", "Au-dessus du seuil", "Indisponible", "Cotation absente"}


def charger(fichier):
    series = defaultdict(list)
    ids = defaultdict(set)
    with fichier.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            cle = (r["ID"], r["Titre"], r["Famille"])
            h = int(r["Jours"])
            if not all(cle) or h not in HORIZONS or h in ids[cle]:
                raise ValueError(f"Clé absente, doublon ou durée invalide {cle} {h}")
            ids[cle].add(h)
            if r["État"] in EXCLUS:
                continue
            if r["État"] not in MESURES:
                raise ValueError(r["État"])
            a, b = map(date.fromisoformat, (r["Entrée"], r["Sortie"]))
            net, ref = float(r["Net %"]), float(r["Médiane autres %"])
            if (b - a).days < h or b > date.today() or not all(map(math.isfinite, (net, ref))):
                raise ValueError(f"Mesure invalide {cle} {h}")
            series[r["Famille"], h].append((a, r["ID"], r["Titre"], b, net, net-ref))
    if not ids or any(d != set(HORIZONS) for d in ids.values()):
        raise ValueError("Export vide ou horizons incomplets")
    inconnues = {k[2] for k in ids} - set(sum(FAMILLES.values(), ()))
    if inconnues:
        raise ValueError(f"Familles à classer {inconnues}")
    return series, len(ids)


def retenir(lignes):
    fin = {}
    for ligne in sorted(lignes):
        debut, _, titre, sortie, *_ = ligne
        if debut > fin.get(titre, date.min):
            fin[titre] = sortie
            yield ligne


def bilan(lignes):
    obs = list(retenir(lignes))
    if not obs:
        return "0 | — | — | — | En attente"
    n = len(obs)
    poids = Counter(x[2] for x in obs)
    net = mean(x[4] for x in obs)
    ecart = mean(x[5] for x in obs)
    if n < SEUIL or len(poids) < 5 or max(poids.values()) / n > .30:
        etat = "Échantillon insuffisant"
    elif net <= 0 or ecart <= 0:
        etat = "Critères manqués"
    else:
        etat = "À examiner"
    return f"{n} | {len(poids)} | {net:+.2f} % | {ecart:+.2f} | {etat}"


def rapport(fichier):
    series, n = charger(fichier)
    texte = ["# Suivi des corrections", "", f"{n} occurrences contrôlées sur cinq horizons.",
             f"Empreinte SHA-256 de l’export `{hashlib.sha256(fichier.read_bytes()).hexdigest()}`",
             "", "Le net moyen et l’écart moyen aux pairs portent sur les mêmes cas sans chevauchement. "
             "L’écart est exprimé en points. Les seuils servent à la revue humaine uniquement."]
    for futur in (False, True):
        texte += ["", "## " + ("Suivi des entrées depuis le 15 décembre 2026" if futur else "Diagnostic initial"),
                  "", "| Stratégie | Jours | Cas | Titres | Net | Écart | Revue |",
                  "|---|---:|---:|---:|---:|---:|---|"]
        for nom, familles in FAMILLES.items():
            for h in HORIZONS:
                lignes = [x for k in familles for x in series[k, h] if (x[0] >= DEBUT) == futur]
                texte.append(f"| {nom} | {h} | {bilan(lignes)} |")
    return "\n".join(texte) + "\n"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("dossier", type=Path)
    cli.add_argument("--verifier", choices=FAMILLES)
    args = cli.parse_args()
    contenu = rapport(args.dossier / "horizons.csv")
    cible = args.dossier / "suivi-corrections.md"
    cible.write_text(contenu, encoding="utf8")
    print(cible)
    if args.verifier:
        series, _ = charger(args.dossier / "horizons.csv")
        longs = {"Noyau", "Renforcement", "Value"}
        for h in ((180, 365) if args.verifier in longs else (30, 60)):
            cas = [x for k in FAMILLES[args.verifier] for x in series[k, h] if x[0] >= DEBUT]
            if not bilan(cas).endswith("À examiner"):
                print(f"{args.verifier} à {h} jours — revue bloquée")
                raise SystemExit(2)
