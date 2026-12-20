"""Rebasage des seuils locaux uniquement. Aucun ordre transmis au courtier."""
from datetime import date
from math import isclose

from ..collecte.divisions_officielles import charger


def rebaser(code, fiche, jour=None):
    """Les dates se rapportent au nominal du cours, jamais au dernier rappel."""
    jour = jour or date.today().isoformat()
    operations = [op for op in charger().get(code.upper(), []) if op.date <= jour]
    origine = fiche.get("nominal_du")
    if not origine:
        if operations and any(fiche.get(k) for k in ("limit", "min", "max")):
            raise ValueError(f"{code} — nominal non daté, vérifier et ressaisir le seuil")
        return dict(fiche)
    if date.fromisoformat(origine) > date.fromisoformat(jour):
        raise ValueError(f"{code} — date de nominal future")
    resultat = dict(fiche)
    facteur = 1.
    for op in operations:
        if op.date > origine:
            facteur *= op.facteur
    if facteur != 1:
        for cle in ("limit", "min", "max", "alerted_price"):
            if resultat.get(cle) is not None:
                resultat[cle] = float(resultat[cle]) / facteur
        if "quantity" in resultat:
            q = resultat["quantity"] * facteur
            if not isclose(q, round(q), abs_tol=1e-8, rel_tol=0):
                raise ValueError(f"{code} — quantité fractionnaire à vérifier")
            resultat["quantity"] = round(q)
        resultat["nominal_du"] = jour
    return resultat
