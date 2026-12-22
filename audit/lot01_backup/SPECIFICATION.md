# LOT 01 — SPÉCIFICATION : backup indépendant et restauration

Source : `audit/remediation_20261222/PHASE3-BACKUP-CONCEPTION.md` (conception) + exigences LEO §5.

## 1. Objectif

Remplacer `scripts/git_backup.py` (qui commite sur la branche courante, ou refuse hors `main`) par un
**snapshot immuable, indépendant de la branche de travail**, poussé vers une ref dédiée, doublé d'un
bundle vérifiable, avec restauration démontrée.

## 2. Conception retenue (Option 4 + 3 du PHASE3)

```
scripts/git_backup.py         → CLI mince (appelle le cœur, mappe les codes de sortie)
scripts/sauvegarde_etat.py    → cœur importable et testable
tests/test_sauvegarde_etat.py → matrice T1..T32
```

Étapes du cœur (`sauvegarde_etat.py`) :

| # | Étape | Détail |
|---|---|---|
| 0 | Verrou + validation destination | `.sauvegarde.lock` en `O_CREAT\|O_EXCL` ; validation ref/dossier/remote |
| 1 | Capture **sans ref** | `GIT_INDEX_FILE=<tmp>` → `git read-tree HEAD` → `git add -A` → `git write-tree` → `git commit-tree <arbre> -p HEAD -m "…"` |
| 2 | Contrôle secrets | `git ls-tree -r -z --name-only <arbre>` → motifs interdits → exit 5 |
| 3 | Idempotence | si `arbre == manifeste["arbre"]` **et** `ls-remote(REF) == manifeste["snapshot"]` → rien, silence |
| 4 | Push | `git push origin <sha>:<REF>` — **jamais** `HEAD`, jamais la branche courante |
| 5 | Bundle | `git bundle create <.bundle> <REF>` + `.sha256` voisin (+ `git bundle verify`) |
| 6 | Manifeste | JSON atomique (`os.replace`) : `snapshot`, `arbre`, `parents`, `fichiers`, `octets`, `sha256_bundle` |
| 7 | `--verifier-restauration` | `git init` + `git fetch <bundle> <REF>:refs/heads/restauree` + `git checkout restauree` → comparer l'arbre |

### Paramètres (surchargeables par variables d'environnement)

| Variable | Défaut |
|---|---|
| `BRIDGE_SAUVEGARDE_REF` | `refs/heads/sauvegarde/etat-travail` |
| `BRIDGE_SAUVEGARDE_DOSSIER` | `C:\Users\LEO\projects\bridge-bank-snapshots` |

### Codes de sortie (arrêts explicites)

| Code | Sens |
|---:|---|
| 0 | OK (y compris « rien à faire » silencieux) |
| 1 | destination invalide (ref hors `refs/heads/sauvegarde/`, ref = main/master/branche courante, dossier dans le dépôt, gabarit, remote absent, dépôt vide) |
| 3 | état mouvant pendant la capture, ou ref distante divergente (pas de `--force`) |
| 4 | verrou présent (jamais supprimé en silence ; `--forcer-verrou` pour forcer sciemment) |
| 5 | fichier interdit dans l'arbre (secret) — nommé, aucun push, aucun bundle |
| 6 | restauration incohérente (arbre restauré ≠ manifeste) |

## 3. Invariants (à vérifier par tests)

- **M1** — la branche courante n'est jamais modifiée (nom, SHA de tête) ; **M2** l'index réel
  (`.git/index`) n'est jamais touché (mtime/bytes identiques) ; **M3** HEAD n'est jamais modifié ;
  **M4** aucune branche de développement n'est contaminée ; **M5** aucune commande destructrice
  (`git commit`, `git add` sans `GIT_INDEX_FILE`, `checkout`, `switch`, `reset`, `stash`, `clean`)
  dans le source.
- Le refspec de push est **toujours** `{sha}:{REF}` (analyse statique du source — T23).
- `interdits` : `.env`, `.env.*` (sauf `.env.example`), `*.pem`, `*.key`, `*.p12`, `*.pfx`,
  `id_rsa*`, `id_ed25519*`, `credentials*`, `*token*`, `*secret*`. `.env` doit être **absent** de l'arbre.
- Le manifeste ne contient **aucun contenu de fichier**.
- Écritures atomiques : `.tmp` → `os.replace`. Ordre : push → bundle → sha256 → manifeste.
- Verrou libéré en `finally`.

## 4. Les 14 vérifications exigées par LEO (§5) et comment elles sont couvertes

| Exigence LEO | Test / preuve |
|---|---|
| pas de modif de la branche courante | T1, T3, T4, T5 (nom+SHA avant/après) |
| pas de modif de l'index principal | T23 + empreinte `.git/index` avant/après |
| pas de contamination branches de dev | T3 (branche `codex/lot-a` inchangée) |
| protection des secrets | T9 (`.env` ignoré absent), T10 (`git add -f .env` → exit 5), T11 (`*.pem` → exit 5) |
| fichiers non suivis / ignorés | T8 (non suivi capturé), T9 (ignoré non capturé, voulu) |
| cohérence si modif pendant capture | T15 (empreinte `git status --porcelain=v1 -z` avant/après) |
| concurrence entre 2 sauvegardes | T16, T17 (verrou < 2 h → exit 4 ; > 2 h → exit 4, pas de suppression muette) |
| interruptions | T12/T13 (idempotence/2e passage), manifeste en dernier, `.tmp` orphelins nettoyés |
| destination distante explicite | T18, T19, T20, T21, T22 + T23 (refspec `{sha}:{REF}`) |
| intégrité du bundle | T24 (`git bundle verify` + sha256 fichier == .sha256) |
| vérification SHA-256 | T24 + T25 |
| rétention des sauvegardes | T26 (retient N=8 bundles, supprime les plus vieux) |
| restauration dans un environnement vierge | T27/T28 (`--verifier-restauration` : git init + fetch bundle + checkout, comparaison arbre) |
| rapprochement des fichiers restaurés | T28 (nombre de fichiers + SHA d'arbre == manifeste) |

## 5. Ce qui n'est PAS dans le lot

- **Aucune migration vers un stockage privé** (LOT 07) — pas de transfert de données.
- Pas de réactivation du cron (voir §6 conditions).
- Pas de changement de règle métier.

## 6. Conditions avant réactivation du cron

1. `pytest -q` vert (suite complète) ; 2. les 32 tests du lot verts ; 3. `--verifier-restauration`
réussi ; 4. rapport de lot relu et validé par LEO ; 5. la pause du cron ne sera levée que sur son OK.
