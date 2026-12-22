"""Contexte point-in-time à la clôture, jamais de substitution par le prix courant.

Sources locales facultatives, listes JSON de lignes horodatées ISO avec fuseau.
Chaque ligne contient source (référence), connu_le (réception) et pour le marché seance (AAAA-MM-JJ).
composite_officiel.json : cloture, source BRVM, indice BRVM-C.
carnet_historique.json : code, bid, ask, q_bid, q_ask, observe_le.
fondamentaux_publies.json : code, publie_le, bpa, dps, exercice.
Toutes les heures sont comparées à 15h30 UTC, sans report des cours ni du carnet.
"""
from datetime import date, datetime, time, timezone, timedelta
import json
import math
from pathlib import Path
from ..infrastructure.paths import FUNDAMENTALS_HISTORIQUES


def _horodatage(val):
    t = datetime.fromisoformat(val)
    if t.tzinfo is None:
        raise ValueError("Fuseau absent")
    return t.astimezone(timezone.utc)


def _nombre(val):
    if isinstance(val, bool) or not isinstance(val, (float, int)) or not math.isfinite(val):
        raise ValueError("Nombre invalide")
    return val


def _lecture(p, type_attendu, erreurs):
    if not p.exists():
        return type_attendu()
    try:
        v = json.loads(p.read_text(encoding="utf-8-sig"))
        if isinstance(v, type_attendu):
            return v
    except (ValueError, OSError):
        pass
    erreurs.append(f"{p.name} illisible ou de format incorrect")
    return type_attendu()


def contexte(code, jour, dossier):
    code = code.strip().upper()
    dossier = Path(dossier)
    fin = datetime.combine(jour, time(15, 30), timezone.utc)
    erreurs = []
    fichiers = {"composite": "composite_officiel.json", "carnet": "carnet_historique.json",
                "fondamentaux": "fondamentaux_publies.json"}
    resultat = dict(code=code, date=jour.isoformat(), erreurs=erreurs, dernier_dividende=None)
    for cle, fichier in fichiers.items():
        candidats = []
        for ligne in _lecture(dossier / fichier, list, erreurs):
            try:
                if cle != "composite" and ligne["code"] != code:
                    continue
                connu = _horodatage(ligne["connu_le"])
                if connu > fin:
                    continue
                source = ligne["source"]
                if not isinstance(source, str) or not source.strip():
                    raise ValueError()
                info = dict(source=source, connu_le=connu.isoformat())
                tri = connu
                if cle == "fondamentaux":
                    publie = _horodatage(ligne["publie_le"])
                    if publie > connu:
                        raise ValueError()
                    exercice = int(ligne["exercice"])
                    if exercice > publie.year or exercice < 1900:
                        raise ValueError()
                    bpa, dps = _nombre(ligne["bpa"]), _nombre(ligne["dps"])
                    if dps < 0:
                        raise ValueError()
                    info.update(publie_le=publie.isoformat(), bpa=bpa, dps=dps, exercice=exercice)
                    tri = (exercice, publie, connu)
                elif date.fromisoformat(ligne["seance"]) != jour:
                    continue
                elif cle == "composite":
                    valeur = _nombre(ligne["cloture"])
                    if source != "BRVM" or ligne["indice"] != "BRVM-C" or valeur <= 0 or connu < fin-timedelta(minutes=30):
                        raise ValueError()
                    info.update(cloture=valeur, indice="BRVM-C")
                else:
                    observe = _horodatage(ligne["observe_le"])
                    if not fin-timedelta(minutes=45) <= observe <= min(connu, fin-timedelta(minutes=30)):
                        continue
                    bid, ask, qb, qa = (_nombre(ligne[k]) for k in ("bid", "ask", "q_bid", "q_ask"))
                    if not 0 < bid <= ask or min(qb, qa) < 0 or qb+qa <= 0:
                        raise ValueError()
                    info.update(observe_le=observe.isoformat(), bid=bid, ask=ask, q_bid=qb, q_ask=qa,
                                desequilibre=(qb-qa)/(qb+qa), spread_pct=200*(ask-bid)/(ask+bid))
                    tri = (observe, connu)
                candidats.append((tri, info))
            except (KeyError, ValueError, TypeError, OverflowError):
                erreurs.append(f"{fichier} ligne non valide")
        resultat[cle] = max(candidats, key=lambda x: x[0])[1] if candidats else None
    historique = _lecture(dossier / FUNDAMENTALS_HISTORIQUES.name, dict, erreurs)
    fiche = historique.get(code)
    if isinstance(fiche, dict) and isinstance(fiche.get("dividendes"), list):
        for div in fiche["dividendes"]:
            try:
                paye = date.fromisoformat(div["paiement"])
                if paye >= jour:
                    continue
                montant = _nombre(div["montant"])
                if montant > 0 and paye.isoformat() > (resultat["dernier_dividende"] or {}).get("paiement", ""):
                    resultat["dernier_dividende"] = dict(paiement=paye.isoformat(), montant=montant)
            except (TypeError, KeyError, ValueError):
                erreurs.append("Paiement non valide")
    resultat["manquants"] = [k for k in fichiers if resultat[k] is None]
    resultat["complet"] = not resultat["manquants"] and not erreurs
    return resultat
