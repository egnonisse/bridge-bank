"""Veille expérimentale sur clôtures ajustées, sans ordre. """
import json
import sys
from datetime import date, timedelta
from pathlib import Path
from ..infrastructure.paths import DATA_DIR as DATA  # chemins centralisés (lot 0 du plan docs/architecture.md)
from ..infrastructure.ecriture import ecrire_json_atomique  # P7-01 : ecriture atomique

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ..collecte.preparation import charger_historique_propre as load_all_history
from ..collecte.bsapi import BSApi
from .spec_fiche import FicheSpec

SPAM_DAYS = 7
STOPOUT_COOLDOWN_DAYS = 30  # un titre stoppé ne re-entre pas en fiche avant 30 j
STOPOUT_SUSPEND_DAYS = 60   # 2 stop-outs consécutifs = suspension 60 j
STOPOUT_SUSPEND_COUNT = 2
STATE_FILE = DATA / "spec_seen_state.json"


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_state(state: dict) -> None:
    ecrire_json_atomique(STATE_FILE, state)  # P7-01 : écriture atomique


def stopout_cooldowns(spec_pos) -> tuple[dict, dict]:
    """Cooldowns par titre après stop-out (B0-01 + B1-09).

    - `stopout_last[code]` : date du DERNIER stop-out (SUSPEND_DAYS de repli si illisible).
    - `stopout_days[code]` : STOPOUT_SUSPEND_DAYS si ≥ 2 stop-outs RAPPROCHÉS (dans la
      fenêtre de suspension précédant le dernier = « échecs répétés dans une tendance
      baissière »), sinon STOPOUT_COOLDOWN_DAYS.
      B1-09 (lot 2) : avant, TOUS les stop-outs historiques étaient comptés cumulativement —
      deux stop-outs espacés de deux ans déclenchaient la suspension de 60 j à tort.
    """
    stop_dates: dict[str, list[date]] = {}
    for p in spec_pos:
        if not (p.closed and "stop" in (p.close_reason or "").lower()):
            continue
        code = p.code.upper()
        try:
            if getattr(p, "closed_at", ""):
                d = date.fromisoformat(p.closed_at[:10])
            else:
                d = date.fromisoformat((p.close_reason or "").split(" ")[-1][:10])
        except Exception:
            try:
                d = date.fromisoformat(p.opened_at[:10])
            except Exception:
                continue
        stop_dates.setdefault(code, []).append(d)

    stopout_last: dict[str, date] = {}
    stopout_days: dict[str, int] = {}
    for code, ds in stop_dates.items():
        ds.sort()
        dernier = ds[-1]
        stopout_last[code] = dernier
        rapproches = [d for d in ds if (dernier - d).days <= STOPOUT_SUSPEND_DAYS]
        stopout_days[code] = (STOPOUT_SUSPEND_DAYS if len(rapproches) >= STOPOUT_SUSPEND_COUNT
                              else STOPOUT_COOLDOWN_DAYS)
    return stopout_last, stopout_days


def seance(maintenant):
    from datetime import time
    fin = maintenant.date()
    if maintenant.time() < time(15, 30):
        fin -= timedelta(days=1)
    while fin.weekday() >= 5:
        fin -= timedelta(days=1)
    return fin


def selection(hist, maintenant, positions, state, all_=False, minimum=3):
    """Lecture seule. La dernière séance complète fournit prix ET volumes."""
    from statistics import median
    from .veille_cloture import VERSION, analyser, message

    fin = seance(maintenant)
    series = {}
    variations = []
    for code, bars in hist.items():
        serie = [b for b in bars if b.date and b.date.date() <= fin and b.volume > 0 and b.close > 0]
        if len(serie) >= 21 and serie[-1].date.date() == fin:
            variations.append(serie[-1].close/serie[-21].close-1)
            if len(serie) >= 90:
                series[code] = serie[-90:]
    if len(series) < 10:
        import logging
        logging.getLogger(__name__).warning("Clôture du %s incomplète (<10 titres), veille suspendue", fin)
        return []
    marche = median(variations)
    stops, delais = stopout_cooldowns(positions)
    ouverts = {p.code.upper() for p in positions if not p.closed}
    out = []
    for code, bars in sorted(series.items()):
        if code in ouverts or (code in stops and (fin-stops[code]).days < delais[code]):
            continue
        motifs = analyser(bars, marche, minimum)
        if not motifs:
            continue
        key = f"{VERSION}:{code}"
        if not all_ and key in state and (maintenant.date()-date.fromisoformat(state[key])).days < SPAM_DAYS:
            continue
        prix = bars[-1].close
        fiche = FicheSpec(code=code, name=code, price=prix, schemas=list(motifs), verdict="VEILLE",
                          blocks={"main": next(iter(motifs)), "date": fin.isoformat(),
                                  "motifs": motifs, "marche": marche})
        out.append((fiche, message(code, fin, prix, motifs), key))
    return out


def scan(all_: bool = False, minimum=3) -> list:
    from datetime import datetime, timezone
    from .speculation import load_positions
    now = datetime.now(timezone.utc)
    hist = load_all_history()
    cible = seance(now)
    if sum(bool(s and s[-1].date and s[-1].date.date() >= cible) for s in hist.values()) < 10 and any(
            s and s[-1].date for s in hist.values()):
        from ..collecte.backtest import load_all_history as actualiser
        actualiser(BSApi(), force=True)
        hist = load_all_history()
    from .suivi_veille import actualiser
    from .qualification_spec import evaluer
    if not any(s and s[-1].date for s in hist.values()):
        return []
    suivi = actualiser(hist, cible, DATA)
    fiches = selection(hist, now, load_positions(), load_state(), all_, minimum)
    resultats = evaluer(fiches, hist, cible, suivi, DATA)
    from ..collecte.live import SESSION_START
    if now.weekday() < 5 and now.date() > cible and now.time() >= SESSION_START:
        for i,(fiche,texte,key) in enumerate(resultats):
            fiche.blocks["prix_entree"].update(admissible=False, tardif=True)
            fiche.blocks["simulation"] = {"quantite": 0, "motif": "alerte tardive"}
            for revue in fiche.blocks["revues"].values():
                revue["revue"] = False
                revue["bloquants"].append("alerte tardive")
            texte = texte.replace("Prochaine ouverture seulement.", "Fenêtre initiale échue.")
            texte = texte.replace("Revue humaine requise.", "Veille uniquement.")
            resultats[i] = fiche, texte+"\nDiffusion après préouverture. Nouvelle clôture requise.", key
    return resultats


def journaliser(fiches):
    """Conserve les observations émises, avec la date effective du signal."""
    path = DATA / "veille_spec_v1.json"
    journal = json.loads(path.read_text(encoding="utf8")) if path.exists() else {}
    from datetime import datetime, timezone
    for f, msg, key in fiches:
        if "date" in f.blocks:
            ident = key + ":" + f.blocks["date"]
            journal.setdefault(ident, dict(code=f.code, prix=f.price, texte=msg,
                                            emis_utc=datetime.now(timezone.utc).isoformat(), **f.blocks))
    if journal:
        ecrire_json_atomique(path, journal)


def mark_delivered(keys: list[str]) -> None:
    """Marque des fiches comme LIVRÉES (anti-spam 7 j) — appelé APRÈS livraison (B1-13)."""
    if not keys:
        return
    state = load_state()
    today = date.today().isoformat()
    for k in keys:
        state[k] = today
    save_state(state)


def main() -> None:
    from argparse import Namespace
    from ..main import cmd_specveille
    cmd_specveille(Namespace(all_="--all" in sys.argv, print_only=True))


if __name__ == "__main__":
    main()
