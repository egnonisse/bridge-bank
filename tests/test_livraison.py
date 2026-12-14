from unittest.mock import Mock
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from src import alerts, notify
from src.alertes import journal_alertes


@pytest.fixture
def bot(tmp_path, monkeypatch):
    monkeypatch.setattr(alerts, "STATE_FILE", tmp_path / "etat.json")
    monkeypatch.setattr(journal_alertes, "ALERTES_JOURNAL", tmp_path / "messages.jsonl")
    monkeypatch.setattr(notify, "carte", lambda: {})
    bot = notify.TelegramNotifier("test", "test")
    bot._envoyer = Mock(return_value=False)
    return bot


@pytest.mark.parametrize("nombre", [0, 1, 3])
def test_nombre_cycles(bot, nombre, monkeypatch):
    api = Mock()
    api.market_snapshot.return_value.by_code.return_value = None
    monkeypatch.setattr(alerts.time, "sleep", Mock())
    alerts.run_loop(api, bot, {"A": {}}, session_only=False, max_runs=nombre)
    assert api.market_snapshot.call_count == nombre
    assert alerts.time.sleep.call_count == max(0, nombre - 1)


def test_reprise_sans_recursion(bot):
    bot.send("A")
    bot.renvoyer_non_delivrees()
    bot.renvoyer_non_delivrees()
    assert bot._envoyer.call_count == 2


def test_collision_et_plafond(bot, monkeypatch):
    instant = datetime.now()
    horloge = Mock(wraps=datetime)
    horloge.now.return_value = instant
    monkeypatch.setattr(notify, "datetime", horloge)
    bot.send("A")
    bot.send("B")
    bot._envoyer.return_value = True
    assert bot.renvoyer_non_delivrees(max_envois=0) == []
    for _ in range(2):
        assert len(bot.renvoyer_non_delivrees(max_envois=1)) == 1
    assert not bot.renvoyer_non_delivrees()


def test_interruption_avant_envoi(bot):
    api = Mock()
    api.market_snapshot.return_value.by_code.return_value = SimpleNamespace(
        last=110, name="Test", code="A", change_pct=0)
    def moteur():
        return alerts.AlertEngine(api, bot, {"A": {"max": 100}}, session_only=False)
    messages = moteur().check_once()
    assert len(messages) == 1
    suite = moteur()
    assert suite.check_once() == messages
    bot._envoyer.return_value = True
    suite.delivrer(messages[0])
    assert moteur().check_once() == []


def test_seance_utc(monkeypatch, bot):
    horloge = Mock()
    horloge.now.return_value = datetime(2026, 12, 14, 9, tzinfo=timezone.utc)
    monkeypatch.setattr(alerts, "datetime", horloge)
    assert alerts.AlertEngine(Mock(), bot, {})._in_session()
    horloge.now.assert_called_once_with(timezone.utc)


def test_reprise_apres_journalisation(bot):
    api = Mock()
    api.market_snapshot.return_value.by_code.return_value = SimpleNamespace(
        last=110, name="Test", code="A", change_pct=0)
    moteur = alerts.AlertEngine(api, bot, {"A": {"max": 100}}, session_only=False)
    message, = moteur.check_once()
    item, = moteur.pending.values()
    bot._envoyer.return_value = True
    bot.send(message, identifiant=item["id"])
    suite = alerts.AlertEngine(api, bot, moteur.watchlist, session_only=False)
    assert suite.check_once() == []
    assert bot._envoyer.call_count == 1
