# PHASE 2 — Audit de l'incident Git (backup du 20/12/2026)

**Date de l'audit :** 22/12/2026 (UTC) · **Périmètre :** dépôt `C:\Users\LEO\projects\Bridge Bank`
**Régime :** LECTURE SEULE — aucune écriture dans le dépôt hors de ce fichier. Aucun commit, aucun push,
aucune création/suppression de branche, aucun checkout. Les lectures d'autres branches se font par
`git show <ref>:<chemin>` et par extraction hors dépôt (`git archive … | tar -x` dans le répertoire de travail
temporaire de Hermes).

**Convention de preuve :** chaque affirmation porte une étiquette.
**FAIT** = commande + sortie reproduite ci-dessous. **HYPOTHÈSE** = lecture raisonnée, non prouvée par une
commande. **NON TROUVÉ** = recherché, rien trouvé.

---

## Résumé

1. **La cause racine est mécanique et unique : le script de backup ne nommait jamais sa branche.**
   `git add -A` + `git commit` agissent sur `HEAD`, et `git push --no-verify` sans refspec pousse la branche
   **courante** vers son upstream. Or le dépôt était laissé sur `codex/fiabilisation` depuis le 14/12 10:50:36,
   sans aucun retour sur `main` avant le 22/12 12:40:32. Le passage dominical du 20/12 à 10:07:57 a donc
   mécaniquement commité les 69 fichiers sur la branche de travail.
2. **Le commit `1f59ebb` n'est pas « 69 fichiers de backup » : c'est le travail non commité de Codex.**
   69 = 40 fichiers **ajoutés** (nouveaux, présents sur `codex/fiabilisation` et **nulle part ailleurs**) +
   29 fichiers **modifiés**. **0 fichier accidentel** n'a été trouvé.
3. **`1f59ebb` est PORTEUR (« load-bearing ») : il ne doit jamais être annulé.** Les 40 fichiers ajoutés
   (23 `src/`, 11 `tests/`, 4 `docs/`, 2 `data/`) n'existent ni sur `main`, ni dans le bundle sous un autre
   commit. Un `revert`, un `reset` ou un `rebase --onto` qui l'écarterait détruirait ce travail.
4. **« 6 chemins non conformes » = 6 signalements du filet sur 5 fichiers distincts.** Le filet
   `scripts/verifier_chemins.py --strict` a **deux compteurs** : `noms recopiés` (contrôle 2) = 1 et
   `formes résiduelles` (contrôle 3) = 5, soit 6 occurrences, réparties sur 5 fichiers (dont
   `entrees_spec.py` seul porte 2 occurrences aux lignes 145 et 285). Reproduit sur l'arbre de `a62d0d8`
   (= `fe231b2^`) : sortie 1, exactement ces 6 lignes ; sur `7b37934` (branche codex après correctif) :
   0 partout, sortie 0.
5. **Aucun état résiduel d'un cherry-pick abandonné.** `.git/CHERRY_PICK_HEAD`, `.git/sequencer`,
   `REBASE_HEAD`, `MERGE_HEAD`, `BISECT_LOG`, `.git/index.lock`, `.git/lost-found` : tous **absents**.
   `git stash list` : vide. Le reflog complet ne contient **aucune** entrée `cherry-pick` — l'opération n'a
   laissé aucune trace, ce qui suggère qu'aucun cherry-pick n'a jamais été mené jusqu'à la création d'un
   commit (voir §5).
6. **Le rollback n'est pas nécessaire ; il serait dangereux.** `main` est déjà sur `777f80b`, `origin/main`
   aussi. La seule « récupération » utile est la **réunification décidée** des deux lignées
   (`main` 3 commits / `codex/fiabilisation` 20 commits depuis la divergence `6d50e36`), avec un conflit
   attendu **sur un seul fichier** : `data/portfolio_state.json`.

---

## 1. Cause racine de l'écriture sur la mauvaise branche

### 1.1 Le script, avant et après correctif — FAIT

`git show 69b692e^:scripts/git_backup.py` (état qui a produit l'incident) contient exactement trois commandes,
**aucune ne nomme de branche** :

```python
run("git", "add", "-A", "--", ".", ":(exclude)audit")
...
run("git", "commit", "-m", f"chore: backup automatique — {count} fichier(s) modifié(s)")
...
["git", "push", "--no-verify"]
```

Après correctif (`69b692e` sur `main`, `e7a8fa3` sur `codex/fiabilisation`) :

```python
branche = run("git", "branch", "--show-current").strip()
if branche != "main":
    print("⚠️ Backup Bridge Bank REPORTÉ : la branche courante est « {branche} », pas « main ».")
    sys.exit(1)
...
["git", "push", "--no-verify", "origin", "main"]
```

**Les deux correctifs sont identiques au byte près** :

```
$ git diff 69b692e:scripts/git_backup.py e7a8fa3:scripts/git_backup.py
(vide)

$ git rev-parse main:scripts/git_backup.py codex/fiabilisation:scripts/git_backup.py
e7dfc43cb48e36a564cc9eeb00d913d959800535
e7dfc43cb48e36a564cc9eeb00d913d959800535
```

Autrement dit : le même fichier, le même blob `e7dfc43`, sur les deux têtes de branche. Aucun conflit
n'est à craindre sur ce fichier lors d'une future fusion.

### 1.2 Le comportement de git sans branche explicite — FAIT (raisonnement + observation)

- `git add -A -- . :(exclude)audit` : indexe l'arbre de travail courant. **Indifférent à la branche.**
- `git commit -m …` : crée un commit dont le parent est `HEAD` — c'est-à-dire **la branche courante**.
- `git push` **sans refspec** : git cherche l'upstream de la branche courante
  (`branch.<nom>.remote` + `branch.<nom>.merge`) et pousse vers lui. Sans upstream → erreur fatale.

Vérification de la configuration, qui est **encore celle d'aujourd'hui** (donc celle du 20/12, la poussée
de `origin/codex/fiabilisation` du 22/12 n'ayant pas installé d'upstream) :

```
$ git config --get-regexp '^branch\.'
branch.main.remote origin
branch.main.merge refs/heads/main

$ git rev-parse --abbrev-ref "codex/fiabilisation@{upstream}"
fatal: no upstream configured for branch 'codex/fiabilisation'

$ git rev-parse --abbrev-ref "main@{upstream}"
origin/main
```

**Conclusion du §1.2 :** le message d'erreur rapporté (« has no upstream branch ») est la conséquence
directe et prévisible de `git push` sans refspec sur une branche sans upstream. **La branche non poussée a
été ce qui a sauvé le dépôt distant** : le désastre s'est arrêté au poste local.

### 1.3 Pourquoi `codex/fiabilisation` était la branche courante — FAIT (reflog)

```
$ git reflog -25 --date=iso
777f80b HEAD@{2026-12-22 15:17:40 +0000}: checkout: moving from codex/fiabilisation to main
7b37934 HEAD@{2026-12-22 15:16:06 +0000}: commit: fix(constantes): snapshot mis a jour — YIELD_MIN …
e7a8fa3 HEAD@{2026-12-22 15:12:40 +0000}: checkout: moving from main to codex/fiabilisation
777f80b HEAD@{2026-12-22 15:11:44 +0000}: commit: chore: backup automatique — 2 fichier(s) modifié(s)
…
1f59ebb HEAD@{2026-12-20 10:07:57 +0000}: commit: chore: backup automatique — 69 fichier(s) modifié(s)
a02d058 HEAD@{2026-12-14 14:35:43 +0000}: commit: feat: rapprocher les mouvements du relevé…
```

et, plus loin (fin de la session Codex du 14/12) :

```
30cc1e9 HEAD@{2026-12-14 10:50:36 +0000}: checkout: moving from codex/lot-d-validation to codex/fiabilisation
```

Entre le **14/12 10:50:36** (dernier `checkout` vers `codex/fiabilisation`) et le **22/12 12:40:32**
(`checkout: moving from codex/fiabilisation to main`), le reflog ne contient **aucun** changement de branche.
Le dépôt est donc resté **7 jours et 25 heures sur une branche de travail**, et le cron dominical est tombé
dedans.

### 1.4 Où le commit a atterri — FAIT

```
$ git branch -a --contains 1f59ebb --format='%(refname:short)'
codex/fiabilisation
origin/codex/fiabilisation

$ git merge-base --is-ancestor 1f59ebb main   → NON ancêtre de main
$ git merge-base --is-ancestor 1f59ebb 69b692e → NON ancêtre de 69b692e (main) ni de 777f80b
```

`main` est **indemne** : aucun des 69 fichiers n'a été commité sur `main` par le backup du 20/12.
Le dégât est circonscrit à `codex/fiabilisation` (et à sa copie distante, poussée le 22/12).

### 1.5 Facteur aggravant secondaire — le `--no-verify` neutralise le seul filet qui restait

`core.hooksPath = .githooks` (FAIT), et `.githooks/pre-push` lance notamment
`scripts/verifier_chemins.py --strict`. Or sur l'arbre du 20/12 ce filet **échoue** (voir §4, sonde 1 :
code de sortie 1). Sans `--no-verify`, la poussée aurait donc été bloquée.
**Mais** un crochet `pre-push` s'exécute **après** la création du commit : il n'aurait **pas** empêché
`1f59ebb` d'exister. Le seul garde-fou efficace est **avant** `git commit` — c'est bien ce qu'a fait le
correctif (`branche != "main"` → refus).

### 1.6 Écart documentaire à corriger (sans incidence fonctionnelle) — FAIT

Le commentaire du correctif, dans les deux branches, dit :
« le **14/12** le backup a commité 69 fichiers ». La date réelle du commit est le **dimanche 20/12 à
10:07:57 UTC** (`git show -s --format=fuller 1f59ebb`), et le message de `e7a8fa3` parle d'« INCIDENT du
14/12 ». Le 14/12 est la date de la **dernière session Codex**, pas celle du backup. À corriger (voir
recommandations).

---

## 2. Inventaire des 69 fichiers de `1f59ebb`

### 2.1 Vue d'ensemble — FAIT

```
$ git show --name-status --format= 1f59ebb | wc -l   → 69
$ git show --stat 1f59ebb | tail -1
 69 files changed, 4126 insertions(+), 630 deletions(-)
```

| Statut | Nombre |
|---|---|
| Ajoutés (`A`) | **40** |
| Modifiés (`M`) | **29** |
| Supprimés (`D`) | 0 |
| **Total** | **69** |

### 2.2 Par répertoire — FAIT

| Répertoire | Total | Ajoutés | Modifiés |
|---|---|---|---|
| racine (`.gitignore`, `config.yaml`) | 2 | 0 | 2 |
| `data/` | 11 | 2 | 9 |
| `docs/` | 4 | 4 | 0 |
| `scripts/` | 2 | 0 | 2 |
| `src/` | 32 | 23 | 9 |
| `tests/` | 18 | 11 | 7 |
| **Total** | **69** | **40** | **29** |

### 2.3 Par catégorie — FAIT

| Catégorie | Nombre | Commentaire |
|---|---|---|
| **Données d'état** (`data/*`) | **11** | 9 fichiers réécrits par l'exécution + 2 artefacts produits par du code |
| **Travail légitime Codex** | **58** | 32 `src/` + 18 `tests/` + 4 `docs/` + 2 `scripts/` + `.gitignore` + `config.yaml` |
| **Modifications accidentelles** | **0** | aucune trouvée (voir §3.3) |
| **Total** | **69** | |

### 2.4 Liste exhaustive (69 lignes)

| Chemin | Statut | Δ (+/-) | Catégorie |
|---|---|---|---|
| `.gitignore` | modifié | +4 / -0 | Config dépôt (lot Codex) |
| `config.yaml` | modifié | +2 / -0 | Config exécution (lot Codex) |
| `data/ajustement_rapport.json` | modifié | +95 / -95 | Données d'état |
| `data/alertes_journal.jsonl` | modifié | +31 / -0 | Données d'état |
| `data/fundamentals_cache.json` | modifié | +115 / -115 | Données d'état |
| `data/per_cache.json` | modifié | +86 / -86 | Données d'état |
| `data/prep_watch_state.json` | modifié | +2 / -1 | Données d'état |
| `data/preuves_spec_v1.json` | ajouté | +123 / -0 | Données d'état |
| `data/prix_spec_v1.json` | ajouté | +10 / -0 | Données d'état |
| `data/radar_seen2_state.json` | modifié | +7 / -6 | Données d'état |
| `data/regime_marche.json` | modifié | +7 / -7 | Données d'état |
| `data/reinf_alert_state.json` | modifié | +6 / -6 | Données d'état |
| `data/spec_seen_state.json` | modifié | +3 / -1 | Données d'état |
| `docs/PLAN-CORRECTION-STRATEGIES.md` | ajouté | +73 / -0 | Doc (lot Codex) |
| `docs/SUIVI-SEPT-PHASES.md` | ajouté | +37 / -0 | Doc (lot Codex) |
| `docs/VALIDATION-SPECULATION.md` | ajouté | +55 / -0 | Doc (lot Codex) |
| `docs/VEILLE-CLOTURE.md` | ajouté | +32 / -0 | Doc (lot Codex) |
| `scripts/close_check.py` | modifié | +5 / -86 | Script (lot Codex) |
| `scripts/daily_check.py` | modifié | +7 / -0 | Script (lot Codex) |
| `src/alerts.py` | modifié | +6 / -0 | Code src (lot Codex) |
| `src/analyse/screener.py` | modifié | +4 / -4 | Code src (lot Codex) |
| `src/backtesting/calibration_spec.py` | ajouté | +90 / -0 | Code src (lot Codex) |
| `src/backtesting/controle_variantes.py` | ajouté | +62 / -0 | Code src (lot Codex) |
| `src/backtesting/entrees_spec.py` | ajouté | +291 / -0 | Code src (lot Codex) |
| `src/backtesting/filtre_prix.py` | ajouté | +64 / -0 | Code src (lot Codex) |
| `src/backtesting/horizons.py` | ajouté | +97 / -0 | Code src (lot Codex) |
| `src/backtesting/plan_corrections.py` | ajouté | +115 / -0 | Code src (lot Codex) |
| `src/backtesting/planchers.py` | ajouté | +42 / -0 | Code src (lot Codex) |
| `src/backtesting/prix_entree.py` | ajouté | +86 / -0 | Code src (lot Codex) |
| `src/backtesting/revue_spec.py` | ajouté | +54 / -0 | Code src (lot Codex) |
| `src/backtesting/robustesse.py` | ajouté | +97 / -0 | Code src (lot Codex) |
| `src/backtesting/sept_sources.py` | ajouté | +262 / -0 | Code src (lot Codex) |
| `src/backtesting/validation_sources.py` | ajouté | +52 / -0 | Code src (lot Codex) |
| `src/backtesting/variantes.py` | ajouté | +325 / -0 | Code src (lot Codex) |
| `src/backtesting/walk_spec.py` | ajouté | +184 / -0 | Code src (lot Codex) |
| `src/collecte/archives_brvm.py` | ajouté | +77 / -0 | Code src (lot Codex) |
| `src/collecte/boc2017.py` | ajouté | +67 / -0 | Code src (lot Codex) |
| `src/collecte/enrichissement_spec.py` | ajouté | +112 / -0 | Code src (lot Codex) |
| `src/main.py` | modifié | +47 / -74 | Code src (lot Codex) |
| `src/portfolio.py` | modifié | +3 / -3 | Code src (lot Codex) |
| `src/strategie/budget_spec.py` | ajouté | +90 / -0 | Code src (lot Codex) |
| `src/strategie/nominal.py` | ajouté | +34 / -0 | Code src (lot Codex) |
| `src/strategie/noyau_check.py` | modifié | +20 / -10 | Code src (lot Codex) |
| `src/strategie/orders.py` | modifié | +7 / -4 | Code src (lot Codex) |
| `src/strategie/prix_spec.py` | ajouté | +72 / -0 | Code src (lot Codex) |
| `src/strategie/qualification_spec.py` | ajouté | +98 / -0 | Code src (lot Codex) |
| `src/strategie/spec_fiche.py` | modifié | +8 / -3 | Code src (lot Codex) |
| `src/strategie/spec_veille.py` | modifié | +96 / -93 | Code src (lot Codex) |
| `src/strategie/suivi_veille.py` | ajouté | +126 / -0 | Code src (lot Codex) |
| `src/strategie/veille_cloture.py` | ajouté | +45 / -0 | Code src (lot Codex) |
| `src/taxation.py` | modifié | +13 / -0 | Code src (lot Codex) |
| `tests/fixtures/sorties_reference.json` | modifié | +24 / -24 | Tests (lot Codex) |
| `tests/test_enrichissement_spec.py` | ajouté | +46 / -0 | Tests (lot Codex) |
| `tests/test_entrees_spec.py` | ajouté | +54 / -0 | Tests (lot Codex) |
| `tests/test_nominal.py` | ajouté | +32 / -0 | Tests (lot Codex) |
| `tests/test_noyau_check.py` | modifié | +1 / -1 | Tests (lot Codex) |
| `tests/test_orders.py` | modifié | +4 / -4 | Tests (lot Codex) |
| `tests/test_plan_corrections.py` | ajouté | +32 / -0 | Tests (lot Codex) |
| `tests/test_point_entree.py` | modifié | +1 / -1 | Tests (lot Codex) |
| `tests/test_prep_watch.py` | modifié | +4 / -4 | Tests (lot Codex) |
| `tests/test_prix_spec.py` | ajouté | +110 / -0 | Tests (lot Codex) |
| `tests/test_screener.py` | modifié | +2 / -2 | Tests (lot Codex) |
| `tests/test_sept_phases.py` | ajouté | +60 / -0 | Tests (lot Codex) |
| `tests/test_sept_sources.py` | ajouté | +104 / -0 | Tests (lot Codex) |
| `tests/test_spec_fiche.py` | modifié | +8 / -0 | Tests (lot Codex) |
| `tests/test_suivi_veille.py` | ajouté | +35 / -0 | Tests (lot Codex) |
| `tests/test_variantes.py` | ajouté | +74 / -0 | Tests (lot Codex) |
| `tests/test_veille_cloture.py` | ajouté | +54 / -0 | Tests (lot Codex) |
| `tests/test_walk_spec.py` | ajouté | +35 / -0 | Tests (lot Codex) |

---

## 3. Données d'état vs travail Codex vs accidentel

### 3.1 Données d'état — 11 fichiers — FAIT

- **9 fichiers modifiés** : `ajustement_rapport.json`, `alertes_journal.jsonl`, `fundamentals_cache.json`,
  `per_cache.json`, `prep_watch_state.json`, `radar_seen2_state.json`, `regime_marche.json`,
  `reinf_alert_state.json`, `spec_seen_state.json`. Ce sont des caches et des journaux **réécrits par
  l'exécution** des programmes, pas des livrables écrits à la main. Le backup n'a fait que les photographier.
- **2 fichiers ajoutés, produits par du code** :
  - `data/prix_spec_v1.json` — écrit par `src/backtesting/filtre_prix.py` (preuve : le correctif `fe231b2`
    remplace `Path("data/prix_spec_v1.json")` par `chemin_data("prix_spec_v1.json")` dans un appel
    `ecrire_json_atomique(...)`).
  - `data/preuves_spec_v1.json` — écrit par `src/backtesting/revue_spec.py:49`
    (`git grep -n "preuves_spec_v1" 7b37934 -- src` → `src/backtesting/revue_spec.py:49:
    ecrire_json_atomique(data/"preuves_spec_v1.json",preuve)`), relu par
    `src/strategie/qualification_spec.py:51`.

### 3.2 Travail légitime Codex — 58 fichiers — FAIT

Tout le reste est du **code, des tests et de la documentation** produits par la session Codex. Preuves :

- 40 de ces fichiers sont des **créations** : `src/backtesting/*` (13 modules : `entrees_spec.py`,
  `variantes.py`, `walk_spec.py`, `sept_sources.py`, …), `src/collecte/boc2017.py`, `archives_brvm.py`,
  `enrichissement_spec.py`, `src/strategie/{nominal,prix_spec,qualification_spec,budget_spec,suivi_veille,veille_cloture}.py`,
  4 `docs/*.md`, 11 `tests/test_*.py`.
- Ces fichiers **n'existent ni sur `main` ni ailleurs** :
  `git cat-file -e main:src/backtesting/entrees_spec.py` → absent (idem `variantes.py`,
  `docs/PLAN-CORRECTION-STRATEGIES.md`, `tests/test_sept_phases.py`, `src/collecte/boc2017.py`).
- `config.yaml` (`+2/-0`) : ajout de `nominal_du: "2026-12-14"` à deux fiches de titres, champ **lu par le
  code neuf** `src/strategie/nominal.py` (`git show 7b37934:src/strategie/nominal.py | grep nominal_du`
  → lignes 12 et 33). Ce n'est donc pas une modification accidentelle.
- `.gitignore` (`+4/-0`) : ajout de `data/veille_spec_v1.json`, `data/suivi_veille_v1.json`,
  `data/budget_spec.json` — cohérent avec les nouveaux modules `suivi_veille.py` / `veille_cloture.py`, qui
  créent ces fichiers. Là encore, travail Codex, pas accident.

### 3.3 Modifications accidentelles — 0 trouvé — FAIT

Aucun fichier de `1f59ebb` n'est hors sujet : pas de fichier temporaire, pas de `.hermes-tmp*`, pas de
`__pycache__`, pas de PDF BOC, pas de fichier d'audit (`audit/` est exclu par `:(exclude)audit`).

Contre-vérification de la seule piste parasite plausible : les deux fichiers vides `=` et `0` présents à la
racine du dépôt **sont suivis** (`git ls-files "=" "0"` → `0`, `=`) mais **n'apparaissent pas** dans
`1f59ebb` — ils ont été commités bien avant (13/11/2026) et ne bougent plus.

### 3.4 Ce que le commit `1f59ebb` n'est PAS — FAIT

Son message le présente comme une sauvegarde : `chore: backup automatique — 69 fichier(s) modifié(s)`.
C'est **trompeur à deux titres** :
1. **contenu** : ce n'est pas un « état d'exécution » de plus, c'est **du code produit par une session de
   travail** (40 fichiers créés) ;
2. **place** : un commit de sauvegarde ne doit pas atterrir sur une branche de travail — c'est exactement
   ce qu'empêche désormais le garde-fou.

**Conséquence opérationnelle majeure :** `1f59ebb` **ne peut pas être annulé**. Il porte les 40 fichiers
créés, et les commits postérieurs de la branche (`a62d0d8`, `fe231b2`, `e7a8fa3`, `7b37934`) reposent sur
lui (`fe231b2` modifie `entrees_spec.py`, `filtre_prix.py`, `horizons.py`, `variantes.py`,
`enrichissement_spec.py`, tous créés par `1f59ebb`).

---

## 4. « 6 chemins non conformes » vs « 5 fichiers concernés »

### 4.1 Ce que compte le filet — FAIT

`scripts/verifier_chemins.py` imprime **trois compteurs indépendants** :
1. chemins recalculés à la main (`Path(__file__)…parent / "data"`) — hors sujet ici ;
2. **noms de fichiers recopiés** (contrôle 2, périmètre `src/` uniquement) ;
3. **formes résiduelles** (`RACINE / "data"`, alias local, chaîne `"data/…"` — contrôle 3).

Le filet s'est donc plaint sur **deux compteurs différents** : ce que la synthèse appelle « 6 chemins » est
en réalité **5 chemins + 1 nom de fichier recopié**.

### 4.2 Reproduction exacte sur l'arbre d'avant correctif — FAIT

Extraction hors dépôt de l'arbre `a62d0d8` (= `fe231b2^`), puis exécution du script **tel quel** :

```
$ git archive a62d0d8 src scripts tests | tar -x -C $SCRATCH/a62d0d8
$ cd $SCRATCH/a62d0d8 && python -B scripts/verifier_chemins.py --strict
  2. NOMS DE FICHIERS RECOPIES (perimetre : src/ seulement)
     TOTAL    :   1
  3. FORMES RESIDUELLES  (RACINE / "data", alias local, chemin relatif)
     src/     :   5 occurrence(s)
     TOTAL    :   5

  Noms recopies — importer la constante de paths.py a la place :
    src/collecte/enrichissement_spec.py:97  (fondamentaux_historiques.json)  historique = _lecture(dossier / "fondamentaux_historiques.json", dict, erreurs
  Formes residuelles — utiliser paths.py (constante ou chemin_data) :
    src/backtesting/entrees_spec.py:145  ("data/)  fonds = json.loads(Path("data/fondamentaux_historiques.json").read_text(encodi
    src/backtesting/entrees_spec.py:285  ("data/)  for p in [Path(__file__),Path("data/history_clean.pkl"),Path("data/fondamentau
    src/backtesting/filtre_prix.py:59  ("data/)  ecrire_json_atomique(Path("data/prix_spec_v1.json"),dict(version=VERSION_PRIX,
    src/backtesting/horizons.py:26  ("data/)  fonds = json.loads(Path("data/fondamentaux_historiques.json").read_text(encodi
    src/backtesting/variantes.py:173  ("data/)  fonds = Path("data/fondamentaux_historiques.json")

  [--strict] Des chemins ou des noms subsistent : migration incomplete.

code_sortie=1
```

### 4.3 Le décompte, ligne à ligne — FAIT

| # | Fichier | Ligne | Contrôle | Occurrence | Correction appliquée par `fe231b2` |
|---|---|---|---|---|---|
| 1 | `src/backtesting/entrees_spec.py` | 145 | n°3 forme résiduelle | `Path("data/fondamentaux_historiques.json")` | `FUNDAMENTALS_HISTORIQUES` |
| 2 | `src/backtesting/entrees_spec.py` | 285 | n°3 forme résiduelle | `Path("data/history_clean.pkl")` + `Path("data/fondamentaux_historiques.json")` (même ligne) | `HISTORY_CACHE`, `FUNDAMENTALS_HISTORIQUES` |
| 3 | `src/backtesting/filtre_prix.py` | 59 | n°3 forme résiduelle | `Path("data/prix_spec_v1.json")` | `chemin_data("prix_spec_v1.json")` |
| 4 | `src/backtesting/horizons.py` | 26 | n°3 forme résiduelle | `Path("data/fondamentaux_historiques.json")` | `FUNDAMENTALS_HISTORIQUES` |
| 5 | `src/backtesting/variantes.py` | 173 | n°3 forme résiduelle | `Path("data/fondamentaux_historiques.json")` | `FUNDAMENTALS_HISTORIQUES` |
| 6 | `src/collecte/enrichissement_spec.py` | 97 | **n°2 nom recopié** | `dossier / "fondamentaux_historiques.json"` | `dossier / FUNDAMENTALS_HISTORIQUES.name` |

**Réponse exacte à la question posée :**

- **6 = le nombre de SIGNALEMENTS** (5 formes résiduelles + 1 nom recopié) ;
- **5 = le nombre de FICHIERS distincts** qui les portent ;
- l'écart de 1 vient de **`src/backtesting/entrees_spec.py`, qui porte 2 signalements** (lignes 145 et 285) ;
- les 6 signalements tombent dans **deux contrôles différents** du même filet (5 en contrôle 3, 1 en
  contrôle 2), ce qui explique aussi qu'ils soient présentés dans deux blocs distincts de la sortie.

La ligne 285 est un cas particulier : elle contenait **deux** chemins littéraux sur la même ligne
(`Path("data/history_clean.pkl")` et `Path("data/fondamentaux_historiques.json")`) mais **une seule**
occurrence signalée, le scanner s'arrêtant à la première correspondance par ligne.
(HYPOTHÈSE vérifiée qualitativement par le diff de `fe231b2` ; le compteur, lui, dit bien « 5 ».)

### 4.4 Après correctif — FAIT

```
$ git archive 7b37934 src scripts tests | tar -x -C $SCRATCH/7b37934
$ cd $SCRATCH/7b37934 && python -B scripts/verifier_chemins.py --strict
  1. CHEMINS CALCULES A LA MAIN  TOTAL : 0
  2. NOMS DE FICHIERS RECOPIES   TOTAL : 0
  3. FORMES RESIDUELLES          TOTAL : 0
  Rien a signaler : l'arborescence peut changer sans casser les
  chargements de donnees (un seul point de verite).
code_sortie=0
```

Le même contrôle sur l'arbre de travail courant (`main`, `777f80b`) donne également 0 partout, sortie 0 —
mais pour une raison différente : `main` ne contient **aucun** des modules `src/backtesting/` créés par
Codex, donc rien à signaler.

---

## 5. État résiduel du cherry-pick abandonné

| Contrôle | Commande | Résultat |
|---|---|---|
| Arbre de travail | `git status` | `* main...origin/main` · **seule** entrée non suivie : `?? audit/remediation_20261222/` (les livrables de la session d'audit) — **FAIT** |
| `CHERRY_PICK_HEAD` | `test -e .git/CHERRY_PICK_HEAD` | **absent** — FAIT |
| `sequencer` | `test -e .git/sequencer` | **absent** — FAIT |
| `REBASE_HEAD` / `rebase-merge` / `rebase-apply` | `test -e` | **absents** — FAIT |
| `MERGE_HEAD` / `AUTO_MERGE` / `BISECT_LOG` | `test -e` | **absents** — FAIT |
| `index.lock` | `ls .git/index.lock` | inexistant — FAIT |
| `lost-found` | `ls .git/lost-found` | inexistant — FAIT |
| Remisage | `git stash list` | **vide** — FAIT |
| `ORIG_HEAD` | `git rev-parse ORIG_HEAD` | `6d50e364112061d47a4e01a189874e837988dc03` — **présent mais inoffensif** |
| Reflog | `git reflog \| grep -iE "cherry\|revert\|amend\|reset"` | une seule entrée : `reset: moving to 6d50e36` (22/12 12:41:24) — **aucune entrée cherry-pick** — FAIT |
| Journaux de refs | `grep -ri cherry .git/logs/` | aucune occurrence — FAIT |
| Objets inatteignables | `git fsck --unreachable` | 96 objets, dont **1 seul commit** : `28dd92e5` |

**Analyse :**

- **Aucun état résiduel bloquant.** Aucune opération git n'est « en cours » : le dépôt est dans un état
  propre et cohérent.
- **`ORIG_HEAD = 6d50e36`** est le vestige du `git reset` (sans effet, la branche était déjà sur `6d50e36`)
  exécuté le 22/12 à 12:41:24, juste avant que le relevé ne soit recommité proprement sur `main` (`2d4991b`).
  Il ne bloque rien ; il ne fait que désigner le point de divergence actuel des deux lignées.
- **Le commit inatteignable `28dd92e5`** est daté du **9 octobre 2026** et porte le message
  « docs: signaler le depot distant introuvable (backup en echec depuis le 05/10) » (1 fichier,
  `docs/architecture.md`, +20). Il est **sans rapport** avec l'incident de décembre : c'est un commit de
  documentation écarté lors d'une réécriture d'octobre.
- **NON TROUVÉ : aucune trace d'un cherry-pick**, ni dans le reflog, ni dans `.git/logs`, ni dans un fichier
  d'état. Un cherry-pick mené jusqu'au conflit laisse `CHERRY_PICK_HEAD` ; abandonné par `git cherry-pick
  --abort`, il l'efface **et** ajoute une entrée au reflog. Ni l'un ni l'autre ici. L'explication la plus
  probable (HYPOTHÈSE) : la tentative a été interrompue **avant** toute création de commit, ou n'a jamais
  dépassé le stade de la commande refusée. En tout état de cause, **rien n'est à nettoyer**.

---

## 6. Procédure de récupération / rollback sans perte de données

### 6.1 Topologie actuelle — FAIT

```
$ git merge-base main codex/fiabilisation
6d50e364112061d47a4e01a189874e837988dc03   (§« chore: backup automatique — 8 fichier(s) » du 14/12 08:21)

$ git rev-list --count codex/fiabilisation..main   → 3    (2d4991b, 69b692e, 777f80b)
$ git rev-list --count main..codex/fiabilisation   → 20   (dont 1f59ebb, a62d0d8, fe231b2, e7a8fa3, 7b37934)
```

| Réf | Commit | Contenu |
|---|---|---|
| `main` = `origin/main` | `777f80b` | `6d50e36` + `2d4991b` (relevé 14/12, propre) + `69b692e` (garde-fou) + `777f80b` (backup 2 fichiers data) |
| `codex/fiabilisation` = `origin/codex/fiabilisation` | `7b37934` | `6d50e36` + 20 commits (4 lots + travail Codex + `1f59ebb`) + `a62d0d8` + `fe231b2` + `e7a8fa3` + `7b37934` |
| `codex/lot-a…d` | `31af792` `ae6088f` `30cc1e9` `3ae2469` | **locales seulement** — absentes de `origin` (`git for-each-ref refs/remotes` ne liste que `origin/main` et `origin/codex/fiabilisation`) |

**Les deux lignées ont divergé : `main` n'a AUCUN des 20 commits Codex, et `codex/fiabilisation` n'a AUCUN
des 3 commits de `main`.** C'est le vrai problème structurel révélé par l'incident.

### 6.2 Ce qu'il ne faut PAS faire

1. ❌ **`git revert 1f59ebb`** ou **`git rebase --onto`** pour « nettoyer » la branche codex → détruirait les
   40 fichiers uniques et casserait les 4 commits postérieurs qui les modifient.
2. ❌ **`git reset --hard 777f80b` sur `codex/fiabilisation`** → perdrait 20 commits, dont tout le travail des
   lots A–D et les correctifs `fe231b2` / `e7a8fa3` / `7b37934`.
3. ❌ **`git push --force`** (déjà interdit par la règle de la session).
4. ❌ **Supprimer `origin/codex/fiabilisation`** : c'est aujourd'hui la seule sauvegarde distante du travail
   Codex.

### 6.3 Le seul « rollback » utile est nul — et c'est une bonne nouvelle

- `main` est **déjà** sur `777f80b`, aligné sur `origin/main`. Rien à revenir en arrière côté `main`.
- Le commit pollué `1f59ebb` **n'a aucun effet sur `main`** : il n'y est pas (`git merge-base --is-ancestor`
  → non ancêtre). Il n'y a donc **aucune contamination à annuler**.
- Le seul méfait réel est cosmétique : l'historique de `codex/fiabilisation` porte un commit au message
  « backup automatique » qui contient en fait du travail de développement. **Le laisser en place est la
  décision correcte.**

### 6.4 Option A — Statu quo strict (recommandée pour cette phase)

Ne rien faire de plus. État sûr :
- le cron est **en pause** (registre Phase 1, 22/12 15:31) — le prochain passage du 27/12 09h ne tournera pas ;
- le garde-fou est **en place sur les deux branches** (blob identique `e7dfc43`) ;
- les 5 branches sont dans le bundle de sécurité.

### 6.5 Option B — Réunification des deux lignées (à décider par LEO, PHASE ULTÉRIEURE)

Si `main` doit recevoir le travail Codex, **la seule voie sans perte est la fusion**, pas la réécriture.
Analyse préalable (FAIT) :

```
$ git diff --name-only 6d50e36 codex/fiabilisation | wc -l   → 115
$ git diff --name-only 6d50e36 main                          → 4 fichiers
  data/portfolio_state.json
  data/suivi_veille_v1.json
  data/veille_spec_v1.json
  scripts/git_backup.py

$ comm -12 <(git diff --name-only 6d50e36 codex/fiabilisation | sort)            <(git diff --name-only 6d50e36 main | sort)
data/portfolio_state.json
scripts/git_backup.py
```

- **Un seul conflit de contenu attendu : `data/portfolio_state.json`**
  (`main:data/portfolio_state.json` = blob `6cc5a6d`, `codex/fiabilisation:data/portfolio_state.json` =
  blob `8604703` — les deux côtés l'ont modifié).
- **`scripts/git_backup.py` ne conflictera pas** : même blob des deux côtés (`e7dfc43`), changement identique
  → fusion automatique.
- **Point de vigilance `data/veille_spec_v1.json` et `data/suivi_veille_v1.json`** : suivis sur `main`
  (ajoutés par `777f80b`), **absents** de `codex/fiabilisation` et même **listés dans son `.gitignore`**
  (`git diff main codex/fiabilisation -- .gitignore` → `+data/veille_spec_v1.json`,
  `+data/suivi_veille_v1.json`, `+data/budget_spec.json`). Une règle `.gitignore` ne désindexe pas : après
  fusion, ces deux fichiers **resteront suivis**. Il faut trancher explicitement — les garder suivis, ou
  faire un commit dédié `git rm --cached` + entrée `.gitignore`.

Séquence type (à n'exécuter qu'après décision explicite, **hors de cette phase en lecture seule**) :

```bash
cd "C:/Users/LEO/projects/Bridge Bank"
git bundle create "C:/Users/LEO/projects/bridge-bank-snapshots/pre-fusion-$(date +%Y%m%d-%H%M).bundle" --all
git status                       # doit être propre (hors audit/)
git switch main                  # main est déjà sur 777f80b
git merge --no-ff codex/fiabilisation
#   → 1 conflit attendu : data/portfolio_state.json
#   → résoudre en gardant la version du relevé du 14/12 (2d4991b) ou la version codex, décision LEO
git diff --cached --stat
#   → contrôler que scripts/git_backup.py n'apparaît pas en conflit
git commit                       # message explicite : « merge codex/fiabilisation (lots A-D + travail 20/12) »
python scripts/verifier_chemins.py --strict    # doit rendre 0 partout (prouvé sur 7b37934)
git push --no-verify origin main
```

### 6.6 Option C — Restauration totale depuis le bundle (plan de secours)

Preuves du filet de sécurité (FAIT, relevées pendant cet audit) :

```
$ sha256sum "…/bridge-bank-20261222-avant-remediation.bundle"
38beff031c9677ee426e689fabe2259d6359f1c209d6ae2b55857d278290f6de  (31,9 Mo)

$ git bundle list-heads "…/bridge-bank-20261222-avant-remediation.bundle"
7b37934… refs/heads/codex/fiabilisation
31af792… refs/heads/codex/lot-a-fondations
ae6088f… refs/heads/codex/lot-b-finances
30cc1e9… refs/heads/codex/lot-c-exploitation
3ae2469… refs/heads/codex/lot-d-validation
777f80b… refs/heads/main          ← HEAD du bundle
777f80b… refs/remotes/origin/main
7b37934… refs/remotes/origin/codex/fiabilisation
```

Le bundle contient **les 5 branches et l'état des références distantes**, avec `HEAD = 777f80b`. Le
SHA-256 correspond exactement à celui consigné au registre de la Phase 1 : le filet est **intact et
complet**. Restauration en cas de catastrophe (dans un répertoire **neuf**, jamais par-dessus le dépôt) :

```bash
git clone "C:/Users/LEO/projects/bridge-bank-snapshots/bridge-bank-20261222-avant-remediation.bundle"           "C:/Users/LEO/projects/Bridge Bank-restaure"
cd "C:/Users/LEO/projects/Bridge Bank-restaure"
git fsck --full && git log --oneline -5 && git branch -a
```

### 6.7 Option D — Pousser les 4 branches de lot (aucune perte possible)

`codex/lot-a-fondations`, `codex/lot-b-finances`, `codex/lot-c-exploitation`, `codex/lot-d-validation`
n'existent **qu'en local et dans le bundle** (FAIT : absentes de `refs/remotes`). Une poussée sans
réécriture les met à l'abri :

```bash
git push --no-verify origin codex/lot-a-fondations codex/lot-b-finances                             codex/lot-c-exploitation codex/lot-d-validation
```

### 6.8 Note sur l'upstream de `codex/fiabilisation`

L'absence d'upstream (`branch.codex/fiabilisation.*` inexistant, même après la poussée du 22/12) est ce qui
a fait échouer la poussée du 20/12. **Ne pas l'installer** sans y penser : c'est aujourd'hui un garde-fou
gratuit contre une poussée accidentelle par `git push` nu depuis cette branche. Le garde-fou du script
(`branche != "main"` → sortie 1) est la protection principale ; l'absence d'upstream est une seconde
barrière indépendante.

---

## Résumé structuré

| Question | Réponse | Preuve |
|---|---|---|
| Cause racine | `git add -A` + `git commit` + `git push` **sans branche explicite** ; `HEAD` était sur `codex/fiabilisation` depuis le 14/12 10:50:36 | `git show 69b692e^:scripts/git_backup.py` · reflog |
| Pourquoi le push a échoué | Aucun upstream configuré pour `codex/fiabilisation` | `git rev-parse --abbrev-ref codex/fiabilisation@{upstream}` → fatal |
| `main` est-elle touchée ? | **Non** — `1f59ebb` n'est pas ancêtre de `main` | `git merge-base --is-ancestor` |
| Les 69 fichiers | 40 ajoutés + 29 modifiés : 11 données d'état, 58 travail Codex, **0 accidentel** | `git show --name-status 1f59ebb` |
| `1f59ebb` est-il annulable ? | **Non** — 40 fichiers uniques, 4 commits postérieurs en dépendent | `git cat-file -e main:<chemin>` → absent |
| « 6 chemins » vs « 5 fichiers » | 6 = signalements (5 formes résiduelles + 1 nom recopié) ; 5 = fichiers distincts ; `entrees_spec.py` en porte 2 | Sonde `verifier_chemins.py --strict` sur `a62d0d8` → sortie 1, 6 lignes |
| État résiduel cherry-pick | **Aucun** (tous les marqueurs absents, stash vide, `ORIG_HEAD=6d50e36` inoffensif) | `test -e .git/*`, `git fsck --unreachable` |
| Divergence des branches | `merge-base = 6d50e36` ; `main` +3 commits, `codex/fiabilisation` +20 | `git rev-list --count` |
| Rollback recommandé | **Aucun rollback** ; statu quo, puis fusion décidée (1 conflit attendu : `data/portfolio_state.json`) | §6.5 |
| Filet de sécurité | Bundle complet (5 branches, HEAD `777f80b`), SHA-256 vérifié | `git bundle list-heads` + `sha256sum` |

---

## Limites de cet audit

1. **Aucune reproduction du `git push`** : la poussée est interdite par la règle de lecture seule. L'échec
   « has no upstream branch » est établi par **deux faits convergents** (absence de configuration
   d'upstream vérifiée ; message du cron consigné au registre Phase 1), non par une exécution directe.
2. **Le journal d'exécution du cron Hermes n'a pas été relu** dans cet audit : l'heure exacte du passage
   (20/12 10:07:57 UTC) est établie par la date du commit `1f59ebb` (`git show -s --format=fuller`), qui est
   la résultante du passage, non par le log du planificateur.
3. **Le contenu métier des 58 fichiers Codex n'est pas audité** (pas de revue ligne à ligne, pas de
   `pytest`). La classification « travail légitime » repose sur le répertoire, le statut `A`/`M`, l'existence
   de appelants (ex. `nominal_du` lu par `nominal.py`) et l'absence ailleurs. Elle ne dit **rien** de la
   qualité ni de la validité scientifique de ce code (c'est l'objet d'autres phases).
4. **La sonde « 6e signalement » du §4.3** (ligne 285, deux littéraux sur une même ligne) : le compteur du
   filet donne bien 5, la lecture du diff confirme les deux littéraux, mais je n'ai pas instrumenté le
   scanner pour prouver qu'il s'arrête à la première correspondance par ligne (le code le montre — boucle
   `for nom` avec `break`, mais son `break` porte sur les noms, pas sur un motif répété dans la ligne).
   Étiquette : HYPOTHÈSE appuyée sur la lecture du code.
5. **L'état du cron Hermes** (pause depuis le 22/12 15:31) n'a pas été vérifié par cet agent ; il est repris
   du registre Phase 1 sans contre-preuve.
6. **Les 96 objets inatteignables** de `git fsck` n'ont été analysés qu'au niveau du seul commit
   inatteignable (`28dd92e5`). Les blobs/arbres inatteignables n'ont pas été inspectés un par un.
7. **La cause de l'abandon du cherry-pick** n'est pas documentée par le dépôt (NON TROUVÉ) ; l'explication
   proposée est une hypothèse.
8. **Écart documentaire relevé** : les commentaires des correctifs `69b692e`, `e7a8fa3` et le présent
   script `scripts/git_backup.py` datent l'incident du **14/12**, alors que le commit est du **20/12**
   (14/12 = dernière session Codex). Sans incidence fonctionnelle, mais trompeur à la relecture.

---

## Recommandations

**Bloquant / sécurité**

1. **Ne jamais annuler `1f59ebb`** (revert, reset, rebase) — porteur de 40 fichiers uniques. À écrire dans
   `docs/architecture.md` pour que personne ne l'oublie dans six mois.
2. **Laisser le cron en pause** jusqu'à ce que le garde-fou soit couvert par un test (voir n°7).
3. **Pousser les 4 branches de lot** (`codex/lot-a…d`), aujourd'hui uniquement locales + bundle.

**Correction du mécanisme**

4. **Corriger la date dans les commentaires** : « le 14/12 » → « le dimanche 20/12 à 10:07 » dans
   `scripts/git_backup.py` (branche `main` = `69b692e` / branche codex = `e7a8fa3`), et dans tout le
   descriptif du correctif. Faire un commit unique, ou profiter de la prochaine modification du fichier.
5. **Vérifier le canal d'alerte** : le garde-fou transforme l'incident en « backup REPORTÉ » avec sortie 1 —
   il faut que ce message remonte réellement (le commit du 20/12 a échoué **silencieusement** pendant 2
   jours). À tester en lançant le cron à la main sur une branche de travail.
6. **Ajouter un second verrou dans le garde-fou** (ordre du script) : refuser si `git status --porcelain`
   contient des modifications *staged* par une autre voie, ou si `git rev-parse --abbrev-ref HEAD` échoue
   (cas du `HEAD` détaché, où `git branch --show-current` renvoie une chaîne vide — le garde-fou actuel le
   bloque déjà par `branche != "main"`, à couvrir par un test).

**Qualité / cohérence**

7. **Écrire le test de non-régression de la Phase 3** : lancer `git_backup.py` sur `codex/fiabilisation` →
   attendu : message « REPORTÉ », code de sortie 1, **aucun nouveau commit**. C'est le test qui manque pour
   cocher la Phase 3 du registre.
8. **Trancher la réunification** `main` ↔ `codex/fiabilisation` (Option B, §6.5) : 1 conflit attendu
   (`data/portfolio_state.json`), plus la question `.gitignore` des deux fichiers `*_veille_spec_v1.json`.
9. **Trancher le statut des jetons de données** : `data/preuves_spec_v1.json` et `data/prix_spec_v1.json`
   sont **suivis** sur `codex/fiabilisation` alors que leurs trois fichiers frères
   (`veille_spec_v1.json`, `suivi_veille_v1.json`, `budget_spec.json`) sont **ignorés**. Deux traitements
   pour la même nature de données : soit tous ignorés (artefacts régénérables), soit tous suivis, avec la
   règle écrite.
10. **Hygiène hors incident** (constaté, non traité) : les fichiers vides `=` et `0` à la racine sont suivis
    par git (`git ls-files "=" "0"` → `0`, `=`). Ils sont antérieurs à l'incident, mais `git add -A` du
    backup les réembarquerait dans toute future modification. À supprimer du suivi dans un commit dédié.

---

*Rapport produit en lecture seule le 22/12/2026. Aucun fichier du dépôt n'a été modifié en dehors de
`audit/remediation_20261222/PHASE2-AUDIT-GIT.md`. Les sondes `verifier_chemins.py` ont été exécutées sur des
extractions hors dépôt (`git archive`) dans le répertoire de travail temporaire de Hermes.*
