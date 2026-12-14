"""Contrôle local sans écriture. Lancer avec python -m scripts.controle_financier."""
from collections import Counter
from datetime import date
from math import isfinite

from src.analyse.fondamentaux_historiques import charger_cache
from src.collecte.history_io import charger_cache as cours, lire_sha, sha_fichier
from src.infrastructure.paths import HISTORY_CACHE
from src.portfolio import load_portfolio


def anomalies(barres, dividendes, arret):
    erreurs = Counter()
    dates = []
    for barre in barres:
        jour = date.fromisoformat(str(barre.date)[:10])
        if dates and jour <= dates[-1]:
            erreurs["dates_non_croissantes"] += 1
        if jour > arret:
            erreurs["cours_futurs"] += 1
        if not barre.close or not isfinite(barre.close) or barre.close < 0:
            erreurs["cours_invalides"] += 1
        dates.append(jour)
    if not dates:
        erreurs["historique_vide"] += 1
    elif (arret - max(dates)).days > 30:
        erreurs["derniere_cote_plus_de_30_jours"] += 1
    vus = set()
    for d in dividendes:
        try:
            cle = date.fromisoformat(d["ex_date"]), float(d["montant"])
            if not isfinite(cle[1]) or cle[1] <= 0:
                raise ValueError
        except (ValueError, TypeError, KeyError):
            erreurs["dividendes_invalides"] += 1
            continue
        if cle in vus:
            erreurs["dividendes_identiques"] += 1
        vus.add(cle)
    return erreurs


def main():
    if not HISTORY_CACHE.exists() or lire_sha(HISTORY_CACHE) != sha_fichier(HISTORY_CACHE):
        raise SystemExit("Empreinte du cache absente ou incohérente")
    historique, fondamentaux = cours(), charger_cache()
    if not historique or not fondamentaux:
        raise SystemExit("Historique ou fondamentaux absents")
    bilan = Counter()
    for code, barres in sorted(historique.items()):
        titre = fondamentaux.get(code)
        ecarts = anomalies(barres, titre.dividendes if titre else [], date.today())
        if code == "ETIT" and titre and any(
                d.get("ex_date") == "2022-06-16" and d.get("montant") == 100.8944
                for d in titre.dividendes):
            ecarts["conversion_XOF_a_verifier"] += 1
        if titre is None:
            ecarts["fondamentaux_absents"] += 1
        if ecarts:
            print(code, dict(ecarts))
            bilan.update(ecarts)
    positions = load_portfolio()
    for p in positions:
        if p.closed:
            continue
        if p.quantity <= 0 or p.entry_price <= 0 or not all(
                isfinite(v) and v >= 0 for v in (p.entry_price, p.quantity, p.dps,
                                                p.cash_residual, p.dividends_earned)):
            bilan["position_invalide"] += 1
        if p.cash_residual > p.dividends_earned:
            bilan["residu_superieur_aux_dividendes"] += 1
        if p.code not in historique:
            bilan["position_sans_historique"] += 1
    print(len(historique), "séries contrôlées", dict(bilan))
    return int(bool(bilan))


if __name__ == "__main__":
    raise SystemExit(main())
