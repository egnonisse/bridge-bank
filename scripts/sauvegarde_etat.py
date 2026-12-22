"""Sauvegarde d'état Bridge Bank — snapshot immuable, indépendant de la branche de travail.

LOT 01 (22/12/2026). Remplace l'ancien mécanisme qui committait sur la branche courante.

PRINCIPE
  · aucune branche, aucun HEAD, aucun index réel n'est touché ;
  · la capture passe par un index Git TEMPORAIRE (GIT_INDEX_FILE) :
        git read-tree HEAD  →  git add -A  →  git write-tree  →  git commit-tree
  · le snapshot est poussé vers une ref DÉDIÉE (refs/heads/sauvegarde/etat-travail),
    jamais vers une branche de travail ;
  · un bundle horodaté + un manifeste JSON atomique (+ .sha256) sont écrits hors dépôt ;
  · `--verifier-restauration` restaure le bundle dans un dossier temporaire et compare l'arbre.

CODES DE SORTIE (arrêt explicite, jamais de sauvegarde sur une destination arbitraire)
  0 ok (y compris « rien à faire », silencieux)   1 destination invalide / config
  3 état mouvant pendant la capture / ref distante divergente
  4 verrou présent                                 5 fichier interdit (secret)
  6 restauration incohérente
"""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
REF_DEFAUT = "refs/heads/sauvegarde/etat-travail"
DOSSIER_DEFAUT = r"C:\Users\LEO\projects\bridge-bank-snapshots"
REMOTE = "origin"
REF_LOCALE = "refs/sauvegarde/etat-travail"
RETENTION = 8
VERROU_MAX_HEURES = 2

MARQUEURS_GABARIT = ("CHANGEME", "A_DEFINIR", "TODO", "EXEMPLE", "<", ">")
MOTIFS_NOMS_INTERDITS = (
    ".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx",
    "id_rsa*", "id_ed25519*", "credentials*", "*token*", "*secret*",
)
TOLERES = (".env.example",)
# scan de CONTENU (contre-expertise modèle B : le nom seul est une passoire)
MOTIFS_CONTENU_INTERDITS = {
    "cle-privee": r"-----BEGIN [A-Z ]*PRIVATE KEY",
    "cle-sk": r"sk-[A-Za-z0-9_-]{20,}",
    "jeton-github": r"ghp_[A-Za-z0-9]{20,}",
    "jeton-gateway": r"vck_[A-Za-z0-9]{20,}",
    "jeton-telegram": r"[0-9]{8,10}:[A-Za-z0-9_-]{35}",
}


class Arret(Exception):
    """Arrêt explicite : porte le code de sortie ET le message."""

    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


# ─────────────────────────── utilitaires ────────────────────────────

def _git(args, racine, env=None, check=True):
    e = os.environ.copy()
    e.pop("GIT_INDEX_FILE", None)          # jamais l'index de l'appelant
    if env:
        e.update(env)
    p = subprocess.run(
        ["git", *args], cwd=str(racine), capture_output=True, text=True,
        encoding="utf-8", errors="replace", env=e, timeout=300,
    )
    if check and p.returncode != 0:
        raise Arret(3, f"git {' '.join(args[:2])} a échoué : {(p.stderr or p.stdout).strip()[:300]}")
    return p.stdout.strip()


def ref_destination() -> str:
    return os.environ.get("BRIDGE_SAUVEGARDE_REF", REF_DEFAUT).strip()


def dossier_sauvegarde() -> Path:
    return Path(os.environ.get("BRIDGE_SAUVEGARDE_DOSSIER", DOSSIER_DEFAUT))


def _iso_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def valider_destination(racine=None, ref=None, dossier=None):
    """(a) destination explicite, contrôlée avant toute écriture. -> (ref, dossier)"""
    racine = Path(racine) if racine else RACINE
    ref = ref if ref is not None else ref_destination()
    dossier = Path(dossier) if dossier is not None else dossier_sauvegarde()

    if not ref:
        raise Arret(1, "ref de sauvegarde vide")
    if any(m in ref.upper() for m in MARQUEURS_GABARIT):
        raise Arret(1, f"ref de sauvegarde non configurée (marqueur de gabarit) : {ref}")
    if not ref.startswith("refs/heads/sauvegarde/"):
        raise Arret(1, f"ref de sauvegarde invalide (attendu refs/heads/sauvegarde/…) : {ref}")
    if ref in ("refs/heads/main", "refs/heads/master"):
        raise Arret(1, "la sauvegarde n'écrit jamais dans main")
    courante = _git(["branch", "--show-current"], racine)
    if courante and ref == f"refs/heads/{courante}":
        raise Arret(1, "la ref de sauvegarde est la branche de travail courante")
    if any(m in str(dossier).upper() for m in MARQUEURS_GABARIT):
        raise Arret(1, "dossier de sauvegarde non configuré (marqueur de gabarit)")
    d = dossier.resolve()
    r = racine.resolve()
    if d == r or d.is_relative_to(r):
        raise Arret(1, "le dossier de sauvegarde est DANS le dépôt")
    if not _git(["remote", "get-url", REMOTE], racine, check=False):
        raise Arret(1, "remote origin absent")
    return ref, dossier


def empreinte_statut(racine) -> str:
    """Empreinte de l'état du dépôt (pour détecter un fichier modifié pendant la capture)."""
    s = _git(["status", "--porcelain=v1", "-z"], racine)
    return hashlib.sha256(s.encode("utf-8", "replace")).hexdigest()


def _un_arbre(racine, index_tmp: Path) -> str:
    """Un arbre = copie de l'index réel + `git add -A` + `write-tree` (index temporaire)."""
    gdir = Path(_git(["rev-parse", "--absolute-git-dir"], racine))
    vrai_index = gdir / "index"
    if vrai_index.exists():
        # Windows : l'index peut être verrouillé un instant par un autre git/IDE → 3 essais
        for essai in range(3):
            try:
                shutil.copyfile(vrai_index, index_tmp)
                break
            except PermissionError:
                if essai == 2:
                    raise Arret(4, f"index verrouillé : {vrai_index} — réessayer plus tard")
                time.sleep(0.1)
    env = {"GIT_INDEX_FILE": index_tmp.as_posix()}      # chemin POSIX (Windows : C:/…)
    try:
        _git(["add", "-A"], racine, env)
        return _git(["write-tree"], racine, env)
    finally:
        try:
            index_tmp.unlink()
        except OSError:
            pass


def capturer(racine, index_tmp: Path, parent: str = "HEAD"):
    """Capture l'état de travail via un index temporaire. -> (arbre, snapshot, nb_fichiers)

    L'index temporaire part d'une COPIE de l'index réel (`.git/index`) puis `git add -A` :
    l'état capturé = index + copie de travail, sans jamais toucher l'index réel.
    DOUBLE capture : deux arbres consécutifs doivent être identiques (sinon un fichier a changé
    pendant la lecture → Arrêt 3). Contre-expertise modèle A (B2) : une empreinte de statut ne
    voit pas un contenu modifié sur un fichier déjà marqué « M ».
    `parent` : un snapshot précédent (chaînage) ou HEAD.
    """
    if not _git(["rev-parse", "--verify", "HEAD"], racine, check=False):
        raise Arret(1, "dépôt vide : aucun commit")
    arbre = _un_arbre(racine, index_tmp)
    arbre2 = _un_arbre(racine, index_tmp.with_name(index_tmp.name + ".2"))
    if arbre != arbre2:
        raise Arret(3, "état mouvant : deux captures successives diffèrent — rien n'est poussé")
    n = len([x for x in _git(["ls-tree", "-r", "-z", "--name-only", arbre], racine).split("\0") if x])
    # message DÉTERMINISTE (pas d'horodatage) : même arbre + même parent => même commit => même SHA
    snap = _git(["commit-tree", arbre, "-p", parent, "-m", "sauvegarde: état de travail"], racine)
    return arbre, snap, n


def controler_secrets(arbre, racine):
    """(e) deux barrières : noms interdits puis CONTENU (git grep sur l'arbre)."""
    noms = [x for x in _git(["ls-tree", "-r", "-z", "--name-only", arbre], racine).split("\0") if x]
    fautifs = []
    for nom in noms:
        base = nom.rsplit("/", 1)[-1]
        if any(fnmatch.fnmatch(base, p) for p in TOLERES):
            continue
        if any(fnmatch.fnmatch(base, p) for p in MOTIFS_NOMS_INTERDITS):
            fautifs.append(f"{nom} (nom interdit)")
        if nom == ".env":
            fautifs.append(f"{nom} (.env présent dans l'arbre)")
    for genre, motif in MOTIFS_CONTENU_INTERDITS.items():
        out = _git(["grep", "-I", "-l", "-E", motif, arbre], racine, check=False)
        for ligne in out.splitlines():
            if ligne.strip():
                chemin = ligne.split(":", 1)[1] if ":" in ligne else ligne
                fautifs.append(f"{chemin} ({genre})")
    if fautifs:
        raise Arret(5, "fichier(s) interdit(s) dans le snapshot — aucun push, aucun bundle :\n  "
                    + "\n  ".join(sorted(set(fautifs))[:10]))


def lire_manifeste(dossier: Path):
    p = dossier / "manifeste.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def ecrire_atomique(chemin: Path, contenu: bytes):
    tmp = chemin.with_name(chemin.name + ".tmp")
    tmp.write_bytes(contenu)
    # Windows : os.replace lève PermissionError si un lecteur (antivirus, éditeur) tient le fichier
    for essai in range(3):
        try:
            os.replace(tmp, chemin)
            return
        except PermissionError:
            if essai == 2:
                raise
            time.sleep(0.1)


def sha256_fichier(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def ls_remote(ref, racine) -> str:
    out = _git(["ls-remote", REMOTE, ref], racine, check=False)
    return out.split("\t")[0].strip() if out else ""


# ─────────────────────────── cœur ───────────────────────────

def sauvegarder(racine=None, ref=None, dossier=None, forcer_verrou=False) -> int:
    racine = Path(racine) if racine else RACINE
    ref, dossier = valider_destination(racine, ref, dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    verrou = dossier / ".sauvegarde.lock"

    if forcer_verrou and verrou.exists():
        verrou.unlink()
    try:
        fd = os.open(str(verrou), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, json.dumps({"pid": os.getpid(), "ts": _iso_now()}).encode())
        os.close(fd)
    except FileExistsError:
        try:
            info = json.loads(verrou.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            info = {}
        raise Arret(4, f"verrou présent : {verrou} (pid {info.get('pid')}, {info.get('ts')}) "
                    f"— le supprimer après vérification, ou --forcer-verrou")

    try:
        avant = empreinte_statut(racine)
        man = lire_manifeste(dossier)
        distant = ls_remote(ref, racine)
        if man and distant and distant != man.get("snapshot"):
            # un autre poste a poussé un autre snapshot → divergence, aucun force, rien n'est écrit
            raise Arret(3, f"la ref distante {ref} a divergé ({distant[:12]}) — aucun force, rien n'est écrit")
        # chaînage : le nouveau snapshot a pour parent le snapshot précédent (fast-forward garanti)
        index_tmp = dossier / f".index-{os.getpid()}.tmp"
        arbre, snap, nb = capturer(racine, index_tmp, parent=distant or "HEAD")
        apres = empreinte_statut(racine)
        if avant != apres:
            raise Arret(3, "état mouvant : un fichier a changé pendant la capture — rien n'est poussé")

        controler_secrets(arbre, racine)

        if man and man.get("arbre") == arbre and distant == man.get("snapshot"):
            return 0                                   # idempotent : silence total

        # (1) ref locale dédiée (jamais une branche) + (2) push avec refspec explicite {sha}:{ref}
        _git(["update-ref", REF_LOCALE, snap], racine)
        _git(["push", REMOTE, f"{snap}:{ref}"], racine)

        # (3) bundle horodaté + .sha256
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        nom = f"sauvegarde-{stamp}.bundle"
        cible = dossier / nom
        k = 2
        while cible.exists():
            nom = f"sauvegarde-{stamp}-{k}.bundle"
            cible = dossier / nom
            k += 1
        tmp = cible.with_name(cible.name + ".tmp")
        _git(["bundle", "create", str(tmp), REF_LOCALE], racine)
        os.replace(tmp, cible)
        _git(["bundle", "verify", str(cible)], racine)
        sha = sha256_fichier(cible)
        ecrire_atomique(dossier / (nom + ".sha256"), f"{sha}  {nom}\n".encode())

        # (4) manifeste EN DERNIER (point de commit de la transaction)
        manifeste = {
            "snapshot": snap, "arbre": arbre, "parents": [_git(["rev-parse", "HEAD"], racine)],
            "fichiers": nb, "octets": int(_git(["cat-file", "-s", arbre], racine) or 0),
            "bundle": nom, "sha256_bundle": sha, "cree_le": _iso_now(),
        }
        ecrire_atomique(dossier / "manifeste.json",
                        json.dumps(manifeste, ensure_ascii=False, indent=1).encode("utf-8"))

        # (5) rétention sur le NOM (horodaté) — jamais le mtime
        bundles = sorted(dossier.glob("sauvegarde-*.bundle"))
        for vieux in bundles[:-RETENTION]:
            for p in (vieux, vieux.with_name(vieux.name + ".sha256")):
                try:
                    p.unlink()
                except OSError:
                    pass
        print(f"✓ Backup Bridge Bank : snapshot {snap[:12]} — {nb} fichier(s) — bundle {nom}")
        return 0
    finally:
        try:
            verrou.unlink()
        except OSError:
            pass


def verifier_restauration(dossier=None) -> int:
    """(h) restaure le dernier bundle dans un dossier temporaire et compare l'arbre."""
    dossier = Path(dossier) if dossier else dossier_sauvegarde()
    man = lire_manifeste(dossier)
    if not man:
        raise Arret(1, "aucun manifeste — lancer une sauvegarde d'abord")
    bundle = dossier / man["bundle"]
    if not bundle.exists():
        raise Arret(6, f"bundle absent : {bundle}")
    if sha256_fichier(bundle) != man.get("sha256_bundle"):
        raise Arret(6, "SHA-256 du bundle ≠ manifeste")

    tmp = Path(tempfile.mkdtemp(prefix="restauration-bridge-"))
    try:
        _git(["init", "-q", str(tmp)], tmp)
        _git(["-c", "user.email=t@t", "-c", "user.name=t",
              "fetch", "-q", str(bundle), f"{REF_LOCALE}:refs/heads/restauree"], tmp)
        _git(["checkout", "-q", "restauree"], tmp)
        arbre = _git(["rev-parse", "HEAD^{tree}"], tmp)
        noms = [x for x in _git(["ls-tree", "-r", "--name-only", "HEAD"], tmp).splitlines() if x]
        if arbre != man["arbre"] or len(noms) != man["fichiers"]:
            raise Arret(6, f"restauration incohérente : arbre {arbre[:12]} ≠ {str(man['arbre'])[:12]} "
                           f"ou {len(noms)} fichiers ≠ {man['fichiers']}")
        print(f"✓ restauration vérifiée ({len(noms)} fichiers, arbre {arbre[:12]})")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
