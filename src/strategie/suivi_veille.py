"""Suivi de prix hors coupons, sur cache ajusté. Une ligne par envoi réel."""
from bisect import bisect_left, bisect_right
from datetime import date, datetime, timezone
from math import isfinite
from pathlib import Path
from statistics import median

from ..collecte.live import SESSION_START
from ..infrastructure.ecriture import ecrire_json_atomique, lire_json_strict, FichierEtatIllisible
from ..taxation import BROKERAGE_FEE, CUSTODY_ANNUAL, commission

HORIZONS = (1, 5, 10, 20, 60, 120)


def valide(b):
    return (b is not None and all(isfinite(x) and x > 0 for x in
                                   (b.open, b.close, b.high, b.low, b.volume))
            and b.low <= min(b.open, b.close) <= max(b.open, b.close) <= b.high)


def net(ratio):
    return 100 * (ratio * (1 - BROKERAGE_FEE) / (1 + BROKERAGE_FEE) - 1)


def mesurer(index, calendrier, code, signal, i, n):
    if i >= len(calendrier):
        return {"statut": "attente"}
    serie = index.get(code, {})
    debut = calendrier[i]
    ref, b = serie.get(signal), serie.get(debut)
    if not valide(ref) or not valide(b):
        return {"statut": "incomplet"}
    if b.open > ref.close * 1.03:
        return {"statut": "plafond_depasse"}
    if i+n > len(calendrier):
        return {"statut": "attente"}
    jours = calendrier[i:i+n]
    trajet = [serie.get(j) for j in jours]
    if not all(map(valide, trajet)):
        return {"statut": "incomplet"}
    pairs = []
    for autre, s in index.items():
        if code == autre:
            continue
        a, x, y = (s.get(j) for j in (signal, debut, jours[-1]))
        if all(map(valide, (a, x, y))) and x.open <= a.close*1.03:
            pairs.append(net(y.close/x.open))
    marche = median(pairs) if len(pairs) >= 5 else None
    ratio = trajet[-1].close / b.open
    achat, vente = 100500, 99500*ratio
    stress = 100*((vente-commission(vente))/(achat+commission(achat))-1-CUSTODY_ANNUAL*n/250)
    return {"statut": "mesure", "sortie": jours[-1].isoformat(),
            "ouverture": b.open, "cloture": trajet[-1].close,
            "net_pct": net(ratio), "stress_pct": stress,
            "mfe_pct": 100*(max(x.high for x in trajet)/b.open-1),
            "mae_pct": 100*(min(x.low for x in trajet)/b.open-1),
            "pairs": len(pairs), "marche_pct": marche,
            "ecart_points": None if marche is None else net(ratio)-marche}


def actualiser(hist, jusquau: date, dossier: Path) -> dict:
    """Après envoi, ouverture strictement future. Les jours sans barre ne décalent pas la fenêtre."""
    dossier = Path(dossier)
    source = dossier/"veille_spec_v1.json"
    journal = lire_json_strict(source) if source.exists() else {}
    if not isinstance(journal, dict):
        raise FichierEtatIllisible(str(source))
    index, dates = {}, set()
    if journal:
        for code, bars in hist.items():
            serie = {}
            for b in bars:
                d = b.date.date()
                if d <= jusquau and b.volume > 0:
                    if d in serie:
                        raise ValueError(f"Doublon {code} {d}")
                    serie[d] = b
                    dates.add(d)
            index[code] = serie
    calendrier = sorted(dates)
    obs = {}
    for ident, r in sorted(journal.items()):
        signal = date.fromisoformat(r["date"])
        emis = datetime.fromisoformat(r["emis_utc"])
        if emis.tzinfo is None:
            raise FichierEtatIllisible(ident)
        emis = emis.astimezone(timezone.utc)
        if emis.date() < signal:
            raise FichierEtatIllisible(ident)
        if emis.date() > jusquau:
            continue
        apres = bisect_left if emis.time() < SESSION_START else bisect_right
        i = max(bisect_right(calendrier, signal), apres(calendrier, emis.date()))
        code = r["code"]
        obs[ident] = {"code": code, "motifs": r.get("motifs", {}), "date": r["date"],
                      "emis_utc": r["emis_utc"],
                      "entree": calendrier[i].isoformat() if i < len(calendrier) else None,
                      "horizons": {str(n): mesurer(index, calendrier, code, signal, i, n)
                                   for n in HORIZONS}}
        prix = r.get("prix_entree")
        if prix:
            ligne = obs[ident]
            ligne["version_prix"] = prix.get("version")
            serie = index.get(code, {})
            statut = "attente"
            if i < len(calendrier):
                ref, ouverture = serie.get(signal), serie.get(calendrier[i])
                if prix.get("statut") == "INVALIDÉ":
                    statut = "invalide"
                elif not prix.get("estimation") or not valide(ref) or not valide(ouverture):
                    statut = "incomplet"
                elif prix.get("tardif") or i != bisect_right(calendrier,signal):
                    statut = "expire"
                elif ouverture.open < ref.close*prix["ratio_min"]:
                    statut = "support_rompu"
                elif ouverture.open > ref.close*prix["ratio_max"]:
                    statut = "plafond_depasse"
                else:
                    statut = "retenu"
            ligne["filtre"] = {h:m if statut == "retenu" else {"statut":statut}
                               for h,m in ligne["horizons"].items()}
    resultat = {"version": 1, "jusquau": jusquau.isoformat(), "observations": obs}
    cible = dossier/"suivi_veille_v1.json"
    if lire_json_strict(cible) != resultat:
        ecrire_json_atomique(cible, resultat)
    return resultat
