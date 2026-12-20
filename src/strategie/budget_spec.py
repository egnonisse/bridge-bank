"""Dimensionnement virtuel. Aucun ordre ni accès au compte."""
from math import isfinite
from statistics import correlation, fmean, median, StatisticsError

from ..taxation import commission


def bloquer(motif):
    return {"quantite": 0, "motif": motif}


def liens(s, t):
    def variations(bars):
        return {(a.date.date(), b.date.date()): b.close/a.close-1
                for a,b in zip(bars[:-1],bars[1:]) if a.close>0 and b.close>0}
    a,b = variations(s[-61:]),variations(t[-61:])
    commun = sorted(a.keys() & b.keys())
    if len(commun)<30:
        return 1.
    try:
        return correlation([a[k] for k in commun],[b[k] for k in commun])
    except StatisticsError:
        return 1.


def dimensionner(code, hist, jour, config):
    """Budget daté fourni explicitement. Tous les plafonds sont des fractions."""
    if not config or config.get("date") != jour.isoformat():
        return bloquer("Budget de simulation absent ou périmé")
    cles = ("capital","disponible","risque_existant","risque_ligne","risque_total",
            "poids_titre","poids_secteur","poids_correle","part_volume")
    if not all(isinstance(config.get(k),(int,float)) and isfinite(config[k]) for k in cles):
        return bloquer("Paramètres de risque incomplets")
    capital,cash,existant = (config[k] for k in cles[:3])
    if not (capital >= cash > 0 and 0<=existant<=capital and
            all(0 < config[k] <= 1 for k in cles[3:])):
        return bloquer("Limites invalides")
    secteurs = config.get("secteurs",{})
    positions = config.get("quantites")
    if not isinstance(positions,dict) or not isinstance(secteurs,dict):
        return bloquer("Inventaire requis")
    serie = {}
    for c in set(positions)|{code}:
        if not secteurs.get(c):
            return bloquer("Secteur inconnu")
        serie[c] = [b for b in hist.get(c,[]) if b.date.date()<=jour and b.volume>0 and b.close>0][-61:]
        if len(serie[c])<21 or serie[c][-1].date.date()!=jour:
            return bloquer("Cours incomplets")
    s = serie[code]
    prix = s[-1].close
    if any(not 0 < b.low <= b.close <= b.high for b in s[-14:]):
        return bloquer("Fourchette invalide")
    atr = fmean(max(b.high-b.low,abs(b.high-a.close),abs(b.low-a.close))
                for a,b in zip(s[-15:-1],s[-14:]))
    stop = max(0.,prix-max(2*atr,.15*prix))
    budget = min(capital*config["risque_ligne"],capital*config["risque_total"]-existant)
    encours = {"titre":0., "secteur":0., "correle":0.}
    for c,q in positions.items():
        if type(q) is not int or q<0:
            return bloquer("Quantité invalide")
        montant = q*serie[c][-1].close
        if c==code:
            encours["titre"] += montant
        if secteurs[c]==secteurs[code]:
            encours["secteur"] += montant
        if c==code or liens(s,serie[c])>=.7:
            encours["correle"] += montant
    max_montant = min([cash]+[capital*config["poids_"+k]-v for k,v in encours.items()])
    limite = min(int(max_montant/prix),int(median(b.volume for b in s[-20:])*config["part_volume"]))

    def cout(q):
        brut = q*prix*1.005
        vente = q*stop*.995
        debit = brut+commission(brut)
        return debit, debit-vente+commission(vente)

    bas,haut = 0,max(0,limite)
    while bas < haut:
        q = (bas+haut+1)//2
        debit,perte = cout(q)
        if debit<=max_montant and perte<=budget:
            bas=q
        else:
            haut=q-1
    if not bas:
        return bloquer("Plafond de risque, de liquidité ou de concentration atteint")
    debit,perte = cout(bas)
    return dict(quantite=bas, debit=round(debit,2), perte_stop=round(perte,2),
                budget=round(budget,2), perte_totale_si_zero=round(debit,2),
                stop=round(stop,2), atr=round(atr,2), motif="Simulation uniquement")
