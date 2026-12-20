"""Revue humaine seulement. Les preuves doivent correspondre au signal suivi."""
from collections import Counter
from statistics import fmean
import json

from .veille_cloture import VERSION
from .budget_spec import dimensionner
from .prix_spec import controler, expliquer, VERSION_PRIX


def prospective(suivi, famille):
    fin = {}
    mesures = []
    for ident, obs in sorted(suivi.get("observations", {}).items(),
                             key=lambda x: x[1].get("entree") or ""):
        if not ident.startswith(VERSION+":") or famille not in obs["motifs"]:
            continue
        if obs.get("version_prix") != VERSION_PRIX:
            continue
        m = obs.get("filtre",{}).get("60",{})
        if m.get("statut") != "mesure" or not obs.get("entree"):
            continue
        if any(m.get(x) is None for x in ("net_pct","stress_pct","ecart_points","sortie")):
            continue
        code = obs["code"]
        if obs["entree"] <= fin.get(code,""):
            continue
        fin[code] = m["sortie"]
        mesures.append((code,m))
    n = len(mesures)
    if not n:
        return dict(n=0,valide=False)
    poids = Counter(c for c,_ in mesures)
    net, stress, ecart = (fmean(m[k] for _,m in mesures) for k in
                          ("net_pct","stress_pct","ecart_points"))
    gains = sum(max(0,m["net_pct"]) for _,m in mesures)
    pertes = sum(max(0,-m["net_pct"]) for _,m in mesures)
    valide = (n>=100 and len(poids)>=5 and max(poids.values())<=.30*n and
              net>0 and stress>0 and ecart>0 and gains>=1.30*pertes)
    return dict(n=n, titres=len(poids), net=net, stress=stress, ecart=ecart,
                pf=gains/pertes if pertes else None, valide=valide)


def lire(path):
    return json.loads(path.read_text(encoding="utf8")) if path.exists() else {}


def evaluer(fiches, hist, jour, suivi, dossier):
    from ..collecte.enrichissement_spec import contexte
    from ..backtesting.calibration_spec import facteurs, probabilite
    preuves = lire(dossier/"preuves_spec_v1.json")
    if (preuves.get("version") != VERSION or preuves.get("fin","9999") >= jour.isoformat()
            or preuves.get("horizon") != 60):
        preuves = {}
    bareme = lire(dossier/"prix_spec_v1.json")
    budget = lire(dossier/"budget_spec.json")
    out = []
    for f, msg, key in fiches:
        ctx = contexte(f.code,jour,dossier)
        prix = controler(hist[f.code],jour,f.schemas,ctx,bareme)
        f.blocks["prix_entree"] = prix
        msg += "\n"+expliquer(prix)
        risque = dimensionner(f.code,hist,jour,budget)
        revues = {}
        for famille in f.schemas:
            modele = preuves.get("modeles",{}).get(famille,{})
            prospect = prospective(suivi,famille)
            manques = []
            if not prix["admissible"]:
                manques.append("contrôle du prix défavorable")
            if bareme.get("validation_independante") is not True:
                manques.append("filtre de prix expérimental")
            if not modele.get("valide"):
                manques.append("score non validé")
            if not preuves.get("historique",{}).get(famille,False):
                manques.append("test glissant non validé")
            if not prospect["valide"]:
                manques.append(f"suivi prospectif non validé ({prospect['n']} cas)")
            if not ctx.get("complet"):
                manques.append("données incomplètes")
            if not risque["quantite"]:
                manques.append(risque["motif"])
            revues[famille] = dict(bloquants=manques, suivi=prospect, revue=not manques)
            if modele.get("valide"):
                s = [b for b in hist[f.code] if b.volume>0 and b.close>0 and b.date.date()<=jour]
                proba = probabilite(modele, facteurs(s,f.blocks["marche"]))
                revues[famille]["proba_gain_net"] = proba
                msg += f"\n{famille} · fréquence modélisée de gain à 60 séances {proba:.1%}"
        if not any(v["revue"] for v in revues.values()):
            risque = {"quantite":0, "motif":"revue bloquée"}
        f.blocks.update(revues=revues, simulation=risque, donnees_completes=ctx["complet"])
        motifs = list(dict.fromkeys(x for v in revues.values() for x in v["bloquants"]))
        if any(v["revue"] for v in revues.values()):
            msg += "\nRevue humaine requise. Aucun ordre automatique."
        else:
            msg += "\nVeille maintenue — " + ", ".join(motifs)
        out.append((f,msg,key))
    return out
