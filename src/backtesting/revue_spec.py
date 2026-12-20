"""Assembler les preuves sans autoriser d'ordre."""
import csv
import hashlib
import json
import sys
from pathlib import Path
from ..strategie.veille_cloture import VERSION, FAMILLES
from ..strategie.qualification_spec import prospective
from ..infrastructure.ecriture import ecrire_json_atomique


def tableau(p):
    with p.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f,delimiter=";"))


def assembler(source, data):
    chemins = [source/n for n in ("calibration.json","walk_bilan.csv","sorties.csv","temoins.csv")]
    preuve = json.loads(chemins[0].read_text(encoding="utf8"))
    if preuve["version"] != VERSION or preuve["horizon"] != 60:
        raise ValueError("Protocole différent")
    walk = {r["Signal"]:r for r in tableau(chemins[1])}
    reference = tableau(chemins[2])
    preuve["empreintes"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in chemins}
    preuve["historique"] = {}
    suivi = data/"suivi_veille_v1.json"
    rapport = json.loads(suivi.read_text(encoding="utf8")) if suivi.exists() else {}
    from ..strategie.prix_spec import VERSION_PRIX
    fichier = data/"prix_spec_v1.json"
    prix = json.loads(fichier.read_text(encoding="utf8")) if fichier.exists() else {}
    valide = prix.get("version")==VERSION_PRIX and prix.get("validation_independante") is True
    lignes = ["# Revue des alertes spéculatives", "",
              "Les critères sont cumulatifs. Le budget et les informations datées sont revérifiés pour chaque alerte. Aucun ordre automatique.",
              "", "| Famille | Glissant | Conservation 60 séances | Score | Cas prospectifs retenus | Revue |",
              "|---|---|---|---|---:|---|"]
    if not valide:
        lignes[2:2] = ["Filtre de prix expérimental. Revue bloquée.", ""]
    for g in FAMILLES:
        lot = {x["Période"]:x for x in reference if x["Signal"]==g and
               x["Séances"]=="60" and x["Sortie"]=="Conservation"}
        fixe = all(lot[p]["Critères_historiques"]=="True" for p in ("2017-2022","2023-2025","2026"))
        glissant = walk[g]["Admissible"]=="True" and float(walk[g]["P_corrige"])<=.05
        preuve["historique"][g] = fixe and glissant
        score = preuve["modeles"][g]["valide"]
        prospect = prospective(rapport,g)
        statut = "À instruire" if valide and fixe and glissant and score and prospect["valide"] else "Bloquée"
        etats = " | ".join("Oui" if v else "Non" for v in (glissant,fixe,score))
        lignes.append(f"| {g} | {etats} | {prospect['n']} | {statut} |")
    ecrire_json_atomique(data/"preuves_spec_v1.json",preuve)
    (source/"qualification.md").write_text("\n".join(lignes)+"\n",encoding="utf8")


if __name__ == "__main__":
    assembler(Path(sys.argv[1]),Path(sys.argv[2]))
