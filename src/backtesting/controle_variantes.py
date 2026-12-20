"""Contrôle de passage par variante. Aucune mise en production automatique."""
import csv
import sys
from pathlib import Path
import hashlib
from datetime import date

from .plan_corrections import FAMILLES, bilan



def controler(dossier):
    with (dossier/"rejeu.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    report = (dossier/"variantes.md").read_text(encoding="utf8").split("## Contrôle sans")[0]
    empreinte = hashlib.sha256((dossier/"rejeu.csv").read_bytes()).hexdigest()
    if empreinte not in (dossier/"variantes.md").read_text(encoding="utf8"):
        raise ValueError("Rejeu modifié depuis la simulation")
    data = {}
    phase = None
    for ligne in report.splitlines():
        if ligne.startswith("## Lot "):
            phase = tuple(ligne.removeprefix("## Lot ").split(" • "))
        if ligne.startswith("| ") and phase:
            v = [x.strip() for x in ligne.strip("|").split("|")]
            if v[0] in FAMILLES:
                data[phase + (v[0], v[1])] = v
    result = ["# Décisions de contrôle", "", "Contrôle technique sur le lot prospectif uniquement. "
              "La revue manuelle reste obligatoire.", ""]
    for g in FAMILLES:
        result.append(f"## {g}")
        ok = True
        for h in (("180", "365") if g in ("Noyau","Renforcement","Value") else ("30","60")):
            for cout in ("normal", "stress"):
                k = ("prospectif", cout, g, h)
                table = data[k]
                sel = [r for r in rows if (r["Lot"], r["Coûts"], r["Groupe"], r["Jours"]) == k]
                mesures = [r for r in sel if r["Statut"] == "mesuré"]
                if len(mesures) != int(table[2]):
                    raise ValueError("Nombre de mesures incohérent")
                achats = []
                for r in mesures:
                    if r["Variante"] == "investi":
                        n = float(r["Net_variante_F"])
                        achats.append((date.fromisoformat(r["Début"]), r["ID"], r["Titre"],
                                       date.fromisoformat(r["Fin"]), n, n-float(r["Médiane_pairs_F"])))
                avis = bilan(achats).split("|")[-1].strip()
                if avis == "À examiner":
                    avant, apres = map(float, table[7].split(" → "))
                    if float(table[6]) <= 0 or apres < avant:
                        avis = "Gain ou risque défavorable"
                    elif any(r["Statut"] not in ("mesuré", "ouverture future", "horizon incomplet") for r in sel):
                        avis = "Données incomplètes"
                ok &= avis == "À examiner"
                result.append(f"- {h} jours, {cout} — {avis} ({len(achats)} achats avant dédoublonnage)")
        result.append("Revue humaine possible" if ok else "Validation bloquée")
        result.append("")
    (dossier/"decisions.md").write_text("\n".join(result), encoding="utf8")


if __name__ == "__main__":
    controler(Path(sys.argv[1]))
