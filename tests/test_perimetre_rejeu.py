"""Le contrôle historique doit rester indépendant du cache courant."""
import gzip
import json

import pytest

from scripts import verifier_chiffres_publies as verification
from src.collecte.history_io import charger_cache
from src.infrastructure import paths


def test_archive_alteree_refusee(tmp_path):
    (tmp_path / "sha256.json").write_text(json.dumps({"x.gz": "0" * 64}))
    (tmp_path / "x.gz").write_bytes(gzip.compress(b"{}"))
    with pytest.raises(ValueError, match="Empreinte incorrecte"):
        verification._lire_archive(tmp_path, "x.gz")


def test_reconstitution_sans_cache_actif(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "HISTORY_CACHE", tmp_path / "absent" / "history_clean.pkl")
    verification._preparer(tmp_path, courant=False)
    donnees = tmp_path / "data"
    h = charger_cache(donnees / "history_clean.pkl")
    assert len(h) == 47 and "BBGC" not in h
    assert sum(map(len, h.values())) == 90787
    assert h["SNTS"][-1].close == 44980
    for code, attendu in {"ORAC": 42, "SAFC": 37, "SICC": 13, "UNLC": 21}.items():
        jours = [b.date.date().isoformat() for b in h[code]]
        assert jours == sorted(set(jours))
        assert sum("2024-10-12" <= j < "2024-12-16" for j in jours) == attendu
    assert not (donnees / "mesure_detachements.json").exists()


def test_ecart_chiffre_signale():
    anomalies = []
    verification._comparer_num("observations", 44046, 43227, anomalies)
    assert len(anomalies) == 1
