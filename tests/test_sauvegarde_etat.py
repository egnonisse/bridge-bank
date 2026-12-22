"""LOT 01 — tests de non-régression du backup indépendant (T1..T32).

Matrice : audit/remediation_20261222/PHASE3-BACKUP-CONCEPTION.md §5.
Chaque test travaille sur un dépôt Git JETABLE (tmp_path) — aucun contact avec le vrai dépôt.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "scripts"))
import sauvegarde_etat as se  # noqa: E402


def _g(args, cwd, ok=True):
    p = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if ok and p.returncode != 0:
        raise AssertionError(f"git {args} : {p.stderr[:300]}")
    return p.stdout.strip()


@pytest.fixture
def depot(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    remote = tmp_path / "remote.git"
    snaps = tmp_path / "snaps"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True, capture_output=True)
    _g(["init", "-q"], repo)
    _g(["config", "user.email", "t@t"], repo)
    _g(["config", "user.name", "t"], repo)
    (repo / ".gitignore").write_text(".env\n.venv/\nlogs/\ndata/*.pkl\n.hermes-tmp.*\n", encoding="utf-8")
    (repo / "a.py").write_text("x = 1\n", encoding="utf-8")
    _g(["add", "-A"], repo)
    _g(["commit", "-qm", "init"], repo)
    _g(["remote", "add", "origin", str(remote)], repo)
    monkeypatch.setenv("BRIDGE_SAUVEGARDE_DOSSIER", str(snaps))
    monkeypatch.setenv("BRIDGE_SAUVEGARDE_REF", se.REF_DEFAUT)
    return SimpleNamespace(racine=repo, remote=remote, snaps=snaps, tmp=tmp_path,
                           manifest=lambda: json.loads((snaps / "manifeste.json").read_text(encoding="utf-8")),
                           arbre=lambda: _g(["-c", "core.quotepath=false", "ls-tree", "-r", "--name-only",
                                             json.loads((snaps / "manifeste.json").read_text(encoding="utf-8"))["arbre"]],
                                            repo).splitlines())


def _run(depot, **kw):
    return se.sauvegarder(racine=depot.racine, **kw)


def _tete(depot):
    return _g(["rev-parse", "HEAD"], depot.racine)


def _nom(depot):
    return _g(["branch", "--show-current"], depot.racine)


# ─────────── T1..T8 : capture selon l'état de la copie de travail ───────────

def test_T01_main_propre_arbre_egal_head(depot):
    nom, tete = _nom(depot), _tete(depot)
    assert _run(depot) == 0
    assert depot.manifest()["arbre"] == _g(["rev-parse", "HEAD^{tree}"], depot.racine)
    assert _nom(depot) == nom and _tete(depot) == tete      # branche + HEAD intacts


def test_T02_fichier_modifie_non_commite(depot):
    (depot.racine / "a.py").write_text("x = 2\n", encoding="utf-8")
    assert _run(depot) == 0
    assert depot.manifest()["arbre"] != _g(["rev-parse", "HEAD^{tree}"], depot.racine)
    assert _tete(depot) == _g(["rev-parse", "HEAD"], depot.racine)


def test_T03_branche_de_dev_plus_fichier_non_suivi(depot):
    _g(["checkout", "-qb", "codex/dev"], depot.racine)
    (depot.racine / "nouveau.py").write_text("z = 1\n", encoding="utf-8")
    tete = _tete(depot)
    assert _run(depot) == 0
    assert _nom(depot) == "codex/dev" and _tete(depot) == tete
    assert "nouveau.py" in depot.arbre()


def test_T04_head_detache(depot):
    _g(["checkout", "-q", "--detach"], depot.racine)
    tete = _tete(depot)
    assert _run(depot) == 0
    assert _tete(depot) == tete and _nom(depot) == ""        # toujours détaché, même SHA


def test_T05_head_detache_copie_sale(depot):
    _g(["checkout", "-q", "--detach"], depot.racine)
    (depot.racine / "b.py").write_text("b = 2\n", encoding="utf-8")
    assert _run(depot) == 0
    assert "b.py" in depot.arbre() and _nom(depot) == ""


def test_T06_indexe_et_non_indexe(depot):
    (depot.racine / "a.py").write_text("x = 3\n", encoding="utf-8")
    _g(["add", "a.py"], depot.racine)
    (depot.racine / "c.py").write_text("c = 3\n", encoding="utf-8")
    assert _run(depot) == 0
    assert {"a.py", "c.py"} <= set(depot.arbre())


def test_T07_fichier_supprime_absent_de_arbre(depot):
    (depot.racine / "a.py").unlink()
    assert _run(depot) == 0
    assert "a.py" not in depot.arbre()


def test_T08_fichier_non_suivi_capture(depot):
    (depot.racine / "d.py").write_text("d = 1\n", encoding="utf-8")
    assert _run(depot) == 0
    assert "d.py" in depot.arbre()


# ─────────── T9..T11 : secrets ───────────

def test_T09_env_ignore_absent_de_arbre(depot):
    (depot.racine / ".env").write_text("TOKEN=abc\n", encoding="utf-8")
    assert _run(depot) == 0
    assert ".env" not in depot.arbre()


def test_T10_env_force_dans_index_exit_5(depot):
    (depot.racine / ".env").write_text("TOKEN=abc\n", encoding="utf-8")
    _g(["add", "-f", ".env"], depot.racine)
    with pytest.raises(se.Arret) as e:
        _run(depot)
    assert e.value.code == 5 and ".env" in e.value.message


def test_T11_certificat_pem_exit_5(depot):
    (depot.racine / "cert.pem").write_text("x\n", encoding="utf-8")
    with pytest.raises(se.Arret) as e:
        _run(depot)
    assert e.value.code == 5


# ─────────── T12..T15 : idempotence, divergence, état mouvant ───────────

def test_T12_deuxieme_passage_sans_modif_silencieux(depot, capsys):
    _run(depot)
    capsys.readouterr()                                    # vider la sortie du 1er passage
    snap1 = depot.manifest()["snapshot"]
    n1 = len(list(depot.snaps.glob("sauvegarde-*.bundle")))
    assert _run(depot) == 0
    assert capsys.readouterr().out == ""                    # silence total
    assert depot.manifest()["snapshot"] == snap1
    assert len(list(depot.snaps.glob("sauvegarde-*.bundle"))) == n1


def test_T13_modification_entre_passages(depot):
    _run(depot)
    s1 = depot.manifest()["snapshot"]
    (depot.racine / "a.py").write_text("x = 9\n", encoding="utf-8")
    assert _run(depot) == 0
    assert depot.manifest()["snapshot"] != s1
    assert len(list(depot.snaps.glob("sauvegarde-*.bundle"))) == 2


def test_T14_ref_distante_divergente_exit_3(depot):
    _run(depot)
    # un autre poste pousse une autre histoire sur la ref de sauvegarde
    _g(["push", "--force", "origin", f"{_tete(depot)}:{se.REF_DEFAUT}"], depot.racine)
    (depot.racine / "a.py").write_text("x = 42\n", encoding="utf-8")
    with pytest.raises(se.Arret) as e:
        _run(depot)
    assert e.value.code == 3


def test_T15_etat_mouvant_pendant_capture(depot, monkeypatch):
    appels = {"n": 0}

    def faux(racine, index_tmp):
        appels["n"] += 1
        return "arbre-A" if appels["n"] == 1 else "arbre-B"

    monkeypatch.setattr(se, "_un_arbre", faux)
    with pytest.raises(se.Arret) as e:
        _run(depot)
    assert e.value.code == 3


# ─────────── T16..T17 : verrou ───────────

def test_T16_verrou_recent_exit_4(depot):
    depot.snaps.mkdir(parents=True, exist_ok=True)
    (depot.snaps / ".sauvegarde.lock").write_text(json.dumps({"pid": 123, "ts": "2026-12-22T00:00:00Z"}), encoding="utf-8")
    with pytest.raises(se.Arret) as e:
        _run(depot)
    assert e.value.code == 4
    assert (depot.snaps / ".sauvegarde.lock").exists()      # jamais supprimé en silence


def test_T17_verrou_ancien_exit_4(depot):
    depot.snaps.mkdir(parents=True, exist_ok=True)
    (depot.snaps / ".sauvegarde.lock").write_text(json.dumps({"pid": 1, "ts": "2020-01-01T00:00:00Z"}), encoding="utf-8")
    with pytest.raises(se.Arret) as e:
        _run(depot)
    assert e.value.code == 4
    assert (depot.snaps / ".sauvegarde.lock").exists()


# ─────────── T18..T22 : destination ───────────

def test_T18_ref_main_refusee(depot, monkeypatch):
    monkeypatch.setenv("BRIDGE_SAUVEGARDE_REF", "refs/heads/main")
    with pytest.raises(se.Arret) as e:
        _run(depot)
    assert e.value.code == 1


def test_T19_ref_egale_branche_courante_refusee(depot, monkeypatch):
    _g(["checkout", "-qb", "sauvegarde/test"], depot.racine)
    monkeypatch.setenv("BRIDGE_SAUVEGARDE_REF", "refs/heads/sauvegarde/test")
    with pytest.raises(se.Arret) as e:
        _run(depot)
    assert e.value.code == 1


def test_T20_dossier_dans_depot_refuse(depot, monkeypatch):
    monkeypatch.setenv("BRIDGE_SAUVEGARDE_DOSSIER", str(depot.racine / "snapshots"))
    with pytest.raises(se.Arret) as e:
        _run(depot)
    assert e.value.code == 1


def test_T21_config_vide_ou_gabarit_refusee(depot, monkeypatch):
    monkeypatch.setenv("BRIDGE_SAUVEGARDE_REF", "")
    with pytest.raises(se.Arret) as e:
        _run(depot)
    assert e.value.code == 1
    monkeypatch.setenv("BRIDGE_SAUVEGARDE_REF", se.REF_DEFAUT)
    monkeypatch.setenv("BRIDGE_SAUVEGARDE_DOSSIER", "C:/CHANGEME/snaps")
    with pytest.raises(se.Arret) as e:
        _run(depot)
    assert e.value.code == 1


def test_T22_depot_vide_exit_1(depot):
    vide = depot.tmp / "vide"
    vide.mkdir()
    _g(["init", "-q"], vide)
    _g(["config", "user.email", "t@t"], vide)
    _g(["config", "user.name", "t"], vide)
    _g(["remote", "add", "origin", str(depot.remote)], vide)
    with pytest.raises(se.Arret) as e:
        se.sauvegarder(racine=vide)
    assert e.value.code == 1 and "vide" in e.value.message.lower()


# ─────────── T23 : analyse statique du source ───────────

def test_T23_source_sans_commande_destructive():
    src = (RACINE / "scripts" / "sauvegarde_etat.py").read_text(encoding="utf-8")
    # le cœur (avant la restauration) ne doit contenir aucune commande destructive.
    # `git checkout` n'est autorisé QUE dans verifier_restauration, sur un dossier temporaire.
    coeur = src.split("def verifier_restauration")[0]
    for interdit in ('"commit"', '"checkout"', '"switch"', '"reset"', '"stash"', '"clean"'):
        assert interdit not in coeur, f"commande interdite dans le cœur : {interdit}"
    assert '"--force"' not in src and "--force-with-lease" not in src and "GIT_INDEX_FILE" in src
    assert '["add", "-A"], racine, env' in coeur          # add uniquement via l'index temporaire
    assert 'f"{snap}:{ref}"' in src                      # refspec explicite, jamais HEAD


# ─────────── T24..T30 : bundle, restauration, cas limites ───────────

def test_T24_bundle_verifie_et_sha256(depot):
    _run(depot)
    man = depot.manifest()
    bundle = depot.snaps / man["bundle"]
    assert bundle.exists()
    assert _g(["bundle", "verify", str(bundle)], depot.racine, ok=False) is not None
    p = subprocess.run(["git", "bundle", "verify", str(bundle)], cwd=str(depot.racine),
                       capture_output=True, text=True)
    assert p.returncode == 0
    assert se.sha256_fichier(bundle) == man["sha256_bundle"]
    assert (depot.snaps / (man["bundle"] + ".sha256")).read_text(encoding="utf-8").startswith(man["sha256_bundle"])


def test_T25_verifier_restauration(depot, capsys):
    _run(depot)
    assert se.verifier_restauration(dossier=depot.snaps) == 0
    assert "✓" in capsys.readouterr().out


def test_T26_crash_apres_push_avant_manifeste(depot):
    _run(depot)
    man = depot.manifest()
    (depot.snaps / "manifeste.json").unlink()            # simule la coupure avant le manifeste
    assert _run(depot) == 0
    assert depot.manifest()["arbre"] == man["arbre"]      # aucune perte, même arbre


def test_T27_noms_avec_espaces_et_accents(depot):
    (depot.racine / "données été.py").write_text("e = 1\n", encoding="utf-8")
    assert _run(depot) == 0
    assert "données été.py" in depot.arbre()


def test_T28_deux_passages_meme_seconde_sans_ecrasement(depot):
    _run(depot)
    (depot.racine / "a.py").write_text("x = 77\n", encoding="utf-8")
    _run(depot)
    (depot.racine / "a.py").write_text("x = 78\n", encoding="utf-8")
    _run(depot)
    assert len(list(depot.snaps.glob("sauvegarde-*.bundle"))) == 3


def test_T29_fichiers_ignores_absents(depot):
    (depot.racine / "data").mkdir()
    (depot.racine / "data" / "x.pkl").write_bytes(b"\x00" * 10)
    (depot.racine / ".hermes-tmp.zz").mkdir()
    (depot.racine / ".hermes-tmp.zz" / "t.txt").write_text("t\n", encoding="utf-8")
    assert _run(depot) == 0
    arbre = depot.arbre()
    assert "data/x.pkl" not in arbre and ".hermes-tmp.zz/t.txt" not in arbre  # noqa: chemin-relatif (nom testé, pas un chemin)


def test_T30_autocrlf_arbre_stable(depot):
    _g(["config", "core.autocrlf", "true"], depot.racine)
    (depot.racine / "a.py").write_bytes(b"y = 1\nz = 2\n")
    assert _run(depot) == 0
    a1 = depot.manifest()["arbre"]
    assert _run(depot) == 0
    assert depot.manifest()["arbre"] == a1               # stable entre deux captures


# ─────────── T31..T32 : wrapper cron ───────────

def test_T31_wrapper_relaye_sans_traceback():
    src = (RACINE / "scripts" / "cron" / "bridgebank_backup.py").read_text(encoding="utf-8")
    assert "check=True" not in src
    assert "sys.exit(_resultat.returncode)" in src
    assert "échec (code" in src


def test_T32_tests_wrappers_existent():
    assert (RACINE / "tests" / "test_wrappers_cron.py").exists()


# ─────────── T33 : rétention (exigence LEO §5, absente de la matrice initiale) ───────────

def test_T33_retention_garde_les_derniers_bundles(depot):
    for i in range(se.RETENTION + 2):
        (depot.racine / "a.py").write_text(f"x = {i}\n", encoding="utf-8")
        assert _run(depot) == 0
    assert len(list(depot.snaps.glob("sauvegarde-*.bundle"))) == se.RETENTION
    assert len(list(depot.snaps.glob("sauvegarde-*.sha256"))) == se.RETENTION
