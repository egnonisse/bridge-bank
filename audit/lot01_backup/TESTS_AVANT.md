# LOT 01 — TESTS AVANT (état des preuves avant toute implémentation)

## A. Baseline de la suite existante

```
python -m pytest -q   →   618 passed, 1 deselected in 30.77s
```
(log : `logs/tests_avant_baseline.txt`) — branche `lot01/backup-independant` (depuis main `788ae72`).

## B. Anomalies reproduites avant correction (preuves)

### A-01 — Le backup écrit sur la branche courante (l'incident du 20/12)
- Preuve historique : `git show 69b692e^:scripts/git_backup.py` → aucune vérification de branche ;
  `git add -A -- . :(exclude)audit` + `git commit` + `git push --no-verify` (refspec implicite = branche courante).
- Conséquence prouvée : `1f59ebb` (« backup automatique — 69 fichiers ») créé sur `codex/fiabilisation`
  le 20/12 10:07 alors que le dépôt y était laissé. `git branch -a --contains 1f59ebb` → codex seulement.
- **Statut** : masquée depuis le 22/12 par le garde-fou `branche != main → exit 1` (`69b692e`) ; mais le
  mécanisme reste **coupled à la branche** (il exige `main` et commite dessus) → conception LOT 01.

### A-02 — Le garde-fou actuel exige `main` (mauvais mécanisme)
- `scripts/git_backup.py` (main, au 22/12) : `if branche != "main": exit 1`.
- Conséquence : le dépôt laissé sur une branche de dev = **aucune sauvegarde** le dimanche 09h (report).
  C'est ce que prévoit le garde-fou ; ce n'est pas la cible (« indépendant de la branche de travail »).

### A-03 — Le bundle ne contient PAS les fichiers ignorés ni non suivis (sonde reproductible)
Dépôt jetable `scratch/lot01_probe/repo1` : `.gitignore` = `.env`, `.env` créé avec un faux secret,
`a.py` versionné → `git bundle create snap.bundle --all` → `git init` + `git fetch` du bundle +
`checkout restauree` :

| Restauré | Résultat |
|---|---|
| `a.py` | **OUI** |
| `.gitignore` | OUI |
| **`.env`** | **NON — le bundle ne contient pas les fichiers ignorés** |

Piège du fetch : `git fetch <bundle> refs/heads/master:refs/heads/master` échoue
(« refusing to fetch into branch checked out ») → il faut une ref **non** checkoutée
(`:refs/heads/restauree`) puis `git checkout restauree`. Forme testée.

### A-04 — Le dépôt réel : ce que le bundle `--all` existant ne couvre pas (vérifié)
`git status --porcelain --ignored` sur `main` : **83 entrées ignorées**, dont `.env` (1,0 Ko),
`.venv/` (68 Mo), `.pytest_cache/`, `.hermes-tmp.*/`, `logs/` ; 1 non suivi ; **0 `.env` dans l'arbre**.
→ une restauration depuis le bundle ne ramène ni `.env` ni `.venv` (**c'est voulu pour les secrets** ;
`.venv` = 68 Mo à réinstaller depuis `requirements.txt`).

### A-05 — Aucune procédure de restauration vérifiable n'existe
- Aujourd'hui aucun code ne restaure un snapshot (pas de `--verifier-restauration`).
- `git clone <bundle>` **ne marche pas** (constat PHASE3 M9) → forme `git init` + `fetch` obligatoire.

### A-06 — Pas de verrou : deux sauvegardes simultanées non empêchées
- Aucun fichier `.sauvegarde.lock` n'existe ; `git_backup.py` n'a aucun garde d'exécution.
- La démonstration complète (2 processus) est faite par les tests T16/T17 après implémentation.

### A-07 — Les 6 tests-clés de la conceptualisation (T1..T32) n'existent pas encore
- Aucun module `scripts/sauvegarde_etat.py`, aucun `tests/test_sauvegarde_etat.py` → les tests
  « après » échoueraient si lancés maintenant (ImportError) : c'est la situation attendue « avant ».

## C. Inventaire individuel des 69 fichiers (demande de rectification LEO §1)

`preuves/ledger_69_fichiers.csv` — 69 lignes : statut A/M, catégorie, fichier, présent sur main (29 oui / 40 non),
nombre de références externes (0 orphelin). Voir `RECTIFICATIONS-AUDIT.md` §2.
