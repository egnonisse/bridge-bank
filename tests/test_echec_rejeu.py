from types import SimpleNamespace

import pytest

from scripts import verifier_chiffres_publies as verification


def test_echec_script_interdit_sortie_ancienne(monkeypatch):
    monkeypatch.setattr(verification.subprocess, "run",
                        lambda *a, **k: SimpleNamespace(returncode=1, stderr="indisponible"))
    with pytest.raises(RuntimeError, match="indisponible"):
        verification._lancer("validation_longue.py")
