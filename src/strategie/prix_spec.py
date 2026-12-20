"""Filtre expérimental de clôture, valable à la prochaine ouverture uniquement."""
from math import floor, isfinite
from statistics import fmean

from ..analyse.screening import ema
from ..regles import PER_MAX
from ..taxation import BROKERAGE_FEE

VERSION_PRIX = "prix-60-v1"
MARGE = .03


def plafond_net(sortie, marge=MARGE):
    return sortie * (1-BROKERAGE_FEE) / ((1+BROKERAGE_FEE)*(1+marge))


def controler(bars, jour, familles, ctx, modele):
    invalide = dict(version=VERSION_PRIX, statut="INDISPONIBLE", admissible=False,
                    plafond=None, motif="historique insuffisant ou incohérent")
    s = [b for b in bars if b.date.date() <= jour and b.volume > 0][-90:]
    if len(s)<90 or s[-1].date.date()!=jour or any(a.date>=b.date for a,b in zip(s,s[1:])):
        return invalide
    if any(not (0 < b.low <= b.close <= b.high and isfinite(b.high)) for b in s):
        return invalide
    c = [b.close for b in s]
    p = c[-1]
    moyenne = ema(c,20)
    atr = fmean(max(b.high-b.low,abs(b.high-a.close),abs(b.low-a.close))
                for a,b in zip(s[-15:-1],s[-14:]))
    if atr <= 0:
        return invalide
    support = min(c[-21:-1])
    resistance = max(c[:-1])
    limites = {"extension EMA20 + 2 ATR": moyenne+2*atr, "écart maximal": p*1.03}
    if resistance > p:
        limites["résistance 89 séances"] = plafond_net(resistance)
    fond = ctx.get("fondamentaux")
    if fond:
        limites["PER"] = max(0, fond["bpa"]*PER_MAX)
    estimations = modele.get("facteurs",{})
    connu = (modele.get("version")==VERSION_PRIX and
             modele.get("fin","9999") < jour.isoformat() and familles and
             all(isfinite(estimations.get(k,0)) and estimations.get(k,0)>0 for k in familles))
    if connu:
        limites["scénario historique net"] = plafond_net(p*min(estimations[k] for k in familles))
    borne = min(limites,key=limites.get)
    maximum = floor(limites[borne])
    carnet = ctx.get("carnet") or {}
    reference = max(p,carnet.get("ask",p))
    if maximum < support or p < support or (carnet and carnet.get("q_ask")==0):
        statut = "INVALIDÉ"
    elif reference > maximum:
        statut = "PRIX EXCESSIF"
    elif not connu:
        statut = "INDISPONIBLE"
    else:
        statut = "DANS LA ZONE"
    return dict(version=VERSION_PRIX,statut=statut, plafond=maximum, support=support,
                ratio_max=maximum/p,ratio_min=support/p, reference=reference,
                admissible=statut=="DANS LA ZONE", motif=borne if connu else "modèle absent ou futur",
                ema20=moyenne, atr14=atr, extension=(p-moyenne)/atr, resistance=resistance,
                percentile=sum(x<=p for x in c[:-1])/89*100, limites=limites,
                estimation=bool(connu), cloture=p)


def expliquer(prix):
    if prix["plafond"] is None:
        return "Prix non évalué — "+prix["motif"]
    return (f"Prix · {prix['statut']} — {prix['motif']}\n"
            f"Plafond expérimental {prix['plafond']} F · support {prix['support']:g} F · "
            f"extension {prix['extension']:+.2f} ATR\n"
            "Prochaine ouverture seulement. Réévaluer ensuite, aucun ordre en attente.")
