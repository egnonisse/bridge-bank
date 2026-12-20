"""Moteur d'alertes personnalisées sur la watchlist.

Vérifie le snapshot marché (1 appel API) à intervalle régulier et notifie
Telegram quand un seuil est franchi. L'état des alertes déclenchées est
persisté dans data/alerts_state.json pour éviter les re-notifications
pendant la période de cooldown.
"""
from __future__ import annotations

import json
import logging
from .strategie.nominal import rebaser
import os
import time
from datetime import datetime, time as dtime, timezone
from uuid import uuid4

from .alertes import journal_alertes
from pathlib import Path
from typing import Optional

from .collecte.bsapi import BSApi
from .domaine.models import Quote
from .notify import TelegramNotifier
from .portefeuille.format_fr import nombre  # montants à la française (invariant E1, correction B1-02 du 12/10)
from .infrastructure.paths import DATA_DIR  # chemins centralisés (lot 0 du plan docs/architecture.md)
from .infrastructure.ecriture import ecrire_json_atomique  # P7-01 : ecriture atomique

log = logging.getLogger(__name__)

STATE_FILE = DATA_DIR / "alerts_state.json"


class AlertEngine:
    def __init__(
        self,
        api: BSApi,
        notifier: TelegramNotifier,
        watchlist: dict,
        cooldown_minutes: int = 30,
        session_only: bool = True,
        respect_session: bool = True,
    ) -> None:
        self.api = api
        self.notifier = notifier
        self.watchlist = watchlist or {}
        self.cooldown = cooldown_minutes * 60
        self.session_only = session_only
        self.respect_session = respect_session
        self.state = self._load_state()
        self.pending = self.state.pop("_pending", {})
        self.recovered = set(self.pending)
        if self.pending:
            # Une interruption après journalisation ne doit pas doubler l'envoi.
            connus = {e.get("id") for e in journal_alertes.lire()}
            for key, item in list(self.pending.items()):
                if item["id"] in connus:
                    self._terminer(key)

    # ------------------------------------------------------------------ state
    def _load_state(self) -> dict:
        try:
            if STATE_FILE.exists():
                return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
        return {}

    def _save_state(self) -> None:
        ecrire_json_atomique(STATE_FILE, {**self.state, "_pending": self.pending})

    def _terminer(self, key):
        self.pending.pop(key)
        self.recovered.discard(key)
        # Après un échec journalisé, la reprise appartient au journal.
        self.state[key] = time.time()
        self._save_state()

    def delivrer(self, message: str) -> bool:
        key = next(k for k, item in self.pending.items() if item["message"] == message)
        identifiant = self.pending[key]["id"]
        try:
            ok = self.notifier.send(message, identifiant=identifiant)
        except Exception:
            self.recovered.add(key)
            raise
        if ok or any(e.get("id") == identifiant for e in journal_alertes.lire()):
            self._terminer(key)
        else:
            self.recovered.add(key)
        return ok

    # ------------------------------------------------------------- triggering
    def check_once(self) -> list[str]:
        """Vérifie les seuils une fois. Retourne les messages à notifier."""
        messages: list[str] = []
        if not self.watchlist:
            return messages
        if self.respect_session and self.session_only and not self._in_session():
            return messages

        for key in list(self.recovered):
            item = self.pending[key]
            if time.time() - item["date"] <= 48 * 3600:
                messages.append(item["message"])
            else:
                del self.pending[key]
                self._save_state()
        self.recovered.clear()
        try:
            snapshot = self.api.market_snapshot()
        except Exception as exc:
            log.error("Snapshot failed: %s", exc)
            return messages

        now = time.time()
        for code, rules in self.watchlist.items():
            try:
                rules = rebaser(code, rules)
            except ValueError as exc:
                log.warning("%s", exc)
                continue
            quote = snapshot.by_code(code)
            if quote is None or quote.last <= 0:
                continue
            for cond_type, cond in self._check_rules(quote, rules):
                # B1-07 (lot 2) : clé SANS le prix — sinon un cours qui bouge
                # à chaque tick change la clé et re-notifie malgré le cooldown.
                key = f"{code}:{cond_type}"
                if key in self.pending or self.state.get(key, 0) > now - self.cooldown:
                    continue
                messages.append(f"🔔 *{quote.name}* ({quote.code})\n{cond}")
                self.pending[key] = {"message": messages[-1], "date": now, "id": uuid4().hex}
        self._save_state()
        return messages

    def _check_rules(self, quote: Quote, rules: dict) -> list[tuple[str, str]]:
        """Retourne [(clé stable sans le prix, message)] — la clé sert au cooldown (B1-07)."""
        out: list[tuple[str, str]] = []
        last = quote.last
        var = quote.change_pct

        if rules.get("max") and last >= float(rules["max"]):
            out.append((f"max:{rules['max']}",
                        f"Prix atteint {nombre(last)} FCFA (seuil haut {nombre(float(rules['max']))})"))
        if rules.get("min") and last <= float(rules["min"]):
            out.append((f"min:{rules['min']}",
                        f"Prix tombé à {nombre(last)} FCFA (seuil bas {nombre(float(rules['min']))})"))
        if rules.get("change_pct") and abs(var) >= float(rules["change_pct"]):
            out.append((f"var:{rules['change_pct']}",
                        f"Variation {var:+.2f}% (seuil ±{float(rules['change_pct']):.0f}%)"))
        return out

    # ---------------------------------------------------------------- session
    def _in_session(self) -> bool:
        """Séance BRVM : lundi-vendredi, 08:30-16:00 heure d'Abidjan (UTC)."""
        now = datetime.now(timezone.utc)
        if now.weekday() >= 5:
            return False
        open_t, close_t = dtime(8, 30), dtime(16, 0)
        return open_t <= now.time() <= close_t


def run_loop(
    api: BSApi,
    notifier: TelegramNotifier,
    watchlist: dict,
    interval: int = 300,
    cooldown_minutes: int = 30,
    session_only: bool = True,
    max_runs: Optional[int] = None,
) -> None:
    """Boucle d'alertes : vérifie toutes les `interval` secondes."""
    engine = AlertEngine(api, notifier, watchlist, cooldown_minutes, session_only, respect_session=True)
    log.info("Moteur d'alertes démarré (interval=%ss, %d titres surveillés)", interval, len(watchlist))
    runs = 0
    while max_runs is None or runs < max_runs:
        runs += 1
        messages = engine.check_once()
        for msg in messages:
            log.info("ALERTE: %s", msg)
            if not engine.delivrer(msg):
                log.warning("Livraison non confirmée")
        if max_runs is not None and runs >= max_runs:
            break
        time.sleep(interval)
