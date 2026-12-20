"""Tests de la fiche spé (schémas, zones, verdicts, anti-spam d'état)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402

from src.strategie.spec_fiche import build_fiche  # noqa: E402
from src.strategie.spec_profiles import detect_schemas, zone_of, zone_label  # noqa: E402


@pytest.fixture(autouse=True)
def _aucun_appel_reseau(monkeypatch):
    """Aucun test ne doit toucher le réseau.

    Leçon du 30/10/2026 : `build_fiche` interroge le fondamental (`get_fundamentals`
    -> `get_dps_afx` -> `requests.get`). Tant que le site répondait, l'appel restait
    invisible (< 1 s) ; quand il a cessé de répondre, CHAQUE test de fiche a bloqué
    ~128 s (5 tests = 640 s sur 648 : la suite entière passait de 3 min à 11 min).
    En production l'appel est voulu (la fiche SIGNALE le payout et le PER) ; ici il est
    remplacé par « fondamental inconnu » — ce que le code traite déjà comme une
    abstention (dps=0, payout=None), jamais une exception.
    """
    from src.collecte import fundamentals

    monkeypatch.setattr(fundamentals, "get_fundamentals", lambda code: {})
    monkeypatch.setattr(fundamentals, "get_dps", lambda code: None)


def test_cassure_verdict_oui_et_niveaux():
    closes = [100.0] * 300 + [150.0]  # casse 1 an de plafond à 100
    f = build_fiche("TEST", "Test", closes)
    assert f is not None
    assert f.verdict == "OUI"
    assert f.blocks["main"] == "CASSURE"
    assert f.blocks["entry_lo"] == 100.0      # le plafond cassé
    assert abs(f.blocks["entry_hi"] - 105.0) < 1e-6
    assert abs(f.blocks["stop"] - 85.0) < 1e-6
    msg = f.message()
    assert "CASSURE" in msg
    # Les stats affichées doivent être CELLES DU FICHIER CALIBRÉ, pas un chiffre figé ici :
    # le calibrage est rejouable (scripts/calibrate_spec_profiles.py) et les effectifs
    # changent quand le cache de cours évolue — CASSURE est passé de 10 à 5 cas le
    # 02/11/2026, ce qui a fait échouer la valeur figée « 70 % de 10 cas ».
    from src.strategie.spec_profiles import PROFILES_FILE

    stats = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))["CASSURE"]
    assert f"{stats['win_12m'] * 100:.0f} % de {stats['n']} cas OBSERVÉS" in msg
    assert "34,300" not in msg                # pas de chiffre en dur d'un autre titre


def test_panique_en_zone_piege_dit_non():
    # 260 séances stables à 100, puis chute continue -> RSI < 30 et zone écrasée
    closes = [100.0] * 260 + [100 - 2 * i for i in range(1, 15)]
    f = build_fiche("TEST", "Test", closes)
    assert f is not None
    assert "PANIQUE" in f.schemas
    assert f.verdict == "NON"
    assert "LA FICHE DIT NON" in f.message()
    assert "ne devient JAMAIS un loyer" in f.message()


def test_aucun_schema_retourne_none():
    closes = [100.0] * 300
    assert build_fiche("TEST", "Test", closes) is None


def test_serie_trop_courte_retourne_none():
    assert build_fiche("TEST", "Test", [100.0] * 100) is None


def test_detect_schemas_eveil():
    # rebond de +10 % depuis le creux des 60 séances
    closes = [100.0] * 260 + [90.0] * 30 + [99.5, 100.0, 101.0, 103.0, 105.0]
    schemas = detect_schemas(closes)
    assert "EVEIL" in schemas


def test_zone_labels():
    assert zone_label(0.05) == "BAS_ECRASE"
    assert zone_label(0.30) == "BAS_SOLIDE"
    assert zone_label(0.50) == "MILIEU"
    assert zone_label(0.70) == "HAUT_FRAGILE"
    assert zone_label(0.95) == "FORCE"


def test_zone_of_extremes():
    closes = [x for x in range(100, 200)] + [150.0]
    z = zone_of(closes, years=1)
    assert 0.49 < z < 0.51


def test_antispam_state(monkeypatch, tmp_path):
    from src.strategie import spec_veille as sv

    monkeypatch.setattr(sv, "STATE_FILE", Path(tmp_path) / "state.json")
    st = sv.load_state()
    assert st == {}
    st["X:CASSURE"] = "2026-09-01"
    sv.save_state(st)
    assert sv.load_state()["X:CASSURE"] == "2026-09-01"


def test_live_aberrant_ignore(monkeypatch):
    """Règle 19/09 : un live > ±50 % vs clôture est ignoré (parse faux/split)."""
    from src.strategie import spec_veille as sv

    hist_fake = {"TEST": None}
    monkeypatch.setattr(sv, "load_all_history",
                        lambda *a, **k: _fake_hist())
    monkeypatch.setattr(sv, "load_state", lambda: {})
    monkeypatch.setattr(sv, "save_state", lambda s: None)
    # scan() importe live_quotes en local (`from ..collecte.live import ...`) →
    # patcher src.collecte.live, pas le module spec_veille
    from src.collecte import live as live_mod

    monkeypatch.setattr(live_mod, "live_quotes", lambda codes: {"TEST": 363.0})
    res = sv.scan(all_=True)
    # série plate à 70 F + live aberrant 363 F (+419 %) → le live doit être
    # ignoré → aucun schéma détecté (sans le garde-fou, 363 créerait une
    # fausse cassure et une fiche avec price 363)
    assert res == []


class _Bar:
    def __init__(self, close):
        self.close = close
        self.date = None
        self.volume = 0


def _fake_hist():
    # série : 500 barres plates à 70 → aucune cassure possible à 70
    return {"TEST": [_Bar(70.0)] * 500}


# ═════════ l'affichage du PER dans la fiche (B2-01 appliqué, 13/10/2026) ═════════════

def test_per_indisponible_ne_s_affiche_pas_per_zero(monkeypatch):
    """Défaut vécu (fiches UNXC du 12/10) : un PER INDISPONIBLE s'affichait « PER 0.0 »,
    ce qui se lit comme un vrai PER nul. Doctrine B2-01 (le « 0.00 » de brvm.org = non
    calculable) appliquée à l'affichage : « PER non calculable ». Le dividende reste."""
    monkeypatch.setattr("src.collecte.fundamentals.get_fundamentals",
                        lambda code: {"code": code, "per": None, "dps": 60.75,
                                      "per_date": ""})
    closes = [100.0] * 300 + [150.0]          # cassure de 1 an -> fiche garantie
    f = build_fiche("TEST", "Test", closes)
    assert f is not None
    msg = f.message()
    assert "PER 0.0" not in msg
    assert "PER non calculable" in msg
    assert "Fondamental connu" in msg and "F/an" in msg


def test_per_disponible_reste_affiche(monkeypatch):
    monkeypatch.setattr("src.collecte.fundamentals.get_fundamentals",
                        lambda code: {"code": code, "per": 12.5, "dps": 60.75,
                                      "per_date": "2026-10-12"})
    closes = [100.0] * 300 + [150.0]
    f = build_fiche("TEST", "Test", closes)
    msg = f.message()
    assert "PER 12.5" in msg
    assert "PER non calculable" not in msg


# ═══════════════════ B1-10 / B1-11 (13/10/2026) — repli signalé, volume, stop ═════════

def test_b1_10_le_repli_est_journalise_et_marque(monkeypatch, tmp_path):
    """Un spec_profiles.json absent ne doit PLUS produire des chiffres de septembre
    en silence : le repli est marqué `_fallback` et la fiche le DIT au lecteur."""
    from src.strategie import spec_profiles as sp

    monkeypatch.setattr(sp, "PROFILES_FILE", tmp_path / "absent.json")
    prof = sp.load_profiles()
    assert prof.get("_fallback") is True

    closes = [100.0] * 300 + [150.0]
    f = build_fiche("TEST", "Test", closes)
    assert f is not None
    assert "STATISTIQUES DE SECOURS" in f.message()


def test_b1_10_volume_nul_ne_confirme_aucune_cassure():
    """Médiane de volumes nulle (titre illiquide) : la cassure ne se confirme plus
    d'office — avant, `med <= 0` accordait la confirmation sans aucun volume réel."""
    closes = [100.0] * 300 + [150.0]
    volumes_nuls = [0.0] * len(closes)
    assert "CASSURE" not in detect_schemas(closes, volumes_nuls)
    # Contrôle : avec un volume réel, la confirmation repasse (le test sait échouer).
    volumes_ok = [10.0] * len(closes)
    volumes_ok[-1] = 50.0
    assert "CASSURE" in detect_schemas(closes, volumes_ok)


def test_b1_11_le_stop_publie_le_prix_paye_aux_deux_bornes():
    """Le stop est −15 % du PRIX PAYÉ : la fiche publie la borne basse (achat au bas
    de la fourchette) ET la borne haute — plus de « Stop −15 % » unique trompeur."""
    closes = [100.0] * 300 + [150.0]
    f = build_fiche("TEST", "Test", closes)
    assert f is not None
    assert abs(f.blocks["stop"] - 85.0) < 1e-6              # 100 × 0,85
    assert abs(f.blocks["stop_hi"] - 105.0 * 0.85) < 1e-6   # 105 × 0,85
    msg = f.message()
    assert "Stop −15 % de TON prix payé" in msg
    assert "achat plus haut" in msg


def test_rebond_simple_veille():
    f = build_fiche("TEST", "Test", [150.] * 250 + [100.] * 55 + [120.])
    assert f.blocks["main"] == "EVEIL"
    assert f.verdict == "VEILLE"
    assert "SI TU DÉCIDES DE JOUER" not in f.message()
    assert "Équilibre" in f.message()
