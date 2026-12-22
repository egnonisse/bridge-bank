# PHASE 3 — Conception du mécanisme de sauvegarde (backup)

Session du 22/12/2026 · **LECTURE SEULE** : ce document est le seul fichier écrit par cette phase.
Aucun commit, aucun push, aucune branche créée, aucun `git_backup.py` modifié.
Les mécanismes décrits sont **testés en bac à sable** (dépôts jetables hors du dépôt Bridge Bank,
sous `%LOCALAPPDATA%\hermes\cache\scratch\sb_git`) — pas dans le dépôt.

---

## 1. Résumé

Le garde-fou du 22/12 (`git branch --show-current != main → exit 1`, puis `git push --no-verify
origin main`) **supprime le symptôme, pas la cause**. La cause est que le mécanisme de sauvegarde
**utilise la branche de travail comme destination** : il écrit dans l'index, l'arbre et l'historique
du dépôt que le développeur (ou l'agent) est en train d'utiliser. Tant que ce sera vrai, il faudra
un garde-fou de plus à chaque fois qu'un nouvel invariant sera violé.

La conception retenue **change la nature de la sauvegarde** :

> une sauvegarde n'est pas un `commit` sur une branche — c'est **un objet Git immuable produit à
> côté** (index temporaire → arbre → *commit* détaché, **aucune ref locale touchée**), puis
> **poussé vers une destination explicite et dédiée** (`refs/heads/sauvegarde/etat-travail`) et
> **exporté en bundle horodaté hors dépôt** avec un manifeste SHA-256.

Conséquences directes, toutes vérifiées en bac à sable :

| Avant | Après |
|---|---|
| n'importe quelle branche courante = destination | destination **nommée** dans le code et contrôlée au démarrage, jamais déduite de l'état du dépôt |
| `git add -A` → **index réel modifié** | `GIT_INDEX_FILE=<temporaire>` → l'index réel n'est **jamais** touché |
| commit dans l'historique de `main` (historique pollué de « backup automatique ») | commit **orphelin** (aucune ref), poussé vers une ref de sauvegarde dédiée → `main` reste lisible |
| interdit sur branche de dev / HEAD détaché | **fonctionne partout**, sans changer de branche (la branche de travail n'est plus une donnée du problème) |
| erreur → on ne sait pas où ça a atterri | erreur → **arrêt explicite, code de sortie dédié, aucune écriture** |

Le poste de travail n'est **jamais** modifié silencieusement : ni branche, ni HEAD, ni index, ni
copie de travail, ni `.git/config`. C'est la contrainte de LEO, et elle est tenue par construction,
pas par un contrôle post-hoc.

---

## 2. Constats vérifiés (FAITS) — état du dépôt au 22/12/2026

### 2.1 Dépôt et script

| # | Fait | Preuve |
|---|---|---|
| F1 | Branche courante `main`, HEAD `777f80b`, `origin/main` = `777f80b`, upstream de `main` = `origin/main` | `git branch -vv`, `git rev-parse --abbrev-ref main@{upstream}` |
| F2 | Remote unique : `origin` = `https://github.com/egnonisse/bridge-bank.git` (HTTPS) | `git remote -v` |
| F3 | Un seul espace de travail déclaré : `C:/Users/LEO/projects/Bridge Bank 777f80b [main]` | `git worktree list` |
| F4 | `git version 2.56.1.windows.1` ; `core.hooksPath = .githooks` (relatif) ; `.githooks/pre-push` présent | `git config core.hooksPath`, `ls .githooks` |
| F5 | **518 fichiers suivis**, **17 004 329 octets** de contenu suivi (≈ 17 Mo) ; `.git` = **131 Mo** ; pas de `.gitattributes` | `git ls-files`, `wc -c`, `du` |
| F6 | `.env` **existe** dans le dépôt (94 octets) et est **ignoré** par `.gitignore` → absent de l'arbre git | `ls -la .env`, `.gitignore` ligne 2 |
| F7 | 3 fichiers non suivis non ignorés au moment de l'audit (livrables des autres phases dans `audit/remediation_20261222/`) | `git status --porcelain -uall` |
| F8 | Script actuel : garde-fou `branche != "main" → exit 1` (l. 25-32), `git add -A -- . :(exclude)audit` (l. 39), `git commit` sur la branche courante (l. 45), `git push --no-verify origin main` (l. 51) | `scripts/git_backup.py`, 61 lignes |
| F9 | `git branch --show-current` renvoie une chaîne **vide** en HEAD détaché → le garde-fou actuel diffère la sauvegarde par accident (comportement non voulu, non testé) | bac à sable |
| F10 | L'incident : `1f59ebb` « backup automatique — 69 fichier(s) » est atteignable depuis `codex/fiabilisation` | `git branch -a --contains 1f59ebb` |

### 2.2 Cron

| # | Fait | Preuve |
|---|---|---|
| F11 | Cron `c3a1b9de4df9` « BridgeBank backup git hebdo » : `0 9 * * 0`, `no_agent: true`, `enabled: false`, `state: paused` (22/12 15:31), prochain passage `2026-12-27T09:00:00Z`, 17 exécutions passées | `%LOCALAPPDATA%/hermes/cron/jobs.json` |
| F12 | Dernier run 20/12 10:08 : `last_status: error`, message = `'codex/fiabilisation' has no upstream branch` + **traceback Python** | idem |
| F13 | Le wrapper `bridgebank_backup.py` fait `subprocess.run([...], check=True)` → toute sortie ≠ 0 remonte en **traceback** dans `last_error` (inlisible) | l. 53 du wrapper + F12 |
| F14 | Le wrapper est un artefact : source versionnée `scripts/cron/bridgebank_backup.py`, copie installée produite par `scripts/cron/installer.py` (bloc commun **vérifié par `tests/test_wrappers_cron.py`** — les 6 blocs doivent rester identiques) | `tests/test_wrappers_cron.py` l. 33-48 |
| F15 | `test_les_cibles_des_lanceurs_existent` exige qu'un fichier `scripts/<nom>.py` référencé par le wrapper **existe** → garder le point d'entrée `scripts/git_backup.py` | l. 51-61 du test |

### 2.3 Sauvegardes existantes hors dépôt

| # | Fait |
|---|---|
| F16 | `C:\Users\LEO\projects\bridge-bank-snapshots\bridge-bank-20261222-avant-remediation.bundle` — 31,9 Mo, SHA-256 `38beff03…` |
| F17 | `D:\PROJETS\bridge-bank-2026-10-09.bundle` — 27,1 Mo (filet de la session du 09/10, documenté dans `docs/architecture.md` §9) |

### 2.4 Credential (documenté, non revérifié ici)

| # | Fait | Source |
|---|---|---|
| F18 | Le credential git **par défaut** du poste appartient à `aiwatch-ci`, sans droit sur ce dépôt ; le jeton `egnonisse` (fine-grained, **expiration 07/01/2027**) vit dans le `.env` Hermes ; le dépôt est privé ; GitHub refuse protections de branche et rulesets sur un compte gratuit (403) | `docs/architecture.md` §9 (l. 337-382) |

### 2.5 Mécanismes testés en bac à sable (dépôts jetables, hors Bridge Bank)

| # | Mécanisme | Résultat |
|---|---|---|
| M1 | `GIT_INDEX_FILE=<tmp>` + `read-tree HEAD` + `add -A` + `write-tree` + `commit-tree` | branche inchangée, HEAD inchangé, **`git status` strictement identique avant/après** ; la capture contient les modifications suivies, les **nouveaux fichiers non suivis**, et les **suppressions** ; les fichiers ignorés ne sont **pas** capturés |
| M2 | Objets produits | **inaccessibles** (`git fsck --unreachable` les liste), aucune ref ne les porte → invisibles pour `git branch`, `git status`, `git log` |
| M3 | `git stash create` | **n'inclut pas les fichiers non suivis** (pas de 3ᵉ parent) et le status reste inchangé → **insuffisant** pour ce dépôt (F7) |
| M4 | `git push --no-verify origin <sha>:refs/heads/sauvegarde/etat-travail` | fonctionne depuis une copie de travail **sale**, sur **n'importe quelle branche** ; 2ᵉ envoi = **fast-forward** ; `main` du distant non touchée |
| M5 | Snapshot à **2 parents** (`-p <snapshot précédent> -p HEAD`) | fast-forward de la chaîne, `git log --first-parent` lisible, provenance du HEAD d'origine conservée dans le 2ᵉ parent |
| M6 | Push d'une base obsolète | **refusé** (non-fast-forward), y compris avec `--force-with-lease=<ancien sha>` → détection de divergence **gratuite** |
| M7 | `git bundle create f.bundle <sha>` | **échec** : « Refusing to create empty bundle » ; la forme `sha:ref` est refusée aussi. Il faut une **ref** (`git update-ref refs/sauvegarde/etat-travail <sha>` puis `git bundle create f.bundle refs/sauvegarde/etat-travail`) → OK, « The bundle records a complete history » |
| M8 | `refs/sauvegarde/*` locale | **n'apparaît ni dans `git branch` ni dans `git status`** |
| M9 | Restauration depuis le bundle | `git clone <bundle>` **échoue** (« cloned an empty repository » : pas de HEAD dans le bundle). Forme qui marche et **testée** : `git init` → `git fetch <bundle> refs/sauvegarde/etat-travail:refs/heads/restauree` → `git checkout restauree` → **arbre restauré identique** (même SHA d'arbre), fichiers non suivis compris |
| M10 | Idempotence | deux captures sans changement → **même SHA d'arbre**, **SHA de commit différents** (horodatage) → l'idempotence se juge sur **l'arbre**, pas sur le commit |
| M11 | Worktree dédié (`git worktree add --detach C:/…)` | le dépôt principal reste intact… **mais le worktree est un checkout** : il ne contient **pas** le travail non commité (fichier suivi = version HEAD, `.env` et fichiers non suivis absents) → il faudrait **copier** 17 Mo à chaque passage |
| M12 | Worktree sur une branche déjà checkoutée ailleurs | **refus** : `'main' is already used by worktree at …` |
| M13 | Worktree créé avec un **chemin MSYS** (`/c/Users/…`) passé à `git.exe` | worktree **cassé** (gitfile → `C:/c/Users/…`). Piège Windows/git-bash réel |
| M14 | `core.hooksPath` relatif vu depuis un worktree | résolu en `.githooks/pre-push` : si le worktree ne contient pas `.githooks`, le crochet **ne tourne pas** |
| M15 | `core.autocrlf=true` (global) | `sha256` des **octets disque** ≠ hash du blob git (normalisation CRLF) → l'intégrité doit se déclarer au niveau **arbre Git**, et les octets disque à part |

### 2.6 NON TROUVÉ / non mesuré (ne rien inventer)

- **Taille exacte de `data/` et `.venv`** : `du` a expiré deux fois (antivirus/volume) → non mesurée.
- **Comportement de GitHub** pour un push vers une ref hors `refs/heads/*` ou `refs/tags/*` (p. ex.
  `refs/sauvegarde/*` sur le distant) : **non testé**, aucun push autorisé ici. La conception reste
  donc dans `refs/heads/…` (namespace accepté par GitHub à coup sûr) — **hypothèse : c'est le seul
  namespace non-head/non-tag accepté, à vérifier à l'implémentation**.
- **Credential effectivement utilisé aujourd'hui par le cron** : non revérifié (F18 est documentaire).
- **Fichier verrouillé par un autre processus pendant la capture** (Windows) : non testé.
- **Volume/coût de la chaîne de snapshots sur le distant** : non mesuré.

---

## 3. Options comparées (contexte Windows + git-gui/git-bash, dépôt de 518 fichiers / 17 Mo)

Cinq options, dont le statu quo corrigé (pour mémoire).

### Option 1 — Espace de travail Git dédié (`git worktree add`) au backup

Le script possède son propre worktree (p. ex. `C:\Users\LEO\projects\bb-backup`), sur une branche
dédiée `sauvegarde/etat-travail`, y **copie** la copie de travail, puis `add -A` + commit + push.

| | |
|---|---|
| **Avantages** | Espace d'index et de HEAD séparé : `main` ne reçoit plus de commit « backup » (ce que LEO reproche au garde-fou actuel). C'est git-natif, inspectable à la main (`git log` dans le worktree). Permet `git gc`/`fsck` cohérents côté sauvegarde. |
| **Inconvénients** | **M11 : un worktree est un checkout, pas une copie de l'état de travail** → il faut *copier* le contenu (17 Mo suivis + ignorés) à chaque passage ; cette copie est un **instantané non atomique** (fenêtre de modification concurrente pendant la copie). **M12** : le worktree doit porter une branche dédiée ou un HEAD détaché (il ne peut pas prendre `main`). Il apparaît dans `git branch` (branche « occupée »), dans `git worktree list`, et laisse un `.git/worktrees/<nom>` dans le dépôt principal — **c'est encore une modification de l'environnement du développeur**. Cycle de vie à gérer : `git worktree prune` si le dossier disparaît, déplacement du dépôt = worktree orphelin. **M13** : chemin MSYS obligatoire → piège de chemin Windows. **M14** : un dossier sans `.githooks` désactive silencieusement les filets. Longueur de chemin Windows (les chemins du dépôt atteignent déjà `scripts/.hermes-tmp.XXXXXX/…`). |
| **Risques** | Copie partielle silencieuse (fichier verrouillé, chemin > 260 car.) ; worktree laissé en état incohérent après interruption ; confusion d'un lecteur qui voit une branche « sauvegarde » en cours de checkout. |
| **Verdict** | **Écarté comme mécanisme principal** : il déplace le problème (l'écriture reste dans le dépôt, et l'état de travail n'est capturé que par une copie). Conservé comme **outil de lecture** optionnel (voir § 4.7). |

### Option 2 — Dépôt miroir séparé (`git clone --mirror` hors dépôt)

Un dépôt nu `bridge-bank-mirror.git` hors du dépôt, alimenté par le cron (`git push --mirror` ou
`git fetch`), éventuellement poussé ensuite vers GitHub.

| | |
|---|---|
| **Avantages** | Indépendance totale du dépôt de travail ; rien n'est écrit dans l'environnement du développeur ; restauration immédiate (`git clone` du miroir) ; détecte et conserve **toutes** les branches, y compris les 4 branches locales non poussées. |
| **Inconvénients** | **Un miroir ne contient que des refs** : il ne sauvegarde **pas** le travail non commité — exactement ce que la sauvegarde hebdomadaire est censée protéger. Il faut donc **d'abord** produire un objet de snapshot (capture), et le miroir n'est que la *destination*. `--mirror` propage aussi les suppressions de refs (risque de perte distante). |
| **Risques** | Illusion de sécurité : « le miroir tourne, donc je suis sauvegardé » alors que 3 jours de travail non commité ne sont nulle part. Un `--mirror` mal cadré peut écraser des refs distantes. |
| **Verdict** | **Retenu comme destination secondaire possible**, jamais comme mécanisme de capture. C'est en fait le rôle que joue déjà le bundle `--all` de la Phase 1. |

### Option 3 — Export vers un stockage privé distinct, hors dépôt

Archive autonome déposée dans `C:\Users\LEO\projects\bridge-bank-snapshots\` (existant, F16) :
**bundle Git** (contenant le snapshot) + **manifeste JSON** (SHA-256, horodatage, nombre de
fichiers, référence du snapshot précédent).

| | |
|---|---|
| **Avantages** | **Zéro écriture dans le dépôt de travail** (hors lecture) ; fonctionne sur branche de dev **et** en HEAD détaché ; capture le travail non commité ; **intégrité vérifiable** (SHA-256 du bundle + `git bundle verify`) ; **idempotence** par égalité d'arbre (M10) ; **rétention** simple (fichiers) ; **restauration testée** (M9) ; survit à la disparition du dépôt local *et* du distant ; c'est déjà la pratique de secours du projet (F16, F17). |
| **Inconvénients** | Ce n'est pas « sur GitHub » : sans second étage, la copie reste sur le même disque (incendie/vol/rançongiciel). Un bundle **complet** pèse ~32 Mo (F16) → la rétention doit borner. `git bundle create` **exige une ref** (M7) → il faut écrire `refs/sauvegarde/etat-travail` dans le dépôt (invisible dans `git branch`/`git status`, M8 — mais c'est une écriture dans `.git`). |
| **Risques** | Croissance disque si la rétention n'est pas appliquée ; bundle orphelin après interruption (à traiter par écriture atomique + détection au passage suivant) ; le bundle n'est pas chiffré. |
| **Verdict** | **Retenu** (étage 2 de la conception). |

### Option 4 — Snapshot sans ref, poussé vers une ref de sauvegarde dédiée (recommandé)

Capture par **index temporaire** (`GIT_INDEX_FILE`) → `write-tree` → `commit-tree` (aucune ref,
aucun HEAD, aucun index réel touché) puis `git push --no-verify origin <sha>:refs/heads/sauvegarde/etat-travail`.

| | |
|---|---|
| **Avantages** | **Aucune modification de l'environnement** : ni branche, ni HEAD, ni index, ni copie de travail (M1, M2) ; **indépendant de la branche de travail** : branche de dev, HEAD détaché, copie de travail sale — même comportement (M4) ; `main` ne reçoit plus jamais de commit « backup » ; **provenance conservée** (2ᵉ parent = HEAD, M5) ; **détection de divergence gratuite** (un autre poste a poussé → push refusé, M6) ; copie **hors machine** (GitHub) ; coût réseau = le delta seulement. |
| **Inconvénients** | Écrit des objets dans `.git/objects` (inaccessibles jusqu'au prochain `gc` — bruit minime, M2) ; la ref de sauvegarde est **visible comme une branche GitHub** ; dépend du **credential** (F18 : cause du prochain échec) ; `push` doit être explicite, jamais `git push origin HEAD`. |
| **Risques** | Le jeton `egnonisse` expire le **07/01/2027** (F18) → panne silencieuse après cette date si rien n'est mis en place ; un futur `merge --all` pourrait mêler la branche de sauvegarde à du code (règle écrite à ajouter) ; croissance de la chaîne sur le distant. |
| **Verdict** | **Retenu** (étage 1 de la conception). |

### Option 5 — Statu quo corrigé (garde-fou `main` uniquement) — écarté

| | |
|---|---|
| **Avantages** | Déjà en place (`69b692e`), zéro travail. |
| **Inconvénients** | **Nécessite que le dépôt soit sur `main`** : le backup de dimanche dernier a échoué précisément parce que le dépôt était sur une branche de dev (F12) → la sauvegarde s'arrête dès qu'un agent travaille, c'est-à-dire au moment où il y a le plus à sauvegarder. En HEAD détaché il diffère par accident (F9). Il continue de **polluer l'historique de `main`** (commits « backup automatique », 69 fichiers dans `1f59ebb`). Il écrit dans l'index **réel** (l. 39) = il modifie l'environnement du développeur (`git status` d'un agent en cours). |
| **Risques** | Un garde-fou de plus chaque fois qu'un nouvel invariant est violé ; l'absence de sauvegarde est silencieuse côté LEO (cron `no_agent`). |
| **Verdict** | **Écarté** — c'est l'objet de la demande de LEO. |

### 3.1 Tableau de synthèse

| Critère | 1. Worktree | 2. Miroir | 3. Stockage hors dépôt | **4. Snapshot + ref dédiée** | 5. Statu quo |
|---|---|---|---|---|---|
| Capture le travail **non commité** | après copie (17 Mo) | **non** | oui | **oui** | oui |
| Écrit dans l'environnement du développeur | **oui** (worktree) | non | ref `refs/sauvegarde/*` | ref `refs/sauvegarde/*` + objets | **oui** (index, HEAD, branche) |
| Fonctionne sur branche de dev | non (refus `main` occupée) | oui | oui | **oui** | **non** |
| Fonctionne en HEAD détaché | oui | oui | oui | **oui** | non (accidentel) |
| `main` reste lisible | oui | oui | oui | **oui** | **non** |
| Copie hors machine | non | non | non (disque local) | **oui** | oui |
| Intégrité vérifiable (SHA-256) | non | non | **oui** | oui (+ bundle) | non |
| Idempotence | arbre | n/a | **arbre** | **arbre** | arbre |
| Détection de divergence | à coder | à coder | n/a | **gratuite** (M6) | non |
| Restauration testée | oui | oui | **oui** (M9) | oui | non |

**Conception retenue : Option 4 (étage 1, copie hors machine) + Option 3 (étage 2, copie locale
bundle + manifeste)** — les deux destinations sont **explicites et obligatoires** ; si l'une est
mal configurée, la sauvegarde **s'arrête** au lieu de deviner.

---

## 4. Conception retenue, détaillée

### 4.1 Vue d'ensemble

```
                    ┌──────────────────────────────────────────────┐
                    │  scripts/git_backup.py  (CLI, mince)         │
                    └───────────────┬──────────────────────────────┘
                                    │
                    ┌───────────────▼──────────────────────────────┐
                    │ scripts/sauvegarde_etat.py  (cœur, testable) │
                    └───────────────┬──────────────────────────────┘
  0. verrou + état-git + destination       (a) (c) (g)
  1. capture  GIT_INDEX_FILE → write-tree → commit-tree      ← aucune ref, aucun HEAD, aucun index réel
  2. contrôle  liste de l'arbre : secrets interdits ?        (e)
  3. idempotence  arbre == dernier arbre ET ref distante == dernier snapshot ?   (f)
  4. push    origin <sha>:refs/heads/sauvegarde/etat-travail  (b) (c)
  5. bundle  refs/sauvegarde/etat-travail → .bundle + .sha256 (d) (g)
  6. manifeste JSON atomique (os.replace)                     (d) (g)
  7. --verifier-restauration : restaure dans un dossier temporaire et compare   (h)
```

### 4.2 (a) Destination explicite

- La destination est **déclarée dans le code**, surchargeable par deux variables d'environnement,
  et **contrôlée avant toute écriture** :
  `BRIDGE_SAUVEGARDE_REF` (défaut `refs/heads/sauvegarde/etat-travail`),
  `BRIDGE_SAUVEGARDE_DOSSIER` (défaut `C:\Users\LEO\projects\bridge-bank-snapshots`).
- **Refus explicite (exit 1)** si : valeur vide ; contient un marqueur de gabarit (`CHANGEME`,
  `A_DEFINIR`, `TODO`, `exemple`) ; la ref ne commence pas par `refs/heads/sauvegarde/` ; la ref
  vaut `refs/heads/main` (ou `master`) ; le dossier de snapshots est **à l'intérieur du dépôt**
  (`Path.resolve().is_relative_to(RACINE)`) ; le remote `origin` est absent (`git remote get-url`).
- Aucun `git push origin HEAD`, aucun `git push origin main`, aucun `git push --all` : le refspec est
  **toujours** construit `f"{sha}:{REF}"` (le SHA est un snapshot, jamais une branche).
- Mode `--verifier-destination` : affiche la destination résolue et **sort sans rien écrire**.

### 4.3 (b) Branche autorisée

Le concept de « branche autorisée » **disparaît** pour la source : la source est *l'état de travail*
(HEAD + index + copie de travail), pas une branche. Ce qui reste autorisé/interdit :

- la **branche de travail** peut être n'importe laquelle, y compris aucune (HEAD détaché) — la
  sauvegarde ne change rien à son état (M1, M4) ;
- la **ref de destination** doit commencer par `refs/heads/sauvegarde/` et ne doit **jamais** être
  `refs/heads/main`, `refs/heads/master`, ni la branche courante ;
- le script **n'exécute aucune de ces commandes** : `git commit`, `git add` (sans
  `GIT_INDEX_FILE`), `git checkout`, `git switch`, `git reset`, `git stash`, `git branch -f`,
  `git clean` — contrôlé par un test d'analyse statique du source (§ 6, T23).
- `audit/` : l'exclusion `:(exclude)audit` d'aujourd'hui n'avait de sens que parce que la
  sauvegarde **committait dans l'historique**. Elle devient une simple option de configuration
  (proposition : **inclure** `audit/` — voir question Q3).

### 4.4 (c) Détection des modifications concurrentes

Trois contrôles, du moins coûteux au plus coûteux, tous **avant** écriture :

1. **Verrou d'exécution** (deux crons, ou un humain + le cron) : fichier `.sauvegarde.lock` créé en
   `O_CREAT|O_EXCL` contenant `pid` + horodatage UTC. Verrou présent et **< 2 h** → **exit 4**, rien
   n'est écrit. Verrou présent et **plus vieux** → **exit 4** avec un message qui dit où est le
   verrou et qu'il faut le supprimer après vérification (`--forcer-verrou` pour le faire sciemment) :
   on ne supprime jamais un verrou en silence.
2. **État du dépôt pendant la capture** : empreinte SHA-256 de `git status --porcelain=v1 -z` relevée
   **avant** et **après** la capture. Différentes → un fichier a changé pendant qu'on le lisait →
   **exit 3** (« état mouvant »), aucun push. (C'est ce qui rend l'absence de copie atomique
   acceptable : on détecte au lieu de supposer.)
3. **Base distante** : la ref distante est lue par `git ls-remote origin <REF>` **avant** le push et
   comparée au `snapshot` enregistré dans le manifeste précédent. Différente → un autre poste a
   poussé → **exit 3**, aucune écriture, aucun `--force`. (M6 : git refuserait de toute façon, mais
   on veut le dire **avant** d'avoir écrit un bundle.)

### 4.5 (d) Intégrité des données

- **Niveau Git** : le snapshot est un commit ; son identité est son SHA. Le manifeste enregistre
  `snapshot`, `arbre` (SHA de l'arbre), `parents`, `fichiers` (nombre), `octets`.
- **Niveau fichier** : pour chaque fichier de l'arbre, `sha256` des **octets disque** (M15 : ce
  n'est **pas** le hash du blob — `core.autocrlf=true` normalise CRLF→LF dans l'objet). Servile
  pour l'audit humain, pas pour l'égalité d'arbre.
- **Niveau bundle** : `git bundle verify` **et** SHA-256 du fichier, écrit dans un `.sha256` voisin
  (convention déjà utilisée dans le dépôt : `data/*.pkl.sha256`) **et** dans le manifeste.
- **Relecture après écriture** : tout fichier produit est relu et re-haché avant d'être déclaré
  valide ; l'écriture du manifeste passe par `.tmp` + `os.replace` (atomique sur Windows).
- **Aucun chiffre inventé** : un hash absent = une erreur (exit 1), jamais une valeur par défaut.

### 4.6 (e) Exclusion des secrets

Trois barrières indépendantes :

1. **`.gitignore`** fait déjà le gros du travail : `.env` est ignoré (F6) et M1 a montré que
   `git add -A` **ne capture pas** les fichiers ignorés.
2. **Liste d'interdits contrôlée sur l'arbre** (barrière de défense, pas de confiance) : après
   `write-tree`, `git ls-tree -r -z --name-only <arbre>` est passé au crible de motifs
   `.env`, `.env.*` (sauf `.env.example`), `*.pem`, `*.key`, `*.p12`, `*.pfx`, `id_rsa*`, `id_ed25519*`,
   `credentials*`, `*token*`, `*secret*`. Un seul fichier touché → **exit 5**, message nommant le
   fichier, **aucun push, aucun bundle**.
3. **Assertion explicite** : `.env` est vérifié **absent** de l'arbre ; sa présence fait échouer la
   sauvegarde (le jour où quelqu'un fera `git add -f .env`, on veut l'apprendre tout de suite).
- Le manifeste ne contient **aucun contenu de fichier**, seulement des chemins et des hashes.
- Corollaire : le `.env` (94 octets) **ne sera pas** dans la sauvegarde distante — voir question Q4.

### 4.7 (f) Idempotence

- Deux captures du même état produisent le **même SHA d'arbre** (M10) mais des SHA de commit
  différents (horodatage) → la comparaison d'idempotence porte sur **l'arbre**.
- Règle : si `arbre == manifeste["arbre"]` **et** `ls-remote(REF) == manifeste["snapshot"]` → **rien
  à faire**, sortie 0, **silence total** (le cron `no_agent` n'envoie alors aucun message — c'est le
  comportement actuel attendu).
- La chaîne ne crée un nouveau commit que si l'arbre change. Un second passage dans la même seconde
  reste idempotent (comparaison d'arbre, pas d'horloge ni de nom de fichier).
- Le nom d'un bundle est horodaté à la seconde ; une collision (deux passages dans la même seconde
  avec modification) est résolue par un suffixe `-2`, `-3` — jamais d'écrasement.

### 4.8 (g) Gestion des interruptions

- **Verrou** libéré dans un `finally` ; un verrou laissé par un processus tué est détecté et
  **signalé** (exit 4) au passage suivant, avec sa date et son pid.
- **Écriture atomique** de tous les artefacts : `<nom>.tmp` → `os.replace` (bundle, manifeste,
  `.sha256`). Un `.tmp` résiduel est supprimé au démarrage (et signalé dans le journal).
- **Ordre d'écriture** : (1) push de la ref distante, (2) bundle, (3) `.sha256`, (4) manifeste.
  Le manifeste est écrit **en dernier** : il est le point de commit de la transaction. Un bundle
  sans manifeste = état incohérent → au passage suivant, un bundle plus récent que le manifeste est
  **conservé** mais **signalé** (« snapshot non enregistré »), et la capture est refaite (le travail
  n'est jamais perdu : la ref distante, elle, a déjà le bon snapshot).
- **Index temporaire** créé dans le dossier d'état (hors dépôt) et supprimé en `finally` — pas de
  `git status` bloqué par un `index.lock` fantôme.
- **Journal** : une ligne JSON par exécution dans `journal_sauvegardes.jsonl` (horodatage, code de
  sortie, arbre, snapshot, durées) — l'historique des échecs devient lisible, ce que le traceback du
  cron ne permet pas (F12, F13).

### 4.9 (h) Restauration effective testée

- **Mode `--verifier-restauration`** (utilisable à la main, et une fois par test) :
  1. lit le dernier manifeste ;
  2. crée un dossier temporaire **hors du dépôt** ;
  3. `git init` puis `git fetch <bundle> refs/sauvegarde/etat-travail:refs/heads/restauree` puis
     `git checkout restauree` (**forme testée en M9** ; `git clone <bundle>` **ne marche pas**, M9) ;
  4. compare `git rev-parse HEAD^{tree}` au `arbre` du manifeste et le nombre de fichiers ;
  5. supprime le dossier temporaire, imprimé en une ligne `✓ restauration vérifiée (N fichiers)` ou
     **exit 6**.
- **Procédure manuelle documentée** (à mettre dans `docs/architecture.md` §9) : `git init` + `fetch`
  du bundle, ou `git fetch origin refs/heads/sauvegarde/etat-travail` depuis le distant, puis
  `git checkout` / copie des fichiers voulus.
- **Limite assumée** : la comparaison porte sur **l'arbre Git**, pas sur les octets disque (M15) —
  une restauration réapplique les filtres CRLF, donc un fichier peut revenir avec des fins de ligne
  différentes de l'original. Pour une restauration **à l'octet près**, il faudrait une archive ZIP
  en plus (hors périmètre, voir § 8).

### 4.10 Pseudo-code

```python
# scripts/sauvegarde_etat.py  (cœur — importable par les tests, aucune écriture hors destinations)
from __future__ import annotations
import hashlib, json, os, subprocess, sys, tempfile, time
from datetime import datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
REF = os.environ.get("BRIDGE_SAUVEGARDE_REF", "refs/heads/sauvegarde/etat-travail")
DOSSIER = Path(os.environ.get("BRIDGE_SAUVEGARDE_DOSSIER",
                              r"C:\Users\LEO\projects\bridge-bank-snapshots"))
REMOTE = "origin"
VERROU, MANIFESTE, JOURNAL = DOSSIER / ".sauvegarde.lock", DOSSIER / "manifeste.json", DOSSIER / "journal.jsonl"
RETENTION_BUNDLES = 8
MARQUEURS_GABARIT = ("CHANGEME", "A_DEFINIR", "TODO", "exemple", "<", ">")
INTERDITS = (".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "id_ed25519*",
             "credentials*", "*token*", "*secret*")
TOLERES = (".env.example",)

class Arret(Exception):            # arrêt explicite : porte le code de sortie ET le message
    def __init__(self, code: int, message: str): ...

def git(*args, env=None, check=True) -> str:                  # toujours cwd=RACINE, timeout=300
    ...

def valider_destination() -> tuple[str, Path]:                 # (a)
    if not REF.startswith("refs/heads/sauvegarde/"): Arret(1, f"ref de sauvegarde invalide : {REF}")
    if REF in ("refs/heads/main", "refs/heads/master"): Arret(1, "la sauvegarde n'écrit jamais dans main")
    if git("branch", "--show-current").strip() and REF == f"refs/heads/{git('branch','--show-current').strip()}":
        Arret(1, "la ref de sauvegarde est la branche de travail courante")
    if any(m in str(DOSSIER).upper() for m in MARQUEURS_GABARIT): Arret(1, "dossier de sauvegarde non configuré")
    if DOSSIER.resolve().is_relative_to(RACINE): Arret(1, "le dossier de sauvegarde est DANS le dépôt")
    if not git("remote", "get-url", REMOTE): Arret(1, f"remote {REMOTE} absent")
    DOSSIER.mkdir(parents=True, exist_ok=True)
    return REF, DOSSIER

def prendre_verrou() -> Path:                                  # (c) (g)
    try: fd = os.open(VERROU, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        Arret(4, f"verrou présent ({VERROU}) — une autre sauvegarde tourne, ou il est périmé : "
                 f"vérifier puis supprimer le fichier")
    os.write(fd, f"{os.getpid()} {datetime.now(timezone.utc).isoformat()}".encode()); os.close(fd)
    return VERROU

def empreinte_etat() -> str:                                   # (c)
    return hashlib.sha256(git("status", "--porcelain=v1", "-z").encode()).hexdigest()

def capturer(index: Path) -> dict:                             # (f) cœur : AUCUNE ref, AUCUN index réel
    env = {"GIT_INDEX_FILE": str(index)}
    head = git("rev-parse", "--verify", "HEAD", check=False).strip()   # vide si dépôt vide
    git("read-tree", head or "--empty", env=env)
    git("add", "-A", "--", ".", *([] if INCLURE_AUDIT else [":(exclude)audit"]), env=env)
    arbre = git("write-tree", env=env).strip()
    liste = git("ls-tree", "-r", "-z", "--long", arbre).split("\0")     # -z : noms FR/espaces sûrs
    return {"arbre": arbre, "head": head, "fichiers": len([l for l in liste if l]),
            "octets": sum(int(l.split()[3]) for l in liste if l)}

def controler_secrets(arbre: str) -> None:                     # (e)
    noms = [n for n in git("ls-tree", "-r", "-z", "--name-only", arbre).split("\0") if n]
    fautifs = [n for n in noms if any(fnmatch(n, m) for m in INTERDITS) and not any(fnmatch(n, t) for t in TOLERES)]
    if fautifs: Arret(5, "fichiers interdits dans la sauvegarde : " + ", ".join(fautifs))
    if ".env" in noms: Arret(5, ".env est dans l'arbre à sauvegarder — sauvegarde refusée")

def snapshot_connu() -> tuple[str | None, str | None]:         # (f) (c)→ manifeste précédent + ref distante
    m = json.loads(MANIFESTE.read_text(encoding="utf-8")) if MANIFESTE.exists() else {}
    distante = git("ls-remote", REMOTE, REF).split("\t")[0].strip()
    return m.get("snapshot"), m.get("arbre"), distante

def creer_snapshot(arbre: str, parent: str, head: str) -> str: # (b) 2 parents = chaîne + provenance
    msg = f"sauvegarde: etat de travail {datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}"
    return git("commit-tree", arbre, "-p", parent, "-p", head, "-m", msg).strip()

def pousser(sha: str) -> None:                                 # (a) (c) refspec EXPLICITE, jamais de force
    r = git("push", "--no-verify", REMOTE, f"{sha}:{REF}", check=False, capture=True)
    if r.returncode != 0:
        if "non-fast-forward" in r.stderr or "fetch first" in r.stderr or "up to date" not in r.stderr:
            Arret(3, "ref distante divergente — AUCUNE écriture, aucun --force : " + r.stderr[-300:])
        Arret(1, "push refusé : " + r.stderr[-300:])

def exporter_bundle(sha: str, dossier: Path) -> tuple[Path, str]:   # (d) (g)
    git("update-ref", "refs/sauvegarde/etat-travail", sha)        # ref locale : ni branch ni status (M8)
    horo = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    final = dossier / f"sauvegarde-etat-{horo}.bundle"; i = 2
    while final.exists(): final = dossier / f"sauvegarde-etat-{horo}-{i}.bundle"; i += 1
    tmp = final.with_suffix(".bundle.tmp")
    git("bundle", "create", str(tmp), "refs/sauvegarde/etat-travail")
    git("bundle", "verify", str(tmp))
    os.replace(tmp, final)                                        # atomique
    sha256 = hashlib.sha256(final.read_bytes()).hexdigest()
    (final.with_suffix(".bundle.sha256")).write_text(f"{sha256}  {final.name}\n", encoding="utf-8")
    return final, sha256

def ecrire_manifeste(doc: dict) -> None:                        # (d) (g)
    tmp = MANIFESTE.with_suffix(".json.tmp"); tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, MANIFESTE)

def verifier_restauration() -> None:                            # (h) procédure testée (M9)
    doc = json.loads(MANIFESTE.read_text(encoding="utf-8"))
    bundle = DOSSIER / doc["bundle"]
    with tempfile.TemporaryDirectory(prefix="resto-") as d:      # HORS du dépôt
        git("-C", d, "init", "-q")  # (helper : git avec cwd=Path(d))
        git("-C", d, "fetch", str(bundle), "refs/sauvegarde/etat-travail:refs/heads/restauree")
        git("-C", d, "checkout", "-q", "restauree")
        arbre = git("-C", d, "rev-parse", "HEAD^{tree}").strip()
        if arbre != doc["arbre"]: Arret(6, f"restauration incohérente : {arbre} != {doc['arbre']}")
    print(f"✓ restauration vérifiée ({doc['fichiers']} fichiers)")

def main(argv) -> int:                                          # orchestration + journal + finally
    try:
        prendre_verrou()
        ref, dossier = valider_destination()
        avant = empreinte_etat()
        with tempfile.TemporaryDirectory(prefix="idx-") as t:
            cap = capturer(Path(t) / "index")
        if cap["fichiers"] == 0: Arret(1, "aucun fichier capturé — dépôt vide ou configuration fausse")
        controler_secrets(cap["arbre"])
        if empreinte_etat() != avant: Arret(3, "état de travail modifié pendant la capture — réessayer")
        prec_sha, prec_arbre, distante = snapshot_connu()
        if prec_arbre == cap["arbre"] and distante == prec_sha: return 0        # idempotence, silence
        if prec_sha and distante and distante != prec_sha:
            Arret(3, "la ref distante a bougé depuis le dernier snapshot — aucun écrasement")
        parent = distante or prec_sha or cap["head"]
        sha = creer_snapshot(cap["arbre"], parent, cap["head"])
        pousser(sha)
        bundle, sha256 = exporter_bundle(sha, dossier)
        ecrire_manifeste({"horodatage": ..., "arbre": cap["arbre"], "snapshot": sha, "parent": parent,
                          "head": cap["head"], "branche": git("branch","--show-current").strip() or None,
                          "fichiers": cap["fichiers"], "octets": cap["octets"],
                          "bundle": bundle.name, "bundle_sha256": sha256, "ref": REF, "remote": REMOTE})
        rotation(dossier, RETENTION_BUNDLES)
        print(f"✓ sauvegarde : {cap['fichiers']} fichiers → {REF} + {bundle.name}")
        return 0
    except Arret as e:
        print(f"⚠️ Sauvegarde Bridge Bank ARRÊTÉE (code {e.code}) : {e.message}")
        return e.code
    finally:
        journaliser(); liberer_verrou()
```

### 4.11 Codes de sortie (contrat avec le cron)

| Code | Signification | Effet attendu |
|---|---|---|
| 0 | sauvegarde faite **ou** rien à sauvegarder (idempotence) | silence si rien à faire ; une ligne sinon |
| 1 | destination invalide / configuration / dépôt vide | message explicite, **aucune écriture** |
| 2 | dépôt introuvable | déjà géré par le bloc commun du wrapper (F14) |
| 3 | divergence ou état mouvant — **aucune écriture** | message explicite |
| 4 | verrou présent | message + chemin du verrou |
| 5 | secret détecté | message nommant le fichier |
| 6 | restauration de contrôle incohérente | message + hashes |

Règle de LEO traduite en invariant : **tout chemin qui n'est pas explicitement nommé et validé
n'est jamais écrit** — il n'y a aucun `else` qui retombe sur « la branche courante ».

---

## 5. Matrice de tests requise

`tests/test_sauvegarde_etat.py` — fixtures : dépôt temporaire créé par `git init` dans `tmp_path`
(`user.email`/`user.name` locaux), **remote nu local** `git init --bare` ajouté comme `origin`,
dossier de snapshots dans `tmp_path`. Aucun test ne touche le vrai dépôt.

| # | Situation | Attendu |
|---|---|---|
| T1 | `main`, copie de travail **propre**, aucun changement depuis le dernier snapshot | exit 0, **sortie vide**, aucun commit, aucun bundle |
| T2 | `main` + 1 fichier **modifié non commité** | snapshot créé ; `arbre` contient la modification ; **`main` reste à son SHA** (aucun commit sur `main`) |
| T3 | **Branche de développement** (`codex/xxx`) + fichier non suivi | snapshot créé ; **HEAD et SHA de la branche inchangés** ; `git branch` inchangé ; `git status` inchangé |
| T4 | **HEAD détaché** (copie propre) | snapshot créé ; HEAD toujours détaché au même SHA ; aucune branche créée |
| T5 | **HEAD détaché + copie sale** | idem T4 + la modification est dans l'arbre ; `parent` = SHA détaché |
| T6 | Modifications **indexées** (`git add`) **et** non indexées | les deux sont dans l'arbre |
| T7 | Fichier **supprimé** du disque | absent de l'arbre ; `git diff HEAD <arbre>` montre la suppression |
| T8 | Fichier **non suivi non ignoré** | présent dans l'arbre (F7 : cas réel des livrables d'audit) |
| T9 | `.env` (ignoré) présent dans la copie de travail | **absent de l'arbre** ; sauvegarde normale (exit 0) |
| T10 | `.env` **forcé dans l'index** (`git add -f .env`) | **exit 5**, aucun push, aucun bundle |
| T11 | Fichier `*.pem` non ignoré | **exit 5**, message nommant le fichier |
| T12 | **Deuxième passage** sans modification (T2 rejoué) | **idempotence** : même `arbre`, **aucun nouveau commit**, aucun nouveau bundle, sortie vide |
| T13 | Modification entre deux passages | nouveau snapshot ; chaîne de 2 commits ; **fast-forward** accepté ; `log --first-parent` lisible ; 2ᵉ parent = HEAD |
| T14 | Un autre poste a poussé sur la ref de sauvegarde | **exit 3**, **aucune écriture** (ni push, ni bundle), message de divergence |
| T15 | Fichier modifié **pendant** la capture (simulé par un hook de test) | **exit 3** (« état mouvant »), aucune écriture |
| T16 | Verrou présent, daté de < 2 h | **exit 4**, message avec le chemin du verrou |
| T17 | Verrou présent, daté de > 2 h | **exit 4** (pas de suppression silencieuse) ; `--forcer-verrou` fonctionne |
| T18 | `BRIDGE_SAUVEGARDE_REF=refs/heads/main` | **exit 1**, aucune écriture |
| T19 | `BRIDGE_SAUVEGARDE_REF=refs/heads/<branche courante>` | **exit 1** |
| T20 | `BRIDGE_SAUVEGARDE_DOSSIER` pointant **dans** le dépôt | **exit 1** |
| T21 | Valeur de configuration vide / marqueur de gabarit | **exit 1** |
| T22 | Dépôt vide (aucun commit) | **exit 1**, message explicite (pas de traceback) |
| T23 | **Analyse statique** du source : interdiction de `git commit`, `git add` sans `GIT_INDEX_FILE`, `checkout`, `switch`, `reset`, `stash`, `clean`, `push --force`, `push origin HEAD`, `push origin main` | aucun de ces motifs dans `git_backup.py` + `sauvegarde_etat.py` |
| T24 | Bundle produit | `git bundle verify` OK ; SHA-256 du fichier == `.sha256` == manifeste |
| T25 | `--verifier-restauration` sur le dernier snapshot | **arbre restauré == arbre du manifeste** ; sortie `✓` ; dossier temporaire supprimé |
| T26 | Interruption simulée après le bundle, avant le manifeste | relance : pas de perte, bundle non enregistré **signalé**, nouvelle capture cohérente |
| T27 | Noms de fichiers avec **espaces et accents** (FR) | capturés et listés sans corruption (`ls-tree -z`) |
| T28 | Deux passages dans la **même seconde** avec modification | deux bundles distincts, aucun écrasement |
| T29 | Fichier ignoré volumineux (`data/x.pkl`) et dossier `.hermes-tmp.*` | **absents** de l'arbre |
| T30 | Fichiers texte LF sur disque (`core.autocrlf=true`) | `arbre` stable entre deux captures ; `sha256` disque consigné ≠ hash blob, **sans** faire échouer l'idempotence |
| T31 | Wrapper : sortie ≠ 0 du script | le cron reçoit un **message court**, pas un traceback (F12/F13) |
| T32 | `tests/test_wrappers_cron.py` après retouche | **les 6 blocs communs restent identiques** ; `"scripts" / "git_backup.py"` existe (F14, F15) |

Les quatre situations exigées par LEO sont couvertes par **T2/T3/T4/T5** (+ T6, T7 pour les
modifications non commitées).

---

## 6. Plan de patch précis (à implémenter par le parent après validation de LEO)

| Fichier | Action | Détail |
|---|---|---|
| `scripts/sauvegarde_etat.py` | **CRÉER** (~250 lignes) | Cœur : `valider_destination`, `prendre_verrou`, `empreinte_etat`, `capturer`, `controler_secrets`, `snapshot_connu`, `creer_snapshot`, `pousser`, `exporter_bundle`, `ecrire_manifeste`, `verifier_restauration`, `rotation`, `journaliser`. Constantes de destination en tête (surchargeables par `BRIDGE_SAUVEGARDE_REF` / `BRIDGE_SAUVEGARDE_DOSSIER`). Aucune importation de `src/` (le script doit fonctionner dépôt cassé). |
| `scripts/git_backup.py` | **RÉÉCRIRE** (mince, ~60 lignes) | CLI `argparse` : `--verifier-destination`, `--verifier-restauration`, `--forcer-verrou`, `--simulation`. Appelle le module, traduit `Arret` en code de sortie + **une seule ligne** de message. **Conserver le nom du fichier** : `tests/test_wrappers_cron.py` l'exige (F15). |
| `scripts/cron/bridgebank_backup.py` | **RETOUCHER hors bloc commun** (ligne 48 et suivantes **uniquement**) | Remplacer `subprocess.run([...], check=True)` par une exécution qui relaie `stdout`/`stderr` et **propage le code de sortie** sans traceback. **Interdit** de toucher au bloc `# ==== bloc commun … fin du bloc commun ====` (F14). |
| `tests/test_sauvegarde_etat.py` | **CRÉER** | Matrice § 5 (T1-T31). Fixtures `depot(tmp_path)` et `remote_nu(tmp_path)` ; `monkeypatch` sur les variables d'environnement. |
| `docs/architecture.md` §9 | **MODIFIER** | Remplacer « `scripts/git_backup.py` fait `git add -A` chaque dimanche 09h » (l. 333-335) par : la nouvelle règle, la ref `refs/heads/sauvegarde/etat-travail` (« **ne jamais fusionner** »), l'emplacement des bundles, la **procédure de restauration** (M9), et la note credential (F18). |
| `audit/remediation_20261222/REGISTRE.md` | **à faire par le parent** | Cocher la phase 3 avec le test de non-régression = `pytest tests/test_sauvegarde_etat.py`. |
| *(exécution)* | `python scripts/cron/installer.py` puis `--verifier` | La copie installée du wrapper doit être régénérée après retouche (F14). |

**Ordre conseillé** : module → CLI → tests (T1-T32) → `pytest` → wrapper → `installer.py --verifier`
→ doc → **puis seulement** réactiver le cron (question Q6).

---

## 7. Risques

| # | Risque | Gravité | Parade prévue |
|---|---|---|---|
| R1 | **Credential** : le credential par défaut du poste est `aiwatch-ci`, sans droit → le push échouera comme le 09/10 (F18) | **haute** | Régler le credential **avant** de réactiver le cron (Q1) ; le journal rend l'échec lisible (exit 1 + message, plus de traceback) |
| R2 | **Jeton `egnonisse` expirant le 07/01/2027** (F18) → panne silencieuse après cette date | **haute** | Échéance inscrite dans `docs/architecture.md` ; l'étage 2 (bundle local) continue de fonctionner sans credential ; alerte dédiée à décider (Q6) |
| R3 | La ref `refs/heads/sauvegarde/etat-travail` devient une **branche visible** sur GitHub | moyenne | Nommage explicite + règle écrite « ne jamais fusionner dans main » ; elle ne contient aucun code de production |
| R4 | Croissance de la chaîne de snapshots sur le distant | moyenne | Chaque commit ne stocke que le delta ; rotation locale des bundles (8). **Volume non mesuré** → à relever après 4 passages |
| R5 | Objets inaccessibles dans `.git/objects` local (M2) jusqu'au prochain `gc` | faible | Accepté et documenté ; volume ≈ le delta hebdomadaire |
| R6 | Restauration **à l'octet près** non garantie (CRLF, M15) | moyenne | Intégrité déclarée au niveau arbre ; `sha256` disque consigné pour l'audit ; archive ZIP si LEO veut l'octet près (§ 8) |
| R7 | Fichier **verrouillé** (Windows) pendant `git add` | moyenne | Échec → exit 1 explicite, aucune écriture ; à couvrir par un test réel (non testé ici) |
| R8 | Chemin MSYS (`/c/...`) passé à `git.exe` (M13) | moyenne | Tous les chemins sont des `pathlib.Path` natifs ; argument `-C` toujours en chemin natif `C:/…` ; test T20/T21 |
| R9 | Écriture de `refs/sauvegarde/etat-travail` locale (requise par le bundle, M7) | faible | Invisible dans `git branch`/`git status` (M8) ; documenté ; c'est la **seule** écriture dans `.git` |
| R10 | Un futur `git fetch --all`/`merge --all` mêle la branche de sauvegarde | faible | Règle écrite ; nom en `sauvegarde/…` hors des préfixes de travail `codex/…` |
| R11 | Confusion « le cron tourne donc je suis sauvegardé » alors que le credential est mort | moyenne | Le journal compte les succès **et** les échecs ; le message d'échec est désormais lisible |

---

## 8. Limites (ce que cette conception ne fait pas)

1. **Pas de chiffrement** : bundle et ref distante sont en clair (dépôt privé). Les secrets sont
   exclus (e), mais les positions, le cash et les snapshots le sont aussi de fait → c'est déjà la
   raison du passage en privé (F18).
2. **Les fichiers ignorés ne sont pas sauvegardés** : `data/*.pkl` (~7 Mo chacun), `.venv`, `logs/`,
   `.hermes-tmp*`. Ils sont déclarés régénérables par `.gitignore` — mais une perte de poste imposera
   de les refaire (`scripts/refresh_history.py`). À accepter explicitement.
3. **`.env` (94 octets) n'est pas sauvegardé** (secret). Question Q4 : faut-il une copie chiffrée
   séparée hors du dispositif ?
4. **Restauration « octet pour octet » non garantie** (CRLF, M15). Le contrôle (h) compare des
   arbres Git.
5. **Pas de test sur un second poste ni sur le vrai distant** : cette phase est en lecture seule,
   aucun push n'a été fait. La restauration a été validée **depuis un bundle** sur un dépôt jetable
   (M9), pas depuis GitHub.
6. **La copie hors machine reste GitHub** (même compte, même jeton). Une perte du compte ou une
   révocation du jeton emporte les deux étages → un troisième étage hors ligne (D:, disque externe)
   reste nécessaire (F17 en tient lieu aujourd'hui, à la main).
7. **Aucune protection côté serveur** : GitHub refuse protections de branche et rulesets sur un
   compte gratuit privé (F18) — la garde est locale, donc contournable par un `git push` manuel
   maladroit. La ref dédiée réduit le risque sans l'annuler.
8. **Le verrou est coopératif** : il ne protège pas d'un autre outil git qui écrirait dans le dépôt
   en parallèle (le contrôle d'empreinte (c) le détecte, mais ne l'empêche pas).

---

## 9. Questions à trancher par LEO

| # | Question | Position recommandée |
|---|---|---|
| **Q1** | Destination distante : ref `refs/heads/sauvegarde/etat-travail` sur `origin` — et **quel credential** ? (`aiwatch-ci` collaborateur *write*, ou jeton `egnonisse` dans le gestionnaire Windows, ou lecture du `.env` Hermes par le script) | régler le credential **avant** de réactiver le cron ; implémentation : le script n'a besoin que d'un `git push` qui marche |
| **Q2** | Chaîne complète (croissance) ou rotation des snapshots distants ? | garder la chaîne (jamais de réécriture de ref, donc jamais de non-fast-forward) ; borner seulement les bundles **locaux** (8) |
| **Q3** | `audit/` : **inclure** dans le snapshot (recommandé — c'est une sauvegarde, pas un commit d'historique) ou conserver l'exclusion actuelle ? | inclure |
| **Q4** | `.env` : exclu du distant (proposition) — faut-il une copie locale chiffrée séparée ? | exclure du distant ; décider d'une copie locale séparée si la perte du `.env` coûte cher |
| **Q5** | Rétention des bundles locaux : 8 ? Et faut-il recopier sur `D:` (`D:\PROJETS\` existe déjà, F17) ? | 8 bundles + copie `D:` si LEO veut un troisième étage |
| **Q6** | Réactiver le cron **avant** le 27/12 09h (avec l'ancien script, qui échouera tant que le dépôt n'est pas sur `main`) ou **après** implémentation + tests verts ? | après implémentation + `pytest` vert + `installer.py --verifier` |
| **Q7** | Le wrapper peut-il être retouché **hors bloc commun** pour remonter un message court au lieu d'un traceback (T31) ? | oui — sans toucher au bloc vérifié par `test_wrappers_cron.py` |
| **Q8** | Accepte-t-on une branche `sauvegarde/etat-travail` **visible** sur GitHub, avec la règle écrite « ne jamais fusionner » ? | oui (seul namespace garanti accepté par GitHub) |
