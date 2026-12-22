# LOT 01 — ÉTAT INITIAL (relevé le 22/12/2026, avant toute modification)

## Git

| Élément | Valeur |
|---|---|
| Branche de travail du lot | **`lot01/backup-independant`** (créée depuis `main` `788ae72`) |
| `main` | `788ae72` == origin/main |
| `codex/fiabilisation` | `7b37934` == origin (non fusionnée) |
| Branches `codex/lot-a…d` | locales, non poussées |
| Worktree | propre (seul `audit/lot01_backup/` non suivi) |
| Hooks | `.githooks/pre-push` (core.hooksPath) |

## Livrables de l'audit disponibles

`audit/remediation_20261222/` : PHASE2 à PHASE9 + REGISTRE.md (commit `788ae72`).

## Mechanismes existants à ce jour

- `scripts/git_backup.py` — **garde-fou du 22/12** : refuse si branche ≠ main (exit 1), puis
  `git add -A -- . :(exclude)audit` + `git commit` + `git push --no-verify origin main`.
  **Ce n'est pas le mécanisme cible** (il exige `main` et pollue son historique).
- Wrapper cron : `C:\Users\LEO\AppData\Local\hermes\scripts\bridgebank_backup.py`
  → appelle `scripts/git_backup.py` avec le python `.venv`.
- Cron Hermes `c3a1b9de4df9` « BridgeBank backup git hebdo » — **EN PAUSE** depuis 22/12 15:31.
- Snapshot existant : `C:\Users\LEO\projects\bridge-bank-snapshots\bridge-bank-20261222-avant-remediation.bundle`
  (31,9 Mo, SHA-256 `38beff03…`) — **bundle `--all` : ne contient PAS les fichiers ignorés ni non suivis**.

## Ce que le bundle existant ne couvre pas (vérifié)

`git status --porcelain --ignored` :

| Élément | Ignoré ? | Taille |
|---|---|---:|
| `.env` | **oui** (`.gitignore:2`) | 1,0 Ko |
| `.venv/` | oui (`.gitignore:8`) | **68 Mo** |
| `.pytest_cache/`, `.hermes-tmp.*/`, `logs/` | oui | — |
| nb total d'entrées ignorées | **83** | — |
| fichiers non suivis | 1 (`audit/lot01_backup/`) | — |
| `.env` dans l'arbre Git | **0** | — |

→ **Une restauration depuis le bundle ne ramène ni `.env` ni `.venv`.** C'est une limite documentée
à écrire dans le rapport de lot (les secrets ne doivent **pas** être dans le bundle : exclusion voulue).

## Tests — baseline avant toute modification

```
python -m pytest -q   →  618 passed, 1 deselected in 30.77s
```
(log : `logs/tests_avant_baseline.txt`) — sur `lot01/backup-independant` ≈ main.

Effet de bord constaté : `data/regime_marche.json` est modifié par la suite de tests (recalcul) →
restauré avec `git checkout -- data/regime_marche.json`.

## Constats environnementaux

- Windows, bash MSYS (git-bash). Chemins natifs `C:/…` pour les binaires.
- `core.autocrlf = true` (normalise CRLF↔LF dans les objets Git).
- Interpréteur : `C:/Users/LEO/AppData/Local/hermes/hermes-agent/venv/Scripts/python`.
- `.gitignore` contient `logs/` → `audit/lot01_backup/logs/` sera **forcé** dans le commit du lot
  (`git add -f`), ou renommé — décision : `git add -f` (nom demandé par LEO).
