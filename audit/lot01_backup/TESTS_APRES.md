# LOT 01 — TESTS APRÈS (résultats réels, commandes exécutées)

## Résultats

| Commande | Résultat |
|---|---|
| `python -m pytest tests/test_sauvegarde_etat.py -q` | **33 passed in 204.92s** (log `logs/tests_apres_lot_32.txt`) |
| `python -m pytest -q` (suite complète) | **651 passed, 1 deselected in 493.82s** (log `logs/tests_apres_complet.txt`) |
| `python scripts/verifier_chemins.py --strict` | `TOTAL 0` partout — « Rien à signaler » |
| `python scripts/verifier_configuration.py` | « Configuration conforme » |
| `python scripts/auditer_constantes.py --comparer` | `OK — 239 valeurs effectives identiques au snapshot` |
| `python scripts/git_backup.py --verifier-destination` | `ref=refs/heads/sauvegarde/etat-travail` / `dossier=C:\Users\LEO\projects\bridge-bank-snapshots` / code 0 |

Avant (baseline) : `618 passed, 1 deselected in 30.77s` (log `logs/tests_avant_baseline.txt`).
Après : **618 + 33 = 651** — aucune régression, aucune exclusion ajoutée.

## Matrice : les 33 tests et ce qu'ils démontrent

| # | Ce qui est prouvé |
|---|---|
| T01 | dépôt propre → arbre == tree de HEAD ; branche et HEAD inchangés |
| T02 | fichier modifié non commité → arbre ≠ HEAD ; HEAD intact |
| T03 | branche de dev + fichier non suivi → capturé, branche et HEAD intacts |
| T04 | HEAD détaché → snapshot OK, toujours détaché, même SHA |
| T05 | HEAD détaché + copie sale → OK |
| T06 | changements indexés ET non indexés présents dans l'arbre |
| T07 | fichier supprimé → absent de l'arbre |
| T08 | fichier non suivi → capturé |
| T09 | `.env` ignoré → absent de l'arbre (sauvegarde réussie) |
| T10 | `git add -f .env` → **exit 5** (nom interdit) |
| T11 | `cert.pem` → **exit 5** |
| T12 | 2ᵉ passage sans changement → **silence total**, même snapshot, pas de nouveau bundle |
| T13 | modification entre 2 passages → nouveau snapshot, 2 bundles (chaînage) |
| T14 | ref distante divergente → **exit 3**, rien d'écrit |
| T15 | état mouvant → **exit 3** (double capture, `_un_arbre` faussé) |
| T16 | verrou récent → **exit 4**, verrou NON supprimé |
| T17 | verrou ancien → **exit 4**, verrou NON supprimé |
| T18 | `BRIDGE_SAUVEGARDE_REF=refs/heads/main` → **exit 1** |
| T19 | ref = branche courante (`sauvegarde/test`) → **exit 1** |
| T20 | dossier de sauvegarde dans le dépôt → **exit 1** |
| T21 | config vide / marqueur de gabarit → **exit 1** |
| T22 | dépôt vide (aucun commit) → **exit 1** |
| T23 | analyse statique du cœur : aucun `commit`/`checkout`/`switch`/`reset`/`stash`/`clean`, pas de `--force`, `add` seulement via `GIT_INDEX_FILE`, refspec `{snap}:{ref}` |
| T24 | bundle : `git bundle verify` rc=0, SHA-256 fichier == `.sha256` == manifeste |
| T25 | `--verifier-restauration` → ✓ (arbre restauré == arbre du manifeste) |
| T26 | crash après push avant manifeste → relance OK, même arbre, aucune perte |
| T27 | noms avec espaces et accents (« données été.py ») capturés |
| T28 | 3 passages dans la même seconde → 3 bundles distincts (aucun écrasement) |
| T29 | fichiers ignorés (`data/x.pkl`, `.hermes-tmp.zz/`) absents de l'arbre |
| T30 | `core.autocrlf=true` → arbre stable entre deux captures |
| T31 | wrapper cron : relaye sans traceback (`sys.exit(_resultat.returncode)`, plus de `check=True`) |
| T32 | `tests/test_wrappers_cron.py` existe (suite existante) |
| T33 | rétention : après 10 passages, 8 bundles + 8 `.sha256` (N = RETENTION) |

## Statut des anomalies (voir `REGISTRE_ANOMALIES.csv` / `TESTS_AVANT.md`)

| # | Avant | Après |
|---|---|---|
| A-01 | backup écrit sur la branche courante | **supprimé** : snapshot sans commit sur branche (T1-T5) |
| A-02 | garde-fou exige `main` | **supprimé** : la branche n'est plus une contrainte (T3/T4/T5) |
| A-03 | bundle ne contient pas .env | **documenté** (voulu) — ignorés absents (T09/T29) |
| A-05 | aucune procédure de restauration | **`--verifier-restauration`** (T25) |
| A-06 | aucun verrou | **verrou O_CREAT|O_EXCL** (T16/T17) |
| A-07 | 32 tests absent | **33 tests verts** |
