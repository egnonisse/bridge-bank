# PHASE 4 — Remise en conformité des chemins (vérification exhaustive)

**Date** : 22/12/2026
**Dépôt** : `C:\Users\LEO\projects\Bridge Bank` (Windows, git-bash/MSYS)
**Interpréteur** : `C:/Users/LEO/AppData/Local/hermes/hermes-agent/venv/Scripts/python`
**Convention de preuve** : **[FAIT]** = commande + sortie reproduite ci-dessous ; **[HYPOTHÈSE]** = raisonnement non exécuté ; **[NON TROUVÉ]** = cherché, rien.
**Règle respectée** : aucun fichier du dépôt modifié hormis ce rapport ; aucun commit, push, branche, checkout, `--no-verify`, ni hook désactivé. Baux temporaires sous `C:/Users/LEO/AppData/Local/hermes/cache/scratch/`.

---

## 0. État de départ constaté

**[FAIT]** `git status --short --branch` :

```
* main...origin/main
?? audit/remediation_20261222/
```

**[FAIT]** `git log --oneline -3 codex/fiabilisation` :

```
7b37934 fix(constantes): snapshot mis a jour — YIELD_MIN inclut les frais (5,5309 %)
e7a8fa3 fix(backup): refuse de commiter hors de main + push explicite vers origin main
fe231b2 fix(chemins): 5 chemins de donnees passent par paths.py — debloque le hook pre-push
```

**[FAIT]** `git config core.hooksPath` → `.githooks` ; `.githooks/pre-push` présent (2,8 Ko, exécutable).
**[FAIT]** `git rev-parse codex/fiabilisation` → `7b3793470a3697a012dff50f5c619d39e8b00074` (identique à l'énoncé).
**[FAIT]** `git merge-base main codex/fiabilisation` → `6d50e36` ; `git rev-list --left-right --count main...codex/fiabilisation` → `3  20` : **les deux lignes ont divergé** (main = 3 commits propres, codex = 20 commits propres depuis la base commune). `main` n'est pas ancêtre de `codex`, l'inverse non plus.

**Conséquence de cette divergence, à retenir pour lire les résultats 1 et 2** : `src/backtesting/` compte **5** modules sur `main` contre **20** sur `codex/fiabilisation` ; `src/collecte/enrichissement_spec.py` **n'existe pas** sur `main` (`git cat-file -e main:src/collecte/enrichissement_spec.py` → `fatal: path ... does not exist in 'main'`). **Les 5 fichiers corrigés par `fe231b2` n'existent que sur la branche codex.** Le « 0 partout » de `main` ne prouve donc rien sur ces modules : il faut le résultat de l'export codex (§2).

---

## 1. Filet sur l'état COURANT (`main`, 777f80b)

Commande :

```bash
PYTHONPATH="C:/Users/LEO/projects/Bridge Bank" python scripts/verifier_chemins.py --strict
```

Sortie exacte **[FAIT]** — code de retour **0** :

```
==============================================================================
  ARBORESCENCE DE DONNEES — un seul point de verite : src/infrastructure/paths.py
==============================================================================

  1. CHEMINS CALCULES A LA MAIN
     src/     :   0 occurrence(s)
     scripts/ :   0 occurrence(s)
     tests/   :   0 occurrence(s)
     TOTAL    :   0

  2. NOMS DE FICHIERS RECOPIES (perimetre : src/ seulement)
     TOTAL    :   0

  3. FORMES RESIDUELLES  (RACINE / "data", alias local, chemin relatif)
     src/     :   0 occurrence(s)
     scripts/ :   0 occurrence(s)
     tests/   :   0 occurrence(s)
     TOTAL    :   0

  Rien a signaler : l'arborescence peut changer sans casser les
  chargements de donnees (un seul point de verite).
```

**Verdict main : 0 violation des trois contrôles officiels, exit 0.**

---

## 2. État équivalent sur `codex/fiabilisation` (sans changement de branche)

Méthode : export hors dépôt, aucune écriture dans `.git`.

```bash
SCRATCH="C:/Users/LEO/AppData/Local/hermes/cache/scratch/codex_export_20261222"
rm -rf "$SCRATCH" && mkdir -p "$SCRATCH"
cd "C:/Users/LEO/projects/Bridge Bank" && git archive codex/fiabilisation | tar -x -C "$SCRATCH"
cd "$SCRATCH" && PYTHONPATH="$SCRATCH" python scripts/verifier_chemins.py --strict
```

**[FAIT]** Export : `EXPORT_OK` ; arborescence extraite = `.githooks/ .github/ audit/ data/ docs/ scripts/ src/ tests/` + fichiers racine.

Sortie exacte **[FAIT]** — code de retour **0** :

```
==============================================================================
  ARBORESCENCE DE DONNEES — un seul point de verite : src/infrastructure/paths.py
==============================================================================

  1. CHEMINS CALCULES A LA MAIN
     src/     :   0 occurrence(s)
     scripts/ :   0 occurrence(s)
     tests/   :   0 occurrence(s)
     TOTAL    :   0

  2. NOMS DE FICHIERS RECOPIES (perimetre : src/ seulement)
     TOTAL    :   0

  3. FORMES RESIDUELLES  (RACINE / "data", alias local, chemin relatif)
     src/     :   0 occurrence(s)
     scripts/ :   0 occurrence(s)
     tests/   :   0 occurrence(s)
     TOTAL    :   0

  Rien a signaler : l'arborescence peut changer sans casser les
  chargements de donnees (un seul point de verite).
```

**Verdict codex : 0 violation des trois contrôles officiels, exit 0.** Le filet est donc bien au vert **là où les 5 fichiers corrigés existent réellement** — c'est ce résultat-là qui valide `fe231b2`, pas celui de `main`.
**[FAIT]** `git merge-base --is-ancestor fe231b2 codex/fiabilisation` → `OUI ancetre`.

---

## 3. Inventaire EXHAUSTIF au-delà des 5 fichiers signalés

### 3.1 Ce que le filet officiel couvre exactement

Relecture de `scripts/verifier_chemins.py` (5 motifs, [FAIT]) :

| Contrôle | Motif | Portée |
|---|---|---|
| 1 | `Path\(__file__\)[^\n]*?parent\s*/\s*["'](data\|scripts\|docs\|tests)["']` | src/ scripts/ tests/ |
| 1 bis | `dirname\(__file__\)[^\n]*?["'](data\|scripts\|docs\|tests)["']` | src/ scripts/ tests/ |
| 2 | littéral d'un nom **déclaré dans paths.py**, ligne contenant `/` ou `joinpath` | **src/ seulement** |
| 3 idiome | `\b(RACINE\|RACINE_PROJET\|PROJECT_ROOT\|DATA\|DATA_DIR)\s*/\s*["']data["']` | partout |
| 3 alias | `\b(DATA\|DATA_DIR)\s*/\s*["']` | **scripts/ et tests/ seulement** |
| 3 relatif | `["']data/` | partout |

Deux limites structurelles, par construction :
1. le contrôle 2 ne surveille **que les noms déclarés dans `paths.py`** (`_noms_centraux()` dérive la liste des constantes `DATA_DIR / "x"`) ;
2. le contrôle 3 alias est **inactif dans `src/`** (`_scanner_formes(RACINE/"src")` est appelé sans `alias_locaux`).

### 3.2 Angles morts prouvés — formes de chemin invisibles au filet

Scanner indépendant (motifs plus larges que les 5 officiels), puis test des 5 motifs officiels sur chaque ligne. **[FAIT]**

| Ligne | Verdict des 5 motifs officiels |
|---|---|
| `scripts/madis_feed.py:35` | **aucun** des 5 |
| `scripts/export_reversal_profiles.py:55` | **aucun** des 5 |
| `scripts/radar_new_codes.py:28` | **aucun** des 5 |
| `src/analyse/bonds.py:29` | `C3-alias` seulement — **inactif dans src/** |
| `src/analyse/news.py:27` | `C3-alias` seulement — **inactif dans src/** |
| `src/collecte/archives_brvm.py:26` (codex uniquement) | **aucun** des 5 |

Détail des 4 formes (présentes **à l'identique sur `main` et sur `codex/fiabilisation`** pour les 3 premières, [FAIT] `git show codex/fiabilisation:<f>`):

```python
# scripts/madis_feed.py:35
DATA = Path(__file__).resolve().parents[1] / "data"
```
Le `s[1]` casse `parent\s*/` : le contrôle 1 ne matche pas. **[FAIT]** `grep -n '\bDATA\b' scripts/madis_feed.py` → **une seule** ligne (35) : l'alias est **mort**, rien ne l'utilise (ligne suivante : `STATE = chemin_data("madis_seen_state.json")`). Correction triviale : supprimer la ligne.

```python
# scripts/export_reversal_profiles.py:55
OUT = ROOT / "data" / "reversal_profiles.json"     # ROOT = Path(__file__).resolve().parent.parent
```
`ROOT` n'appartient pas à la liste `(RACINE|RACINE_PROJET|PROJECT_ROOT|DATA|DATA_DIR)` du contrôle 3 → invisible. Or `reversal_profiles.json` **est** une constante de `paths.py` (`REVERSAL_PROFILES`, l.59) : le nom est recopié hors de `src/`, donc hors contrôle 2 par périmètre.

```python
# scripts/radar_new_codes.py:28
SEEN2_FILE = ROOT / "data" / "radar_seen2_state.json"   # ROOT = …, l.15
```
Même cause (`ROOT`). Aggravant : `radar_seen2_state.json` **n'existe pas dans `paths.py`** (qui ne déclare que `RADAR_SEEN_STATE = "radar_seen_state.json"`, l.76) alors que les deux fichiers coexistent dans `data/` — **[HYPOTHÈSE]** risque de confusion entre deux états du radar, l'un centralisé, l'autre non.

```python
# src/collecte/archives_brvm.py:26  (codex/fiabilisation seulement)
ROOT = Path(__file__).resolve().parents[2]/"validation-privee-20261214"/"spec"/"archives"
```
**Violation directe de la règle écrite** (`docs/architecture.md` §6, l.287-290 : « il ne réécrit jamais … ni un `Path(__file__)…parent` ») **dans `src/`**, et `parents[2]` est exactement le calcul dépendant de la profondeur que `paths.py` existe pour supprimer. Invisible : `parents[2]` casse le contrôle 1 et le dossier cible n'est ni `data|scripts|docs|tests`.
**[FAIT]** `git grep -n "archives_brvm" codex/fiabilisation` → `ROOT` est importé par 3 modules : `src/backtesting/sept_sources.py:12`, `src/backtesting/validation_sources.py:7`, `src/collecte/boc2017.py:10` (+ `scripts/daily_check.py:38` et `tests/test_sept_sources.py`).
**[FAIT]** `git ls-files validation-privee-20261214 | wc -l` → **0 fichier suivi** ; `git check-ignore -v validation-privee-20261214` → `.git/info/exclude:8:/validation-privee-20261214/` (exclusion **locale, non versionnée**) ; absent de `.gitignore`. Le dossier existe sur ce poste (`ls validation-privee-20261214` → `alertes.csv`, `coupons.json`, …) mais **n'entre ni dans un clone, ni dans la CI, ni dans `git archive`**. **[HYPOTHÈSE]** : sur toute autre machine, `ROOT` désigne un dossier inexistant et les modules codex qui l'importent écrivent/ lisent dans le vide.

### 3.3 Noms de fichiers recopiés dans `src/` — le point aveugle de fond

Règle écrite (`docs/architecture.md` §6, l.287-290, audit P6-01/P6-05) **[FAIT]** :
> « **Le nom de tout fichier de `data/` vit dans `src/infrastructure/paths.py`, une seule fois.** Un module l'importe ; il ne réécrit jamais `DATA_DIR / "..."`, ni un chemin relatif, ni un `Path(__file__)…parent`. Corollaire : ajouter un fichier = ajouter sa constante dans `paths.py`, puis `import`. »

Le contrôle 2 ne peut pas faire respecter cette règle : il **dérive** sa liste de noms de `paths.py`. Un nom jamais déclaré dans `paths.py` n'est donc **jamais** surveillé, même écrit en clair dans un module de `src/`.

**[FAIT]** Comptage par idiome dans `src/` hors `paths.py` (marche sur `main`, `git ls-tree`+`git show` pour codex) :

| Idiome | `main` 777f80b | `codex` 7b37934 |
|---|---|---|
| `DATA_DIR / "<nom>"` | **13** occurrences / 13 noms | **13** occurrences / 13 noms |
| `chemin_data("<nom>")` | **4** occurrences / 4 noms | **5** occurrences / 5 noms |
| **total référentiel** | **17 occurrences, 16 noms distincts** | **18 occurrences, 17 noms distincts** |
| dont noms **déclarés** dans `paths.py` | **0** | **0** |
| noms **non déclarés** (donc hors filet) | **16** | **17** |

`paths.py` déclare 16 noms (`HISTORY_CACHE`, `HISTORY_BRUT`, `PROFIT_THRESHOLDS`, `SEUILS_JOURNAL`, `ALERTES_JOURNAL`, `REVERSAL_PROFILES`, `PORTFOLIO_STATE`, `FUNDAMENTALS_HISTORIQUES`, `PER_CACHE`, `FUNDAMENTALS_CACHE`, `DIVISIONS_OFFICIELLES`, `PORTFOLIO_FILE`, `SPEC_POSITIONS`, `RADAR_ALERT_STATE`, `RADAR_SEEN_STATE`, `REGIME_MARCHE`) **[FAIT]** : **aucun** des noms utilisés en clair dans `src/` n'en fait partie.

Liste complète `DATA_DIR / "<nom>"` dans `src/` (identique aux deux arbres, à la ligne près) **[FAIT]** :

| Nom | Emplacement |
|---|---|
| `alerts_state.json` | `src/alerts.py:27` (codex : `:31`) |
| `boc_state.json` | `src/analyse/boc.py:40` |
| `bonds_market.json` | `src/analyse/bonds.py:29` |
| `bonds_positions.json` | `src/analyse/bonds.py:30` |
| `dividendes.json` | `src/collecte/dividends.py:17` |
| `news_state.json` | `src/analyse/news.py:27` |
| `per_cache.lock` | `src/collecte/fundamentals.py:108` |
| `portf_alert_state.json` | `src/portfolio.py:869` |
| `prep_watch_state.json` | `src/strategie/noyau_check.py:36` (codex : `:38`) |
| `reinf_alert_state.json` | `src/portfolio.py:53` |
| `spec_candidates_state.json` | `src/strategie/speculation.py:41` |
| `titres_inactifs.json` | `src/collecte/cache_integrity.py:25` |
| `value_state.json` | `src/analyse/screener.py:193` |

Liste complète `chemin_data("<nom>")` dans `src/` **[FAIT]** :

| Nom | Emplacement |
|---|---|
| `ajustement_rapport.json` | `src/collecte/preparation.py:31` |
| `challenge_dataset.json` | `src/backtesting/challenge_validateur.py:508` |
| `titres_inactifs.json` | `src/collecte/backtest.py:49` |
| `value_new_state.json` | `src/main.py:762` (codex : `:731`) |
| `prix_spec_v1.json` | `src/backtesting/filtre_prix.py:60` — **codex seulement** (issu de `fe231b2`) |

**Doublon démontré** (viole « une seule fois ») **[FAIT]** : `titres_inactifs.json` est écrit deux fois dans deux modules différents — `src/collecte/cache_integrity.py:25` (`DATA_DIR / "titres_inactifs.json"`) et `src/collecte/backtest.py:49` (`chemin_data("titres_inactifs.json")`). Renommer le fichier demanderait de trouver les deux, sans aucun signal.

Nuance à porter au rapport : `chemin_data("<nom>")` est le style **explicitement toléré** par `paths.py` (docstring l.98-101, « pour les noms qui ne méritent pas une constante »). Les 4-5 lignes `chemin_data(...)` ne sont donc pas des violations *de l'outil* ; ce sont les 13 `DATA_DIR / "<nom>"` qui contredisent la lettre de la règle §6. Dans les deux cas, le nom vit hors de `paths.py` et **rien ne le surveille** : c'est ça, le trou.

### 3.4 Hors périmètre du référentiel (pour information, décision documentée)

- **Scripts d'enquête** : `docs/architecture.md` §6 l.294-296 — « Les `scripts/` d'enquête ponctuelle gardent leurs chemins directs — outillage jetable, hors contrôle (décision assumée) ». **[FAIT]** Mon scanner large relève **108** occurrences `parent.parent`/`parents[N]` sur `main` (src=1, scripts=93, tests=14) et **109** sur codex (src=2) ; 1 seule dans `src/` par arbre : `src/strategie/spec_veille.py:16` / `:9` = `sys.path.insert(...)`, **légitime** (amorçage d'import, pas un chemin de données). La seconde sur codex est `src/collecte/archives_brvm.py:26` (§3.2).
- **Chemins absolus machine en dur** (3 scripts, [FAIT]) : `scripts/exporter_cas_spec.py:47`, `scripts/impact_horizon_calendaire.py:28`, `scripts/rejouer_plan_complet.py:52` → `RACINE = Path("C:/Users/LEO/projects/Bridge Bank")`. Hors filet, non portable. Plus 4 scripts pointant vers `C:\Users\LEO\Downloads\*.pdf` (`ocr_releves.py:14`, `read_downloads.py:5-8`, `read_releves_boc.py:26`) — outillage local assumé.
- **Sorties paramétrées codex** (nouveaux modules `src/backtesting/`, `src/strategie/`) : **22 occurrences / 17 noms** du type `dossier / "coupons.json"`, `dossier/"filtre_detail.csv"` — noms de **rapports écrits dans un dossier de sortie passé en paramètre**, pas des chemins `data/`. Hors référentiel. **[HYPOTHÈSE]** : à ne pas confondre avec les violations §3.3 lors d'un futur comptage automatique.

### 3.5 Ce qui a été cherché et NON TROUVÉ

**[NON TROUVÉ]** sur `main` **et** sur `codex/fiabilisation` :
- `Path("data/...")` ou `open("data/...")` : **0** (motif relatif `"data/` : 0 hors exemption, cf. ci-dessous) ;
- `os.path.join(..., "data", ...)` : **0** ;
- `Path("data")` / `open("data")` sans slash : **0** ;
- `os.getcwd()` / `Path.cwd()` / `Path.home()` / `expanduser("~")` pour un chemin de données : **0** (seule occurrence : `scripts/cron/installer.py:24`, `Path.home()` comme repli d'un dossier d'installation cron — hors données) ;
- chemins `"~/..."` : **0** ;
- chemin absolu dans `src/` : **0**.
- **Seule occurrence de `"data/` restante** : `tests/test_preuves_publiees.py:51` — `assert bloc["sortie"].startswith("data/"), mesure  # noqa: chemin-relatif (FORMAT de sortie)`. C'est **l'exemption explicite prévue** par `_EXEMPTION` dans le vérificateur : ce n'est pas un chemin mais une vérification de **format** d'une sortie publiée. **Conforme, rien à corriger.**

---

## 4. Les 5 corrections de `fe231b2` : présentes et fonctionnelles

### 4.1 Présence des 5 corrections

**[FAIT]** `git show --stat fe231b2` :

```
 src/backtesting/entrees_spec.py     | 5 +++--
 src/backtesting/filtre_prix.py      | 3 ++-
 src/backtesting/horizons.py         | 3 ++-
 src/backtesting/variantes.py        | 3 ++-
 src/collecte/enrichissement_spec.py | 3 ++-
 5 files changed, 11 insertions(+), 6 deletions(-)
```

**[FAIT]** Diff des lignes remplacées :

| Avant (chemin écrit à la main) | Après (référentiel `paths.py`) |
|---|---|
| `json.loads(Path("data/fondamentaux_historiques.json").read_text(...))` (entrees_spec) | `json.loads(FUNDAMENTALS_HISTORIQUES.read_text(...))` |
| `[Path(__file__), Path("data/history_clean.pkl"), Path("data/fondamentaux_historiques.json")]` | `[Path(__file__), HISTORY_CACHE, FUNDAMENTALS_HISTORIQUES]` |
| `ecrire_json_atomique(Path("data/prix_spec_v1.json"), ...)` | `ecrire_json_atomique(chemin_data("prix_spec_v1.json"), ...)` |
| `json.loads(Path("data/fondamentaux_historiques.json").read_text(...))` (horizons) | `json.loads(FUNDAMENTALS_HISTORIQUES.read_text(...))` |
| `fonds = Path("data/fondamentaux_historiques.json")` (variantes) | `fonds = FUNDAMENTALS_HISTORIQUES` |
| `_lecture(dossier / "fondamentaux_historiques.json", ...)` | `_lecture(dossier / FUNDAMENTALS_HISTORIQUES.name, ...)` |

**Décompte cohérent avec l'énoncé** : 5 formes résiduelles relatives (`entrees_spec` ×2, `filtre_prix`, `horizons`, `variantes`) + 1 nom recopié (`enrichissement_spec` : `dossier / "fondamentaux_historiques.json"`, ligne contenant `/` + nom surveillé → contrôle 2) = **6 occurrences dans 5 fichiers**. ✓

**[FAIT]** Imports ajoutés et positions réelles **sur `7b37934`** :

| Fichier | Import | Ligne corrigée |
|---|---|---|
| `src/backtesting/entrees_spec.py` | l.17 `from ..infrastructure.paths import FUNDAMENTALS_HISTORIQUES, HISTORY_CACHE` | l.**146** et l.**286** |
| `src/backtesting/filtre_prix.py` | l.11 `from ..infrastructure.paths import chemin_data` | l.**60** |
| `src/backtesting/horizons.py` | l.11 `from ..infrastructure.paths import FUNDAMENTALS_HISTORIQUES` | l.**27** |
| `src/backtesting/variantes.py` | l.17 `from ..infrastructure.paths import FUNDAMENTALS_HISTORIQUES` | l.**174** |
| `src/collecte/enrichissement_spec.py` | l.14 `from ..infrastructure.paths import FUNDAMENTALS_HISTORIQUES` | l.**98** |

**Écart de numérotation à noter** : les numéros de l'énoncé (145/285/59/26/173/97) sont les lignes **avant** correction ; l'ajout de la ligne d'import (toujours une ligne, en tête de fichier) décale chaque ligne corrigée de **+1** (146/286/60/27/174/98). Même décalage calculé sur `fe231b2` que sur `7b37934` **[FAIT]** — les deux commits ultérieurs n'ont pas touché ces lignes. Ce n'est pas une anomalie, seulement une précision de localisation.

### 4.2 Fonctionnalité (import réel des 5 modules)

**[FAIT]** Depuis l'export codex, `PYTHONPATH=<export> python -c "importlib.import_module(...)"` :

```
OK    src.backtesting.entrees_spec -> ...\codex_export_20261222\src\backtesting\entrees_spec.py
OK    src.backtesting.filtre_prix -> ...\codex_export_20261222\src\backtesting\filtre_prix.py
OK    src.backtesting.horizons -> ...\codex_export_20261222\src\backtesting\horizons.py
OK    src.backtesting.variantes -> ...\codex_export_20261222\src\backtesting\variantes.py
OK    src.collecte.enrichissement_spec -> ...\codex_export_20261222\src\collecte\enrichissement_spec.py
```

Les 5 modules s'importent sans erreur : les symboles `FUNDAMENTALS_HISTORIQUES`, `HISTORY_CACHE`, `chemin_data` sont bien résolus depuis `src.infrastructure.paths` (import relatif `..infrastructure.paths` valide à cette profondeur), et le filet est à **0** sur le même arbre (§2). **Les 5 corrections sont présentes et opérationnelles.**

**[HYPOTHÈSE]** non vérifiée : je n'ai pas relancé `pytest` (734 tests annoncés) — hors périmètre du hook, CI séparée, et l'exécuter sur l'export demanderait d'y installer les dépendances. Les imports + le filet constituent la preuve demandée.

---

## 5. Le hook `pre-push` passerait SANS contournement

### 5.1 Ce que le hook lance

Lecture de `.githooks/pre-push` **[FAIT]** : il résout `RACINE`, choisit l'interpréteur (`$BRIDGE_PYTHON` → `git config bridge.python` → `python3`/`python` avec sonde `import requests, yaml`), puis exécute **trois** contrôles et sort 1 si l'un échoue :

```sh
"${PY}" scripts/verifier_chemins.py --strict || echec=1
"${PY}" scripts/verifier_configuration.py        || echec=1
"${PY}" scripts/auditer_constantes.py --comparer || echec=1
```

`pytest` est volontairement absent (CI séparée) — conforme à l'énoncé.

### 5.2 Interpréteur réellement retenu

**[FAIT]** `git config --get bridge.python` → `C:/Program Files/Python312/python.exe` ; `$BRIDGE_PYTHON` vide ; cet interpréteur existe (101,3 Ko) et passe la sonde : `bridge.python: requests+yaml OK`.
**[FAIT]** `python3` du PATH = 3.14.9 sans `requests` → écarté par la sonde ; `python` du PATH = venv Hermes avec deps → candidat de repli. **Le hook utilisera `C:/Program Files/Python312/python.exe`**, pas le venv Hermes.

### 5.3 Exécution du hook lui-même (ni push, ni `--no-verify`)

**[FAIT]** `git hook run pre-push < /dev/null` (git 2.56.1) — sortie complète, code de retour **0** :

```
─ filets rapides ─ (C:/Program Files/Python312/python.exe)
==============================================================================
  ARBORESCENCE DE DONNEES — un seul point de verite : src/infrastructure/paths.py
==============================================================================

  1. CHEMINS CALCULES A LA MAIN
     src/     :   0 occurrence(s)
     scripts/ :   0 occurrence(s)
     tests/   :   0 occurrence(s)
     TOTAL    :   0

  2. NOMS DE FICHIERS RECOPIES (perimetre : src/ seulement)
     TOTAL    :   0

  3. FORMES RESIDUELLES  (RACINE / "data", alias local, chemin relatif)
     src/     :   0 occurrence(s)
     scripts/ :   0 occurrence(s)
     tests/   :   0 occurrence(s)
     TOTAL    :   0

  Rien a signaler : l'arborescence peut changer sans casser les
  chargements de donnees (un seul point de verite).
==============================================================================
  CONFIGURATION DU PROJET
==============================================================================

  seuils calibrés              : ok
  instantané des constantes    : ok
  config.yaml                  : ok
  secrets                      : ok

  Configuration conforme.
OK — 239 valeurs effectives identiques au snapshot.
✓ filets verts
```

**Le hook passe, entier, sans aucun contournement.** Les trois contrôles pris séparément donnent les mêmes résultats **[FAIT]** : `verifier_chemins.py --strict` exit 0 ; `verifier_configuration.py` exit 0 (« Configuration conforme. ») ; `auditer_constantes.py --comparer` exit 0 (« OK — 239 valeurs effectives identiques au snapshot. »).

### 5.4 Les mêmes contrôles sur l'arbre codex

**[FAIT]** Dans l'export codex :

| Contrôle | Sortie | Exit |
|---|---|---|
| `verifier_chemins.py --strict` | 0 partout (§2) | **0** |
| `auditer_constantes.py --comparer` | `OK — 263 valeurs effectives identiques au snapshot.` | **0** |
| `verifier_configuration.py` | `seuils calibrés: ok` / `instantané des constantes: ok` / `config.yaml: ok` / `secrets: 1 probleme(s)` → `- git indisponible pour lister les fichiers suivis (Command '['git', 'ls-files']' returned non-zero exit status 128.) — contrôle ignoré` | **1** |

**Le exit 1 est un artefact de l'export, pas un défaut du dépôt** : l'export n'a pas de `.git`, donc `git ls-files` échoue (l'énoncé du contrôle est « contrôle ignoré », mais `verifier_configuration.py` le compte comme problème). Preuve **[FAIT]** que le contrôle passerait sur le vrai dépôt avec codex extrait : la logique est « aucun `.env`/`.env.local`/`.env.production` parmi les fichiers suivis » + « `telegram.bot_token` vide » ; sur l'arbre codex, `git ls-tree -r --name-only codex/fiabilisation` (589 fichiers) → **aucun** de ces noms ; `git show codex/fiabilisation:config.yaml` → `bot_token: ''`, `chat_id: ''`.
**[HYPOTHÈSE]** : `git hook run pre-push` sur un worktree codex réel donnerait donc 3 filets verts et exit 0. Je ne l'ai pas exécuté — cela exige un checkout, interdit ici.

À noter, sans rapport avec les chemins **mais utile au parent** : `git archive` ne transporte pas `.git/info/exclude`, donc `validation-privee-20261214/` était absent de l'export — même comportement qu'un clone ou une CI (§3.2).

---

## 6. Ce qui reste à corriger et plan proposé

### 6.1 Reste à corriger (classé par gravité)

**A. Filet vert mais forme de chemin encore recalculée à la main (3 lignes, `main` + `codex`)**

| # | Emplacement | Code | Pourquoi le filet ne le voit pas |
|---|---|---|---|
| A1 | `scripts/madis_feed.py:35` | `DATA = Path(__file__).resolve().parents[1] / "data"` | `parents[1]` casse `parent\s*/` (C1) ; alias mort |
| A2 | `scripts/export_reversal_profiles.py:55` | `OUT = ROOT / "data" / "reversal_profiles.json"` | `ROOT` absent de la liste C3-idiome |
| A3 | `scripts/radar_new_codes.py:28` | `SEEN2_FILE = ROOT / "data" / "radar_seen2_state.json"` | idem A2 |

**B. Violation dans `src/` (branche codex seulement) — la plus grave au regard du référentiel**

| # | Emplacement | Problème |
|---|---|---|
| B1 | `src/collecte/archives_brvm.py:26` | `Path(__file__).resolve().parents[2]/"validation-privee-…"` : calcul de profondeur interdit par §6, invisible au filet, et le dossier cible n'est **ni versionné ni dans `.gitignore`** (exclusion locale `.git/info/exclude`) → inexistant sur tout autre clone/CI. `ROOT` est importé par 3 modules de `src/`. |

**C. Noms de fichiers de `data/` vivant hors de `paths.py` dans `src/` (angle mort de fond du contrôle 2)**

| # | Portée | Constat |
|---|---|---|
| C1 | 16 noms (`main`) / 17 noms (`codex`), 17 / 18 occurrences | **0** de ces noms n'est déclaré dans `paths.py` ; 13 sont écrits en `DATA_DIR / "<nom>"` (contraire à la lettre de §6), 4-5 en `chemin_data("<nom>")` (style toléré). Table complète §3.3. |
| C2 | `titres_inactifs.json` | Écrit **deux fois** dans deux modules (`src/collecte/cache_integrity.py:25` et `src/collecte/backtest.py:49`) → renommage silencieusement cassé d'un côté. |
| C3 | `radar_seen2_state.json` | Nom vivant uniquement dans `scripts/radar_new_codes.py` ; `paths.py` ne déclare que `radar_seen_state.json` — deux fichiers distincts dans `data/`. |

**D. Hors périmètre (information, non bloquant)**

| # | Constat |
|---|---|
| D1 | 3 scripts avec chemin absolu machine : `scripts/exporter_cas_spec.py:47`, `scripts/impact_horizon_calendaire.py:28`, `scripts/rejouer_plan_complet.py:52`. |
| D2 | 4 scripts pointant vers `C:\Users\LEO\Downloads\*.pdf` (outillage local). |
| D3 | 108 / 109 occurrences `parent.parent` dans `scripts/` et `tests/` — couvert par la décision documentée (§6 l.294-296) ; 0 dans `src/` hors B1. |
| D4 | 22 `dossier / "<fichier>"` (17 noms) dans les nouveaux modules codex = sorties paramétrées, hors référentiel. |

### 6.2 Plan proposé (aucune de ces actions n'a été exécutée ici)

**Étape 1 — boucher les trous du filet avant de corriger le code** (sinon la correction n'est pas protégée).
1. `scripts/verifier_chemins.py`, contrôle 1 : accepter `parents?\s*\[[^\]]*\]\s*/` en plus de `parent\s*/`, pour couvrir `parents[N] / "data"` (cas A1, B1).
2. Contrôle 3 idiome : élargir la liste d'alias à `ROOT`, `BASE_DIR`, `DOSSIER`, `DATA_PATH` (cas A2, A3).
3. Contrôle 2 : au lieu de dériver la liste seulement de `paths.py`, **inverser la charge de la preuve** — signaler tout `DATA_DIR / "<nom>"` de `src/` dont le nom n'est pas déclaré dans `paths.py` (cas C1). C'est la seule façon de faire respecter §6 ; aujourd'hui le filet est aveugle par construction.
4. Ajouter un contrôle « nom écrit deux fois dans `src/` » pour attraper C2 mécaniquement.

**Étape 2 — corriger les formes de chemin (A, B).**
- A1 : **supprimer** la ligne 35 (alias mort, prouvé par `grep`) — un fichier de moins, pas un import de plus.
- A2 : `from src.infrastructure.paths import REVERSAL_PROFILES` puis `OUT = REVERSAL_PROFILES`.
- A3 : soit déclarer `RADAR_SEEN2_STATE = DATA_DIR / "radar_seen2_state.json"` dans `paths.py` et importer, soit renommer le fichier pour retomber sur `RADAR_SEEN_STATE` (à décider après avoir vérifié s'il y a réellement deux états distincts).
- B1 : créer dans `paths.py` une constante dédiée (ex. `ARCHIVES_PRIVEES_DIR = RACINE / "validation-privee-20261214" / "spec" / "archives"`), l'importer dans `archives_brvm.py`, et **inscrire le dossier dans `.gitignore`** (aujourd'hui l'exclusion n'existe que dans `.git/info/exclude`, donc perdue). Décider aussi, avec LEO, si `src/` doit dépendre d'un dossier privé non versionné — **[HYPOTHÈSE]** un dossier de sortie d'archives devrait plutôt venir d'un paramètre que d'un chemin calculé.

**Étape 3 — résorber C (au fil de l'eau, non bloquant).**
- Ajouter les 13 constantes manquantes à `paths.py` et remplacer `DATA_DIR / "<nom>"` par l'import (§6 : « ajouter un fichier = ajouter sa constante, puis `import` »). Priorité au doublon C2 (`titres_inactifs.json`), seul cas où un renommage casse aujourd'hui de façon silencieuse.
- Les `chemin_data("…")` (préparation, challenge_validateur, backtest, main, filtre_prix) peuvent rester : c'est le style que `paths.py` documente comme acceptable.

**Étape 4 — garde-fous.**
- Un test qui vérifie `paths.verifier()` (fonction déjà présente, jamais bloquante) + un test qui interdit à `src/` tout `DATA_DIR / "littéral"` hors `paths.py` : c'est le test manquant qui empêche C de reviendre.
- Mettre à jour `docs/architecture.md` §6 pour dire que le contrôle 2 ne voit que les noms déclarés — ou, mieux, appliquer l'étape 1-3 pour que la règle écrite soit vraie.

**Ordre recommandé** : Étape 1 (filet) → A1/A2/B1 → CI verte → C2 → le reste. Les étapes 1-2 tiennent en une seule revue ; aucune ne touche au comportement de trading (chemins seulement).

---

## Annexe — commandes reproductibles

```bash
# 1. filet sur main
PYTHONPATH="C:/Users/LEO/projects/Bridge Bank" python scripts/verifier_chemins.py --strict

# 2. filet sur codex sans checkout
S="C:/Users/LEO/AppData/Local/hermes/cache/scratch/codex_export_20261222"
git archive codex/fiabilisation | tar -x -C "$S"
cd "$S" && PYTHONPATH="$S" python scripts/verifier_chemins.py --strict
PYTHONPATH="$S" python scripts/auditer_constantes.py --comparer
PYTHONPATH="$S" python scripts/verifier_configuration.py   # exit 1 = artefact (pas de .git)

# 3. imports des 5 modules corrigés (depuis l'export)
PYTHONPATH="$S" python -c "import src.backtesting.entrees_spec, src.backtesting.filtre_prix, \
src.backtesting.horizons, src.backtesting.variantes, src.collecte.enrichissement_spec; print('OK')"

# 4. hook complet, sans push et sans contournement
git hook run pre-push < /dev/null

# 5. preuve des corrections fe231b2
git show --stat fe231b2
git show codex/fiabilisation:src/backtesting/entrees_spec.py | sed -n '146p;286p'

# 6. inventaire des noms hors paths.py (remplace DATA_DIR/chemin_data/<dossier> selon l'idiome)
grep -rn 'DATA_DIR */' src/ --include=*.py
grep -rn 'chemin_data(' src/ --include=*.py

# 7. angles morts
grep -n 'parents\[1\] */ *"data"' scripts/madis_feed.py
grep -n 'ROOT / "data"' scripts/export_reversal_profiles.py scripts/radar_new_codes.py
git show codex/fiabilisation:src/collecte/archives_brvm.py | sed -n '26p'
git ls-files validation-privee-20261214 | wc -l          # 0
git check-ignore -v validation-privee-20261214           # .git/info/exclude (local)
```

*Rapport produit sans modification du dépôt hors ce fichier ; aucun commit, aucune branche, aucun contournement de hook.*
