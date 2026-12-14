"""Mise à l'échelle du cache historique pour les cours ajustés du noyau."""
import warnings
from dataclasses import replace
from math import isclose

from ..analyse.fondamentaux_historiques import charger_cache
from ..collecte.divisions_officielles import charger


def aligner_snts(titre, facteur):
    """Base vérifiée sur le cache du 14/12/2026. Refuser une nouvelle base inconnue."""
    def normaliser(valeur, reference):
        if isclose(valeur, reference):
            return valeur / facteur
        if isclose(valeur, reference / facteur):
            return valeur
        raise ValueError("SNTS : vérifier la base du cache après fractionnement")

    coupons = {"2022-05-16": 1556, "2023-05-15": 1667, "2024-05-15": 1750,
               "2025-05-20": 1838.89, "2026-05-22": 1740}
    benefices = {"2021": 2110, "2022": 2359, "2023": 2794,
                 "2024": 3287.5, "2025": 3419.63}
    lignes = []
    for d in titre.dividendes:
        jour = d["ex_date"]
        if jour < "2026-10-26":
            if jour not in coupons:
                raise ValueError(f"SNTS : base inconnue pour le coupon du {jour}")
            d = dict(d, montant=normaliser(d["montant"], coupons[jour]))
        lignes.append(d)
    bpa = {an: normaliser(v, benefices[an]) if an in benefices else v
           for an, v in titre.bpa.items()}
    return replace(titre, dividendes=lignes, bpa=bpa)


def isoler_coupon_etit(titre):
    # Avis BRVM 107-2022. Montant exprimé en cents USD, conversion XOF non justifiée.
    retenus = [d for d in titre.dividendes
               if not (d["ex_date"] == "2022-06-16" and isclose(d["montant"], 100.8944))]
    if len(retenus) != len(titre.dividendes):
        warnings.warn("ETIT : coupon du 16/06/2022 exclu, conversion XOF à vérifier", stacklevel=2)
    return replace(titre, dividendes=retenus)


def charger_fondamentaux_noyau():
    titres = charger_cache()
    if not titres:
        raise ValueError("Fondamentaux historiques absents")
    if "ETIT" in titres:
        titres["ETIT"] = isoler_coupon_etit(titres["ETIT"])
    if "SNTS" in titres:
        operation, = [op for op in charger().get("SNTS", []) if op.date == "2026-10-26"]
        titres["SNTS"] = aligner_snts(titres["SNTS"], operation.facteur)
    return titres
