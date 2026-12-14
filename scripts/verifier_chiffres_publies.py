"""Rejouer les six publications sur le périmètre reconstitué du 9 octobre 2026.

Avec --courant, comparer les données actives à la référence publiée.
Seul le rapport daté est conservé. Les calculs sont isolés dans un dossier temporaire.
Code retour 1 si les valeurs diffèrent. Aucune actualisation automatique de la référence.
"""
from __future__ import annotations

import argparse
from datetime import datetime
from functools import partial
import gzip
import hashlib
import shutil
import tempfile
import json
import re
import subprocess
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
if __name__ == "__main__":
    sys.path.insert(0, str(RACINE))
REFERENCE = RACINE / "audit" / "preuves" / "chiffres_reference.json"


def _lancer(script: str, timeout: int = 1800, *, racine: Path = RACINE) -> subprocess.CompletedProcess:
    """Exécute un script du projet et retourne sa sortie (série : un seul à la fois)."""
    resultat = subprocess.run(
        [sys.executable, str(racine / "scripts" / script)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        cwd=str(racine), timeout=timeout,
    )
    if resultat.returncode:
        raise RuntimeError(f"{script} a échoué ({resultat.returncode}) : {resultat.stderr[-1200:]}")
    return resultat


def _comparer_num(nom: str, valeur, attendu, ecarts: list[str], tolerance: float = 1e-6):
    if valeur is None:
        ecarts.append(f"{nom} : ABSENT de la sortie (attendu {attendu!r})")
        return
    if abs(float(valeur) - float(attendu)) > max(abs(float(attendu)) * tolerance, 1e-9):
        ecarts.append(f"{nom} : {valeur!r} != référence {attendu!r}")


def _dernier_pt(ligne: str) -> float | None:
    """Dernier « +26.2 pt » / « -16.05 pts » d'une ligne de tableau."""
    trouves = re.findall(r"([+-]?\d+(?:\.\d+)?)\s+pts?\b", ligne)
    return float(trouves[-1]) if trouves else None


def _pourcentages(ligne: str) -> list[float]:
    return [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)%", ligne)]


ARCHIVE = REFERENCE.parent / "entrees_20261009"


def _lire_archive(dossier: Path, nom: str):
    empreintes = json.loads((dossier / "sha256.json").read_text(encoding="utf-8"))
    contenu = gzip.decompress((dossier / nom).read_bytes())
    if hashlib.sha256(contenu).hexdigest() != empreintes[nom]:
        raise ValueError(f"Empreinte incorrecte pour {nom}")
    return json.loads(contenu)


def _preparer(dossier: Path, courant: bool):
    from src.collecte.history_io import charger_cache, ecrire_cache
    from src.domaine.models import HistoryBar
    from src.infrastructure.paths import HISTORY_CACHE, chemin_data

    for nom in ("scripts", "src"):
        shutil.copytree(RACINE / nom, dossier / nom, ignore=shutil.ignore_patterns("__pycache__"))
    donnees = dossier / "data"
    donnees.mkdir()
    if courant:
        cours = charger_cache(HISTORY_CACHE)
    else:
        series = _lire_archive(ARCHIVE, "cours.json.gz")
        cours = {code: [HistoryBar(datetime.fromisoformat(jour), *valeurs)
                        for jour, *valeurs in lignes] for code, lignes in series.items()}
        if len(cours) != 47 or max(b.date.date().isoformat() for s in cours.values()
                                   for b in s) != "2026-10-09":
            raise ValueError("Périmètre historique inattendu")
    if not cours:
        raise ValueError("Historique vide")
    ecrire_cache(donnees / HISTORY_CACHE.name, cours)
    for nom in ("fondamentaux_historiques.json", "brvm_28ans_ajuste.json", "divisions_officielles.json"):
        if courant:
            shutil.copy2(chemin_data(nom), donnees)
        else:
            contenu = _lire_archive(ARCHIVE, nom + ".gz")
            (donnees / nom).write_text(json.dumps(contenu), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--courant", action="store_true",
                        help="Mesurer la dérive du cache actif par rapport à octobre")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="brvm-rejeu-") as tmp:
        dossier = Path(tmp)
        _preparer(dossier, options.courant)
        return _mesurer(dossier, "courant" if options.courant else "octobre_2026")


def _mesurer(dossier: Path, profil: str) -> int:
    lancer = partial(_lancer, racine=dossier)

    def lire(chemin):
        return json.loads((dossier / chemin).read_text(encoding="utf-8"))

    ref = json.loads(REFERENCE.read_text(encoding="utf-8"))
    debut = time.time()
    ecarts: list[str] = []
    journal: list[str] = []

    def note(msg: str):
        journal.append(msg)
        print(msg, flush=True)

    # ── 1. entrée progressive ────────────────────────────────────────────────
    note("── tester_entree_progressive.py")
    r = lancer("tester_entree_progressive.py")
    _comparer_num("entree_progressive.observations",
                  lire(ref["entree_progressive"]["sortie"]).get("observations"),
                  ref["entree_progressive"]["observations"], ecarts)

    # ── 2. renforcement (28 ans) ─────────────────────────────────────────────
    note("── validation_longue.py")
    lancer("validation_longue.py")
    sortie = lire(ref["renforcement"]["sortie"])
    _comparer_num("renforcement.observations", sortie.get("observations"),
                  ref["renforcement"]["observations"], ecarts)
    _comparer_num("renforcement.seuil", sortie.get("seuil"),
                  ref["renforcement"]["seuil"], ecarts)
    _comparer_num("renforcement.tranches", sortie.get("tranches"),
                  ref["renforcement"]["tranches"], ecarts)

    # ── 3. rebalancement ─────────────────────────────────────────────────────
    note("── tester_rebalancement.py")
    lancer("tester_rebalancement.py")
    sortie = lire(ref["rebalancement"]["sortie"])
    for mode, attendu in ref["rebalancement"]["medianes_10_ans"].items():
        _comparer_num(f"rebalancement.10ans.{mode}",
                      sortie.get("medianes", {}).get(mode, {}).get("10"), attendu, ecarts)

    # ── 4. détachements ──────────────────────────────────────────────────────
    note("── mesurer_detachements.py")
    lancer("mesurer_detachements.py")
    sortie = lire(ref["detachements"]["sortie"])
    for champ, attendu in ref["detachements"].items():
        if champ in ("script", "sortie"):
            continue
        _comparer_num(f"detachements.{champ}", sortie.get(champ), attendu, ecarts)

    # ── 5. attribution (sortie TEXTE) ────────────────────────────────────────
    note("── tester_strategie_leo.py")
    r = lancer("tester_strategie_leo.py")
    texte = r.stdout
    # PIÈGE : le script publie DEUX tableaux avec les mêmes libellés de lignes — les
    # RÉSULTATS (où le 2e % est le revenu/an) puis la NORMALISATION (rendement/expo).
    # On ne lit QUE le bloc NORMALISATION, sinon on capture 10,76 % au lieu de 94,9 %.
    i_norm = texte.find("NORMALISATION")
    zone = texte[i_norm:] if i_norm >= 0 else texte
    lignes = zone.splitlines()
    lu = {"renforcement": None, "paliers": None, "strategie_complete": None}
    for ligne in lignes:
        if "A  noyau passif" in ligne:
            pct = _pourcentages(ligne)
            if len(pct) >= 2:
                _comparer_num("attribution.noyau.rendement_pct", pct[0],
                              ref["attribution"]["noyau"]["rendement_pct"], ecarts)
                _comparer_num("attribution.noyau.exposition_pct", pct[1],
                              ref["attribution"]["noyau"]["exposition_pct"], ecarts)
        if "noyau + renforcement" in ligne and " pt" in ligne:
            lu["renforcement"] = _dernier_pt(ligne)
        if "noyau + paliers" in ligne and " pt" in ligne:
            lu["paliers"] = _dernier_pt(ligne)
        if "strategie complete" in ligne and " pt" in ligne:
            lu["strategie_complete"] = _dernier_pt(ligne)
    for cle, attendu in ref["attribution"]["normalise_vs_noyau_pt"].items():
        _comparer_num(f"attribution.normalise.{cle}", lu.get(cle), attendu, ecarts)

    # ── 6. paliers (3 règles, sortie TEXTE) ──────────────────────────────────
    note("── tester_paliers.py")
    r = lancer("tester_paliers.py")
    lu = {}
    for ligne in r.stdout.splitlines():
        for mode in ref["paliers_3_regles"]["ecarts_vs_duree_pt"]:
            if re.match(rf"\s*{mode}\s+-?\d", ligne):
                lu[mode] = _dernier_pt(ligne)
    for mode, attendu in ref["paliers_3_regles"]["ecarts_vs_duree_pt"].items():
        _comparer_num(f"paliers_3_regles.{mode}", lu.get(mode), attendu, ecarts)

    # ── Rapport ──────────────────────────────────────────────────────────────
    duree = time.time() - debut
    date = time.strftime("%Y-%m-%d")
    rapport = RACINE / "audit" / "preuves" / f"verification_chiffres_{profil}_{date}.txt"
    entete = (f"Rejeu des chiffres publiés — {date} — {profil}\n"
              f"Référence : audit/preuves/chiffres_reference.json\n"
              f"Durée : {duree / 60:.1f} min\n\n")
    if ecarts:
        corps = "ÉCARTS DÉTECTÉS :\n" + "\n".join(f"  ✗ {e}" for e in ecarts) + "\n"
        note(entete + corps + "\n✗ " + str(len(ecarts)) + " écart(s) — les nouveaux "
             "résultats sont à examiner avant toute révision de la référence.")
    else:
        corps = "Aucun écart : toutes les valeurs rejouées correspondent à la référence.\n"
        note(entete + "✓ " + corps.strip())
    rapport.write_text(entete + corps, encoding="utf-8")
    note(f"\nRapport écrit : {rapport.relative_to(RACINE)}")
    note(f"Durée totale : {duree / 60:.1f} min")
    return 1 if ecarts else 0


if __name__ == "__main__":
    sys.exit(main())
