"""Veille de clôture. Règles figées et communes au rejeu et aux alertes."""
from statistics import median
from types import SimpleNamespace

from ..analyse.screening import ema
from ..taxation import bilan_frais
from .speculation import detect_signals, MIN_SIGNALS

VERSION = "cloture-20261214-v1"
FAMILLES = ("Cassure volume", "Repli", "Marché porteur")


def analyser(bars, marche, minimum=MIN_SIGNALS):
    if len(bars) < 90:
        return {}
    s = bars[-90:]
    b = s[-1]
    c = [x.close for x in s]
    p = c[-1]
    sommet = max(c[-21:-1])
    vol = median(x.volume for x in s[-21:-1])
    rapide, lente = ema(c, 20), ema(c, 50)
    hier = ema(c[:-1], 20)
    result = {}
    if p > sommet and vol > 0 and b.volume >= 2*vol:
        result[FAMILLES[0]] = (f"{p:g} > sommet 20 séances {sommet:g} F, "
                                f"volume {b.volume:g} / médiane {vol:g} = {b.volume/vol:.2f}×")
    if rapide > lente and c[-2] <= hier and p > rapide:
        result[FAMILLES[1]] = (f"hier {c[-2]:g} ≤ EMA20 {hier:.2f}, clôture {p:g} "
                                f"> EMA20 {rapide:.2f} > EMA50 {lente:.2f}")
    if marche > 0 and p > sommet:
        signaux = detect_signals(SimpleNamespace(last=p), s)
        if "breakout 20j" in signaux and len(signaux) >= max(minimum, MIN_SIGNALS):
            result[FAMILLES[2]] = (f"médiane du marché sur 20 séances {marche:+.2%}, "
                                    + ", ".join(signaux))
    return result


def message(code, jour, prix, motifs):
    lignes = [f"🔎 {code} · Veille expérimentale · clôture du {jour}",
              f"Cours de référence {prix:g} F"]
    lignes.extend(f"• {nom} — {texte}" for nom, texte in motifs.items())
    lignes.extend([bilan_frais(prix), "Avantage durable non démontré. Suivi virtuel à 60 séances. "
                   "Aucune instruction d’achat."])
    return "\n".join(lignes)
