# LOT 01 — RAPPORT DE VALIDATION (backup indépendant et restauration)

**Date** : 22/12/2026 · **Branche isolée** : `lot01/backup-independant` (créée depuis `main` `788ae72`)
**Aucune fusion sur main. Aucun force-push. Aucun contournement de hook. Cron backup TOUJOURS EN PAUSE.**

## 1. Ce qui a été demandé (LEO §5) et où c'est prouvé

| Exigence | Preuve |
|---|---|
| pas de modif de la branche courante | T1, T3, T4, T5 (nom + SHA avant/après) — `TESTS_APRES.md` |
| pas de modif de l'index principal | capture par COPIE de `.git/index` dans un `GIT_INDEX_FILE` temporaire ; `add -A` uniquement avec `GIT_INDEX_FILE` (T23) |
| pas de contamination des branches de dev | T3 (branche `codex/dev` intacte, fichier non suivi capturé) |
| protection des secrets | T9 (`.env` ignoré absent), T10 (`git add -f .env` → exit 5), T11 (`*.pem` → exit 5) + **scan de contenu** (`git grep` : clés privées, sk-, ghp_, vck_, jeton Telegram) |
| fichiers non suivis / ignorés | T8 (non suivi capturé), T9/T29 (ignorés absents — voulu) |
| cohérence si modif pendant capture | **double capture** → égalité des SHA d'arbre exigée (T15) |
| concurrence entre 2 sauvegardes | verrou `O_CREAT|O_EXCL` (T16, T17) — **pas de test deux-processus réels** (R11) |
| interruptions | T12 (idempotence silencieuse), T26 (crash après push avant manifeste → aucune perte) |
| destination distante explicite | T18-T22 + refspec `{snap}:{ref}` (T23) |
| intégrité du bundle | T24 (`git bundle verify` rc=0 ; sha256 == `.sha256` == manifeste) |
| vérification SHA-256 | T24 |
| rétention des sauvegardes | T33 (N=8, bundles + `.sha256`) |
| restauration dans un environnement vierge | T25 (`git init` + `git fetch <bundle>` + `git checkout restauree` dans un dossier temporaire) |
| rapprochement des fichiers restaurés | T25 (arbre restauré == `manifeste["arbre"]`, nombre de fichiers == `manifeste["fichiers"]`) |
| le bundle ne couvre pas les ignorés | mesuré et documenté (TESTS_AVANT A-03/A-04) |
| 32 tests annoncés exécutés | **33 tests** exécutés (32 + T33 rétention) — 33 passed |

## 2. Commandes RÉELLEMENT exécutées (et leurs résultats)

```
git checkout -b lot01/backup-independant          # depuis main 788ae72
python -m pytest -q                                 → 618 passed, 1 deselected in 30.77s   (baseline)
python -m pytest tests/test_sauvegarde_etat.py -q  → 33 passed in 204.92s
python -m pytest -q                                 → 651 passed, 1 deselected in 493.82s
python scripts/verifier_chemins.py --strict         → TOTAL 0 partout — « Rien à signaler »
python scripts/verifier_configuration.py            → « Configuration conforme »
python scripts/auditer_constantes.py --comparer     → OK — 239 valeurs effectives identiques au snapshot
python scripts/git_backup.py --verifier-destination → ref=refs/heads/sauvegarde/etat-travail ; code 0
```
*(les 3 filets et le CLI ont été lancés dans le dépôt réel ; le CLI en `--verifier-destination`
n'écrit rien.)*

## 3. Fichiers modifiés (branche `lot01/backup-independant`, non fusionnée)

| Fichier | Nature |
|---|---|
| `scripts/sauvegarde_etat.py` | **NOUVEAU** — cœur : `valider_destination`, `empreinte_statut`, `_un_arbre`, `capturer` (double capture), `controler_secrets` (noms + contenu), `lire_manifeste`, `ecrire_atomique`, `sha256_fichier`, `ls_remote`, `sauvegarder`, `verifier_restauration`, `Arret(code, message)` |
| `scripts/git_backup.py` | **RÉÉCRIT** — CLI mince (`--verifier-destination`, `--verifier-restauration`, `--forcer-verrou`) ; l'ancien `git add -A; commit; push` a disparu |
| `scripts/cron/bridgebank_backup.py` | modifié HORS bloc commun : relaye stdout/stderr en message court, `sys.exit(code)` — plus de `check=True` (traceback) |
| `tests/test_sauvegarde_etat.py` | **NOUVEAU** — T1..T33 |
| `audit/lot01_backup/*` | 11 livrables + logs + preuves |

## 4. Anomalies corrigées

A-01 (backup sur branche courante) · A-02 (garde-fou exige main) · A-05 (aucune restauration) ·
A-06 (aucun verrou) · A-07 (tests absents). **A-03/A-04 (bundle sans ignorés) : documenté, voulu.**

## 5. Contre-expertise (2 modèles distincts)

- **Modèle A (DeepSeek, sous-agent)** → `CONTRE_EXPERTISE_MODELE_A.md` : 4 bloquants, 5 majeurs.
  - B2 (garde état-mouvant aveugle) → **corrigé** (double capture)
  - M4 (`os.replace` Windows) → **corrigé** (3 essais)
  - B1 (ref du bundle) → **sans objet** : l'implémentation lit `refs/sauvegarde/etat-travail`
    (`REF_LOCALE`), la même que celle du bundle — T25 passe
  - B4 (`update-ref` écrit une ref locale) → **accepté et documenté** (aucune BRANCHE touchée)
  - B3 (`--no-verify`) → **tranché** : pas de `--no-verify` (règle LEO §7) → conséquence en R2
- **Modèle B (Google Gemini, API)** → `CONTRE_EXPERTISE_MODELE_B.md` : scan de contenu → **ajouté** ;
  verrou d'index Windows → **ajouté** (3 essais) ; CRLF → T30.
- **Revue du diff par Gemini (modèle ≠ auteur)** → `DIFF_REVIEW.md` : **a trouvé un bug bloquant réel**
  (`forcrer_verrou` → `TypeError` sur l'appel CLI par défaut) → **corrigé**, CLI re-testé code 0 ;
  `_hg_now` renommé `_iso_now` ; retry `os.replace` ajouté.

## 6. Éléments NON vérifiés (à dire)

- **Pas de test « deux processus en même temps »** (R11) — la course du verrou est supposée.
- **Restauration depuis le distant non testée** (R10) — seule la restauration depuis le bundle l'est.
- **Pas de test sur le dépôt réel** : le LOT 01 n'a jamais lancé de vraie sauvegarde sur le dépôt
  Bridge Bank (seulement `--verifier-destination`, sans écriture). La première sauvegarde réelle
  reste à faire **après** validation de LEO.
- Les risques R1..R12 sont dans `RISQUES_RESIDUELS.md`.

## 7. Ce qui manque avant de réactiver le cron (ne PAS le réactiver sans LEO)

1. Validation du présent rapport par LEO.
2. Un premier passage RÉEL de `python scripts/git_backup.py` sur le dépôt (crée la ref
   `refs/heads/sauvegarde/etat-travail` sur origin + le premier bundle dans
   `C:\Users\LEO\projects\bridge-bank-snapshots`) puis `--verifier-restauration`.
3. `python scripts/cron/installer.py` (régénère la copie installée du wrapper modifié).
4. Alors seulement : `cronjob_manage action=resume job_id=c3a1b9de4df9`.

**Décision attendue de LEO** : valider le LOT 01 (ou demander des corrections) avant toute fusion
sur `main`, et autoriser (ou non) le premier passage réel ci-dessus.
