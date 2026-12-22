# PHASE 5 — Idempotence des opérations distantes

**Date** : 22/12/2026
**Dépôt** : `C:\Users\LEO\projects\Bridge Bank` (Windows, git-bash/MSYS) — **lecture seule**
**Interpréteur** : `C:/Users/LEO/AppData/Local/hermes/hermes-agent/venv/Scripts/python` (3.11.15)
**Code étudié** : branche `codex/fiabilisation` (`7b37934`), exportée par `git archive` dans
`C:/Users/LEO/AppData/Local/hermes/cache/scratch/phase5_idem/` — la copie de travail (`main`, `777f80b`)
est citée quand elle diffère. Aucun `checkout`, aucune branche créée, aucun commit, aucun push.
**Convention de preuve** : **[FAIT]** = commande + sortie reproduite ; **[HYPOTHÈSE]** = raisonnement non
exécuté ; **[NON TROUVÉ]** = cherché, rien.
**Règle réseau** : **aucun appel réel à Telegram**. Le transport est remplacé par un faux `requests.post`
qui écrit dans un fichier local. Aucun secret n'a été lu (`.env` jamais ouvert) ; le jeton du harnais est
la chaîne factice `JETON-FACTICE`.

---

## 1. Résumé

Le rapport du 14/12 laisse une limite explicite :

> « Un arrêt après acceptation distante mais avant journalisation peut encore produire un doublon. »
> (`PLAN_IMPLEMENTATION.md`, lot C)

**Cette limite est reproduite, elle est réelle, et elle n'est pas la seule.** Sur 13 scénarios exécutés,
**6 produisent un doublon** et **1 produit une perte définitive**. La cause commune n'est pas un bug de
code : c'est que **le service distant (API Bot Telegram) n'offre aucun moyen de garantir l'unicité**, et
que le code actuel **n'interroge jamais l'état distant** — il ne connaît que son journal local.

Ce que le dispositif actuel garantit vraiment, prouvé par les scénarios S1, S6a, S6d et S7 :

- **si la ligne de journal est écrite, il n'y a pas de renvoi** (S7 : 1 message reçu, 1 ligne) ;
- **si l'arrêt a lieu avant l'appel réseau, il n'y a pas de doublon** (S1) ;
- **un échec certain** (connexion refusée) **est repris exactement une fois** (S6a, S6d).

Ce qu'il ne garantit pas :

- toute interruption **entre l'acceptation distante et l'écriture de la ligne** ⇒ renvoi au redémarrage
  (S2, S3, S5) ⇒ **doublon certain** ;
- une **réponse perdue** (timeout) est enregistrée `envoye: false` alors que le message est parti, puis
  reprise ⇒ **doublon + journal faux** (S6b) ;
- la **perte du fichier d'état** `data/alerts_state.json` fait perdre la clé d'idempotence ⇒ doublon
  **non détectable par identifiant** (S4, identifiants différents) ;
- **deux processus simultanés** (cron + lancement manuel) envoient deux fois, avec deux identifiants
  différents, sans verrou (S9) ;
- les **entrées de journal antérieures au correctif** (sans `id`, liées par horodatage) peuvent être
  définitivement écartées : **une alerte n'est jamais reprise** (S6c).

**Verdict à écrire noir sur blanc : l'exécution unique (« exactly-once ») de l'envoi Telegram ne peut pas
être garantie.** Le maximum atteignable est *au moins une fois* (at-least-once) avec un doublon rare,
**visible** et **réparable**, à condition d'ajouter la clé idempotente dans le message lui-même et un
journal d'opérations à états. Voir §8 et §9.

---

## 2. Inventaire des opérations distantes du projet

**[FAIT]** Recherche exhaustive des sorties réseau (`src/` et `scripts/`) :

```bash
grep -rnE "requests\.(post|get|put|delete|Session)|urllib\.request|urlopen|smtplib|httpx|http\.client" \
  src/ scripts/ --include=*.py | grep -v __pycache__
```

| # | Opération | Où | Nature | Unicité / idempotence aujourd'hui |
|---|---|---|---|---|
| 1 | **`sendMessage` Telegram** | `src/notify.py:173` (branche) · `:170` (`main`) | **écriture distante** | **aucune côté distant**. Clé locale `id` (uuid4) + `reprise_de` + état `_pending` |
| 2 | `git push origin main` (backup hebdo) | `scripts/git_backup.py:51` | écriture distante | **idempotent par construction** (contenu adressé) ; garde-fou branche `≠ main` → refus (`:23-32`) |
| 3 | `POST openrouter.ai/chat/completions` | `scripts/challenge_multi_modeles.py:139-145` · `scripts/challenge_strategie.py:151` | écriture distante **facturée** | **aucune** : un rejeu = un nouvel appel payant |
| 4 | `POST` formulaire BRVM | `scripts/croiser_prix_officiel_brvm.py:153` | lecture déguisée en POST | effet nul côté serveur |
| 5 | `GET` marché / fondamentaux / BOC / news | `src/collecte/{bsapi,live,fundamentals,dividend_history}.py`, `src/analyse/{boc,news,fondamentaux_historiques}.py` | lectures | idempotentes par nature |

**Conclusion de l'inventaire** : **une seule** opération distante est concernée par l'idempotence au sens
fort — l'envoi Telegram (`src/notify.py`). C'est aussi le **point de passage unique** revendiqué par le
module : 17 sites d'appel `notifier.send(...)` recensés dans `src/` et `scripts/` (« 18 » annoncé dans
l'en-tête `src/notify.py:5`), plus l'appel interne de la reprise `src/notify.py:155`.

```bash
git grep -n "notifier\.send\|\.send(" codex/fiabilisation -- src scripts | grep -v "def send" | wc -l
# 17
```

Les opérations #3 (OpenRouter) échappent à cette unicité mais restent hors du chemin d'alerte ; elles sont
signalées pour mémoire (§8).

---

## 3. Mécanisme actuel d'unicité / idempotence (branche `codex/fiabilisation`)

### 3.1 La chaîne d'envoi

```
check_once  ──►  pending[clé] = {message, date, id: uuid4}      src/alerts.py:130-133
                 _save_state() → data/alerts_state.json          src/alerts.py:69-70
run_loop    ──►  engine.delivrer(message)                       src/alerts.py:79-92
delivrer    ──►  notifier.send(message, identifiant=id)         src/alerts.py:83
send        ──►  1. _envoyer()  → requests.post                 src/notify.py:98, 165-184
                 2. journal_alertes.enregistrer(entrée)         src/notify.py:107-110
delivrer    ──►  si ok OU id présent au journal → _terminer()   src/alerts.py:87-89 → :72-77
```

**L'ordre est envoi PUIS journalisation** — délibéré et documenté (`src/notify.py:88-91`) : un message
parti reste une trace à relire. C'est précisément cet ordre qui ouvre la fenêtre de doublon.

### 3.2 Les quatre dispositifs existants

| Dispositif | Code | Ce qu'il couvre | Ce qu'il ne couvre pas |
|---|---|---|---|
| **Clé d'identification unique** | `id = uuid4().hex` créé une fois par alerte (`src/alerts.py:133`), transmis (`:83`), écrit au journal (`src/notify.py:101`) | une alerte = une clé stable, réutilisée à chaque tentative | la clé n'existe **que dans le fichier d'état local** ; perdue avec lui (S4) |
| **État « en attente »** | `_pending` dans `data/alerts_state.json` (`src/alerts.py:31`, `:69-70`, `:51`) | un arrêt **avant** l'envoi est rattrapé (S1) | rien sur la fenêtre post-acceptation distante (S2, S3) |
| **Réconciliation locale** | `AlertEngine.__init__` compare `_pending` aux `id` du journal (`src/alerts.py:53-58`) ; `delivrer` revérifie (`:87`) | **journal écrit ⇒ pas de renvoi** (S7) — c'est la garantie la plus solide du dispositif | la réconciliation est **purement locale** : le distant n'est jamais interrogé |
| **Reprise des échecs** | `renvoyer_non_delivrees` (`src/notify.py:117-155`) : sélection `envoye == false` (`:140`), une seule reprise par `reprise_de` (`:136`) | un échec certain est repris une fois (S6a, S6d) | `envoye: false` est **une hypothèse, pas une mesure** : un timeout est ambigu (S6b) ; les entrées sans `id` se lient par horodatage (S6c) |
| **Cooldown** | `state["A:max:100"] = now` (`src/alerts.py:130`), 30 min | empêche le re-déclenchement sur condition — **anti-doublon de déclenchement, pas de livraison** | n'empêche pas un renvoi d'une alerte déjà mise en `_pending` |

### 3.3 Ce qui a été cherché et n'existe pas

| Recherche | Résultat |
|---|---|
| Clé d'idempotence transmise au service distant (en-tête, champ, `idempotency_key`) | **[NON TROUVÉ]** — `src/notify.py:173-177` n'envoie que `{chat_id, text, disable_web_page_preview}` |
| Lecture de la réponse distante (`result.message_id`, `ok`) | **[NON TROUVÉ]** — `src/notify.py:178-180` ne lit que `status_code` et `resp.text[:200]` pour le log ; `resp.json()` n'apparaît que dans `src/collecte/bsapi.py:82` (données de marché) |
| Réconciliation avec l'état distant (`getUpdates`, `getChat`, relecture du chat) | **[NON TROUVÉ]** — aucun appel de lecture Telegram dans `src/` |
| Détection des doublons (comparaison de messages, compteur de doublons) | **[NON TROUVÉ]** — rien ne compare les envois entre eux ; le seul contrôle est « l'`id` est-il déjà dans le journal ? » |
| Verrou entre processus sur `alerts_state.json` / `alertes_journal.jsonl` | **[NON TROUVÉ]** — `grep flock\|msvcrt\|portalocker\|Lock(` : seul `src/collecte/fundamentals.py:109-130` verrouille **son** cache. Le seul garde-fou d'écriture est l'atomicité `.tmp` + `replace` (`src/infrastructure/ecriture.py:36-63`) |
| `fsync` (durabilité disque) | **[NON TROUVÉ]** — aucune occurrence dans `src/` |
| Journalisation atomique par ligne | **[NON TROUVÉ]** — `src/alertes/journal_alertes.py:40-44` : `open("a")` + un `write()` sous tampon, sans `flush()` ni `fsync` |

### 3.4 Le journal réel ne porte aucun identifiant

**[FAIT]** Lecture seule de `data/alertes_journal.jsonl` (état de `main` au 22/12) :

```
entrees lisibles : 281
avec id          : 0
envoye False     : 1
avec reprise_de  : 0
cles             : ['empreinte', 'envoye', 'horodatage', 'message', 'origine']
derniere horodatage : 2026-12-12T10:26:39
```

**281 entrées, 0 identifiant.** Les corrections AL-003/AL-004 de la branche ne s'appliquent qu'aux
nouveaux envois : tout ce qui est dans le journal aujourd'hui reste **lié par horodatage**, ce qui est
exactement le cas limite signalé par `PLAN_IMPLEMENTATION.md` (lot C) et reproduit en S6c.

---

## 4. Protocole de sonde

**Sonde jetable, hors dépôt** (règle respectée : aucune sonde dans le dépôt) :

- script : `C:/Users/LEO/AppData/Local/hermes/cache/scratch/phase5_idem/sonde_phase5.py`
- sorties par scénario : `C:/Users/LEO/AppData/Local/hermes/cache/scratch/phase5_runs/<scénario>/{remote.jsonl, journal.jsonl, etat.json}`
- agrégat : `C:/Users/LEO/AppData/Local/hermes/cache/scratch/phase5_runs/resultats.json`

### 4.1 Comment l'interruption est simulée

**[FAIT]** Chaque étape est jouée dans un **processus neuf** (`subprocess`) et l'interruption est un
**`os._exit(code)`** au point d'injection : aucun `finally`, aucun `atexit`, aucun vidage de tampon —
l'équivalent d'un `SIGKILL` / d'une coupure. Les points d'injection :

| Injection | Point exact | Code de sortie |
|---|---|---|
| *(aucune)* | déroulement normal | 0 |
| `tuer_pendant_envoi` | dans le faux `requests.post`, **après** l'écriture côté « Telegram » | 11 |
| `tuer_avant_journal` | dans `journal_alertes.enregistrer`, avant toute écriture | 12 |
| `ligne_tronquee` | écrit 60 caractères de la ligne JSON **sans `\n`**, puis meurt | 13 |
| `tuer_apres_journal` | ligne écrite, `_pending` non nettoyé | 14 |
| `timeout_ambigu` | le faux Telegram **enregistre** puis lève `requests.Timeout` | — |
| `refus` | `requests.ConnectionError`, rien n'est enregistré | — |

Le faux transport enregistre chaque message dans `remote.jsonl` **avant** de répondre : c'est la
définition d'« accepté côté distant ». Le remplacement se fait par
`notify.requests = SimpleNamespace(post=..., RequestException=...)` — **aucun paquet ne sort de la
machine**, et le jeton reste `JETON-FACTICE`.

### 4.2 Détail des six moments d'interruption demandés

| Moment demandé | Scénario |
|---|---|
| avant l'envoi | **S1** |
| pendant l'envoi | **S2** |
| après acceptation distante | **S3** |
| avant la journalisation locale | **S3** (même fenêtre) + **S4** (avec perte de l'état local) |
| pendant la journalisation | **S5** (ligne tronquée) |
| lors d'une nouvelle tentative | **S6a** (échec certain) · **S6b** (timeout ambigu) · **S6c** (entrées legacy) · **S6d** (les deux mécanismes) |

Scénarios complémentaires : **R0** (référence sans interruption), **S7** (arrêt après journalisation),
**S8** (deux alertes dans la même seconde), **S9** (deux processus concurrents).

---

## 5. Résultats des 13 scénarios

**[FAIT]** `python sonde_phase5.py` — sortie complète :

```
[R0_reference_sans_interruption]              recus=1 journal=1(+0 illisible) pending={}
[S1_arret_avant_envoi]                        recus=1 journal=1(+0 illisible) pending={}
[S2_arret_pendant_envoi]                      recus=2 journal=1(+0 illisible) pending={}
[S3_arret_apres_acceptation_distante]         recus=2 journal=1(+0 illisible) pending={}
[S4_acceptation_distante_puis_perte_etat]     recus=2 journal=1(+0 illisible) pending={}
[S5_arret_pendant_journalisation]             recus=2 journal=0(+1 illisible) pending={}
[S6a_nouvelle_tentative_echec_franc]          recus=1 journal=2(+0 illisible) pending={}
[S6b_nouvelle_tentative_timeout_ambigu]       recus=2 journal=2(+0 illisible) pending={}
[S6c_reprise_entrees_legacy_meme_seconde]     recus=1 journal=3(+0 illisible) pending={}
[S6d_echec_franc_puis_moteur_et_renvoi]       recus=1 journal=2(+0 illisible) pending={}
[S7_arret_apres_journalisation_avant_etat]    recus=1 journal=1(+0 illisible) pending={}
[S8_deux_alertes_meme_seconde]                recus=2 journal=2(+0 illisible) pending={}
[S9_concurrence_deux_processus]               recus=2 journal=2(+0 illisible) pending={}
```

`recus` = messages effectivement reçus par le faux Telegram (le seul juge de vérité pour un doublon).

| Scénario | Reçus | Journal | Verdict |
|---|---:|---:|---|
| R0 référence | 1 | 1 | ✅ pas de doublon |
| S1 arrêt **avant envoi** | 1 | 1 | ✅ **garanti** — la clé d'attente est réutilisée |
| S2 arrêt **pendant l'envoi** | **2** | 1 | ❌ **doublon** |
| S3 arrêt **après acceptation distante** | **2** | 1 | ❌ **doublon** — le défaut du 14/12 reproduit |
| S4 acceptation + **perte de l'état** | **2** | 1 | ❌ doublon **avec identités différentes** |
| S5 arrêt **pendant la journalisation** | **2** | 0 (+1 illisible) | ❌ doublon + **journal pollué** |
| S6a nouvelle tentative, **échec certain** | 1 | 2 | ✅ une seule reprise |
| S6b nouvelle tentative, **timeout ambigu** | **2** | 2 | ❌ doublon + **journal faux** |
| S6c nouvelle tentative, **entrées legacy** | 1 | 3 | ⚠️ **une alerte legacy jamais reprise** |
| S6d échec puis moteur + rattrapage | 1 | 2 | ✅ aucun double mécanisme |
| S7 arrêt **après journalisation** | 1 | 1 | ✅ **garanti** |
| S8 deux alertes même seconde | 2 | 2 | ✅ identifiants distincts (AL-003 corrigé) |
| S9 deux processus simultanés | **2** | 2 | ❌ **doublon** |

### 5.1 S1 — arrêt avant l'envoi (✅ pas de doublon)

Phase A : `check_once()` seul, puis mort. État écrit, `pending = {"A:max:100": "38a53337…"}`.
Phase B : processus neuf → `_pending` relu → l'identifiant **est réutilisé** (`pending_initial` =
`38a53337befb4a37926dc9369f283503`), un seul message part, une seule ligne au journal.

**[FAIT]** La clé d'idempotence survit à un redémarrage **tant que le fichier d'état survit**.

### 5.2 S2 — arrêt pendant l'envoi (❌ doublon)

Le faux Telegram **a reçu** le message, puis le processus meurt avant la ligne de journal.
Phase B : `_pending` intact, `id` absent du journal → reprise automatique → **2 messages reçus**, 1 ligne
au journal. L'alerte est arrivée deux fois sur le téléphone, et le journal n'en montre qu'une.

### 5.3 S3 — arrêt après acceptation distante (❌ doublon — le défaut du 14/12)

Le message est accepté (HTTP 200 simulé), le processus meurt avant `enregistrer`.
Phase B : l'identifiant **est le même** (`2af56a63794c4b818daa3bccd70cad9b`, présent dans les deux
traces) → **le renvoi est automatique** → 2 messages reçus, 1 ligne au journal.

Point capital : **la clé d'idempotence était bonne, elle n'a servi à rien** parce que le seul endroit où
l'on peut vérifier « ce message est-il déjà parti ? » est le journal local, qui n'a pas été écrit.
Il n'existe aucun moyen de poser la question au service distant (§7).

### 5.4 S4 — acceptation distante puis **perte du fichier d'état** (❌ doublon indétectable)

Phase A : `check_once`, puis `data/alerts_state.json` supprimé (disque, restauration, `git checkout`,
nettoyage), puis envoi accepté, puis mort.
Phase B : `pending_initial` est **vide** → un **nouvel identifiant** `7fc9b9a804cd4acd8d449809ecf87711`
est tiré (`src/alerts.py:133`) → deuxième envoi.

**[FAIT]** Sans le fichier d'état, la clé d'idempotence n'existe plus : même une réconciliation par
identifiant **ne pourrait pas** détecter ce doublon (deux identifiants différents pour la même alerte).
L'identité de l'opération est **locale, pas dérivée du contenu**.

### 5.5 S5 — arrêt pendant la journalisation (❌ doublon + journal pollué)

Une ligne tronquée (60 caractères, sans `\n`) est écrite puis le processus meurt.
Phase B, trace d'erreur réelle :

```
Journal des alertes : ligne illisible ignorée ({"horodatage": "2026-12-22T15:55:49", "id": "4c9d5394c7e14ea)
```

`journal_alertes.lire` **ignore la ligne** (`src/alertes/journal_alertes.py:58-64`, choix documenté :
une ligne incomprise ne doit pas rendre le journal inexploitable). Conséquence : l'`id` est invisible,
donc l'alerte repart → **2 messages reçus**, 0 ligne lisible, 1 ligne morte dans le fichier.

Noter que l'`id` `4c9d5394c7e14ea…` est bien **présent dans la ligne tronquée** : l'information est sur le
disque mais inexploitable. Un réparateur pourrait la récupérer (§9.6).

### 5.6 S6a / S6d — échec certain, puis nouvelle tentative (✅ pas de doublon)

Phase A : `requests.ConnectionError` (rien n'a pu partir). Journal : `envoye: false`, `id` `aaaf13fa`.
`delivrer` voit l'identifiant au journal → `_terminer` → `_pending` vidé, cooldown posé.
Phase B (`renvoi`) : `renvoyer_non_delivrees` sélectionne l'entrée et envoie **un** `🔁 ALERTE RATTRAPÉE`
avec `reprise_de = aaaf13fa`. Phase C : plus rien (`deja_reprises`).
**S6d** vérifie le recoupement des deux mécanismes : après l'échec, le moteur ne ré-émet pas
(`messages: []` en phase B) ; seul le rattrapage agit → **1 seul message reçu**.

**[FAIT]** Pour un échec **certain**, la reprise est exactement-une-fois. C'est la seule branche où le
système est propre.

### 5.7 S6b — timeout ambigu (❌ doublon + journal faux)

Le faux Telegram **enregistre** le message puis lève `requests.Timeout` (réponse perdue — cas courant :
le message part, la connexion tombe avant la réponse).
`_envoyer` attrape l'exception et retourne `False` (`src/notify.py:181-183`) → le journal écrit
**`envoye: false` alors que le message est arrivé**. Phase B : le rattrapage envoie une seconde copie.

**[FAIT]** 2 messages reçus ; journal : 1 ligne `envoye: false` + 1 ligne `reprise_de`. **Le journal
affirme qu'un message n'est pas parti alors qu'il est arrivé.** `envoye` est une **hypothèse locale**,
jamais une mesure : `requests` ne distingue pas « le paquet n'est jamais arrivé » de « la réponse s'est
perdue ».

### 5.8 S6c — entrées legacy à la même seconde (⚠️ perte)

Deux entrées de journal **sans `id`** (format d'avant le correctif, identique aux 281 entrées réelles),
même `horodatage`, `envoye: false`, avec `max_envois=1` :
phase A → 1 rattrapage, `reprise_de = "2026-12-22T13:56:46"` (l'horodatage, faute d'`id`).
phase B → `rattrapees: []`.

**[FAIT]** L'horodatage de reprise vaut pour **les deux** entrées (`src/notify.py:136`, `:142`) : la
seconde alerte n'est **jamais** reprise — perte définitive, silencieuse. C'est la trace, dans les données
réelles, de l'anomalie AL-003 : les anciennes entrées restent liées par une clé **non unique**.

### 5.9 S7 — arrêt après la journalisation (✅ garanti)

Ligne écrite, processus tué avant le nettoyage de `_pending`. Redémarrage : `AlertEngine.__init__`
(`src/alerts.py:53-58`) voit l'`id` au journal → `_terminer` → **aucun renvoi** (1 message reçu, 1 ligne).

**[FAIT]** C'est la contrepartie positive de S3 : **le journal local est l'autorité**. Dès que la ligne
existe, l'unicité est assurée.

### 5.10 S8 — deux alertes dans la même seconde (✅ AL-003 corrigé)

Deux conditions franchies au même instant : deux `id` distincts (`2eff2c05…`, `37ca6ca2…`), deux
messages reçus, deux lignes. La collision d'horodatage est **bien corrigée** pour les nouveaux envois.

### 5.11 S9 — deux processus simultanés (❌ doublon)

Deux processus lancés en parallèle (le cas « cron + lancement manuel », déjà survenu le 19/10 d'après
`src/infrastructure/ecriture.py:42-48`) : les deux lisent un état vide, créent chacun un `_pending` pour
la même clé avec **deux uuid différents** (`0ac8044b…`, `68cabe32…`), envoient tous les deux.

**[FAIT]** 2 messages reçus, 2 lignes de journal, **deux identifiants différents** : indétectable a
posteriori. Le fichier d'état final ne contient qu'un cooldown (dernier écrivain gagnant) — la mise à
jour de l'un des deux `_pending` est perdue. Aucun verrou n'existe (§3.3).

---

## 6. Garanties réellement constatées

1. **[FAIT] Journal écrit ⇒ pas de renvoi.** `src/alerts.py:53-58` et `:87` : l'`id` présent au journal
   suffit à clore l'opération (S7 ; test de non-régression existant `tests/test_livraison.py:test_reprise_apres_journalisation`).
2. **[FAIT] Arrêt avant l'appel réseau ⇒ pas de doublon** (S1) : la clé d'attente `_pending` est
   persistée avant l'envoi et réutilisée telle quelle.
3. **[FAIT] Échec certain ⇒ reprise exactement une fois** (S6a, S6d) : une seule reprise par entrée
   (`reprise_de`, `src/notify.py:136`) et plafond par passage (`max_envois`, `:129`, correctif AL-003).
4. **[FAIT] Deux alertes distinctes dans la même seconde ne se confondent plus** (S8) : `uuid4` par
   alerte (`src/alerts.py:133`, `src/notify.py:101`).
5. **[FAIT] La boucle et la séance ne sont plus les causes de doublon** : `max_runs` exécute bien N cycles
   (`src/alerts.py:177-185`, AL-001) et la séance est en UTC (`src/alerts.py:155-162`, AL-005) — vérifié
   par lecture du code de la branche ; ces deux correctifs ne touchent pas l'unicité de l'envoi.
6. **[FAIT] Un seul point de passage** : tout envoi passe par `TelegramNotifier.send`
   (`src/notify.py:86`) — aucun appelant ne peut contourner la clé ni le journal (17 sites recensés).
7. **[FAIT] Le jeton ne fuit pas dans les journaux** : `_sans_token` (`src/notify.py:27-33`) masque
   `/bot<token>` dans les messages d'erreur — vérifié sur les traces des scénarios S6a/S6b/S6d.

## 7. Limites — dont la limite dure du service distant

### 7.1 Limite dure : le service distant ne permet pas de garantir l'unicité

**À écrire noir sur blanc, comme demandé : l'API Bot de Telegram n'offre aucun mécanisme d'idempotence
pour `sendMessage`.**

- Aucune clé d'idempotence n'existe dans les paramètres de `sendMessage` ; le code n'en envoie pas
  (`src/notify.py:173-177`) — **[FAIT]** sur le code.
- Aucun point d'entrée ne permet de **relire les messages sortants** d'un bot : `getUpdates` concerne les
  messages **entrants**. Aucun appel de ce type n'existe dans `src/` — **[NON TROUVÉ]**.
- La seule preuve d'acceptation est `result.message_id` dans la réponse HTTP — perdu si la réponse ne
  revient pas, et **jamais lu par le code** (`src/notify.py:178-180`) — **[FAIT]**.
  *(La documentation publique de l'API Bot n'a pas été re-vérifiée par un appel réseau dans cette phase :
  consigne « aucun appel réel vers Telegram ». Le constat ci-dessus repose sur le code, qui n'utilise de
  toute façon aucun de ces mécanismes.)*

**Conséquence** : entre l'acceptation distante et l'écriture de la ligne de journal, il n'existe **aucune
source de vérité** consultable. Toute reprise dans cette fenêtre est un **choix** : renvoyer (risque de
doublon) ou ne pas renvoyer (risque de perte). Le code actuel a implicitement choisi **au moins une
fois** : il renvoie. Ce choix est défendable pour une alerte de cours, mais il doit être **écrit**, pas
subi.

### 7.2 Limites locales constatées

| # | Limite | Preuve |
|---|---|---|
| L1 | Doublon sur toute interruption dans la fenêtre `[acceptation distante → ligne de journal]` | S2, S3, S5 |
| L2 | `envoye: false` peut être faux (réponse perdue) ⇒ reprise à tort | S6b |
| L3 | La clé d'idempotence vit dans un fichier local non verrouillé, sans `fsync` : sa perte rend le doublon indétectable | S4, `src/infrastructure/ecriture.py:36-63` |
| L4 | Aucun verrou entre processus ⇒ doublon cron + manuel | S9 |
| L5 | Les entrées de journal sans `id` (les **281** réelles) restent liées par horodatage : reprise partielle, voire **perte** | S6c + §3.4 |
| L6 | Une ligne de journal tronquée est **ignorée en silence** (aucun compteur, aucune alerte) ⇒ doublon non expliqué et fichier pollué durablement | S5, `src/alertes/journal_alertes.py:58-64` |
| L7 | Deux autorités de reprise coexistent (état `_pending` et journal `envoye: false`), avec des règles différentes (`src/alerts.py:79-92` vs `src/notify.py:117-155`). Elles ne se déclenchent pas simultanément aujourd'hui (S6d), mais rien dans le code ne le garantit | S6d |
| L8 | Aucune détection de doublon a posteriori : aucun comptage, aucune comparaison, aucun rapport | [NON TROUVÉ] |
| L9 | Le journal opérationnel est **versionné dans Git** et contient le texte intégral des messages (signalé par le rapport du 14/12, toujours vrai) | `data/alertes_journal.jsonl` suivi |
| L10 | `delivrer` retrouve l'opération par **égalité de texte** (`src/alerts.py:80`, `next(k for k … if item["message"] == message)`). Deux alertes de texte identique en attente désigneraient la même clé | lecture ; **[HYPOTHÈSE]** non atteint en pratique (le message contient le code et le prix) |
| L11 | Hors périmètre alerte : les `POST` OpenRouter (`scripts/challenge_*.py`) ne sont pas idempotents — un rejeu est facturé. Aucune clé, aucun journal d'opération | §2 |

---

## 8. Recommandations

Ordre de priorité : **P1** = à faire avant toute remise en service du cron d'alertes ; **P2** = confort.

### P1 — Journal d'opérations à états (le seul correctif qui traite la cause)

Créer `data/ops_journal.jsonl` (une ligne = une opération, append-only) avec une **machine à états
explicite**, écrite **avant** l'appel réseau :

```
PREPAREE ─► ENVOI_EN_COURS ─► ACCEPTEE(id_distant) ─► JOURNALISEE
                 │                    │
                 ├─► ECHEC_CERTAIN    └─► DOUTEUX  (aucune trace locale de la réponse)
                 └─► DOUTEUX
```

Règles :

1. `PREPAREE` + clé idempotente écrites **et `fsync`** avant `requests.post` : la fenêtre mortelle
   devient un **état connu** (`ENVOI_EN_COURS`), pas un trou.
2. `ENVOI_EN_COURS` au démarrage sans `ACCEPTEE` ni `ECHEC_CERTAIN` ⇒ **état `DOUTEUX`**. Ne pas renvoyer
   automatiquement : **compter** et **signaler** (ligne dans le rapport quotidien :
   « 1 envoi douteux à vérifier sur le téléphone »). L'utilisateur arbitre.
3. `ECHEC_CERTAIN` (`ConnectionError`, DNS, refus) = la seule branche où le renvoi automatique est légitime.
4. `requests.Timeout` / `ReadTimeout` ⇒ **`DOUTEUX`**, jamais `envoye: false` (corrige L2 / S6b).
5. Écrire `result.message_id` dans `ACCEPTEE` quand la réponse arrive : c'est la seule preuve distante
   disponible, autant la conserver (aujourd'hui jetée).

### P1 — Clé idempotente dérivée du contenu, et visible dans le message

Remplacer/ compléter `uuid4` (`src/alerts.py:133`) par une clé **déterministe** :

```python
cle = sha256(f"{code}|{type_condition}|{seance_utc}|{seuil}".encode()).hexdigest()[:12]
```

Trois gains : (a) deux processus concurrents calculent la **même** clé sans se coordonner (corrige S9
sans verrou) ; (b) la clé survit à la perte du fichier d'état (corrige S4) ; (c) inscrite en pied de
message (`— #a1b2c3d4`), elle rend le doublon **reconnaissable sur le téléphone** — la seule
réconciliation distante possible avec cette API. Le coût : une alerte ne peut plus être distinguée de sa
jumelle si les deux ont la même clé, ce qui est précisément le but.

### P1 — Verrou d'exécution

Un verrou fichier avec PID + péremption autour de `check_once → delivrer`, sur le modèle déjà en place
dans `src/collecte/fundamentals.py:109-130` (`LOCK_STALE_SECONDS = 60` gère le processus tué). Sans lui,
S9 reste vrai quelle que soit la clé.

### P1 — Rendre l'écriture du journal atomique et durable

`src/alertes/journal_alertes.py:40-44` : ajouter `flush()` + `os.fsync()` ; et surtout **ne plus ignorer
une ligne illisible en silence** (`:58-64`) : compter les lignes rejetées, les exposer
(`journal_alertes.compter_lignes_illisibles()`), et les faire apparaître dans le rapport quotidien.
Un outil de réparation peut récupérer l'`id` d'une ligne tronquée (S5 le montre : l'information y est).

### P2 — Un seul mécanisme de reprise

Choisir : le journal d'opérations (recommandé, car il porte l'état complet) et **retirer** la reprise
depuis `_pending` (`src/alerts.py:102-109`), ou l'inverse. Deux autorités, deux règles, deux fenêtres :
c'est ce qui rend le système difficile à raisonner (L7). `renvoyer_non_delivrees` doit en outre refuser
les entrées sans `id` (L5) plutôt que de les lier par horodatage.

### P2 — Réconciliation et détection

- Commande de réconciliation locale : lister les opérations `DOUTEUX` et `ENVOI_EN_COURS` orphelines
  (« ces N alertes ont peut-être été envoyées deux fois — vérifier sur le téléphone »).
- Compteur de doublons **certains** : deux opérations de même clé dérivée ⇒ doublon prouvé, à signaler.
- Sortir `data/alertes_journal.jsonl` du versionnement Git (L9), déjà demandé par le rapport du 14/12.

### P2 — Test de non-régression reproductible (à écrire dans `tests/`, non fait ici)

> La règle de cette session interdit d'écrire un autre fichier que ce rapport. Le test ci-dessous est
> **proposé**, pas écrit. Le REGISTRE exige un test reproductible pour cocher la phase.

```python
# tests/test_idempotence_envoi.py — proposition
import json
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from src import alerts, notify
from src.alertes import journal_alertes


def test_arret_apres_acceptation_distante_ne_renvoie_pas(monkeypatch, tmp_path):
    """Le scénario S3 : le message est accepté, la ligne de journal n'est pas écrite.
    Exigence : au redémarrage, l'opération est DOUTEUSE et n'est PAS renvoyée."""
    monkeypatch.setattr(alerts, "STATE_FILE", tmp_path / "etat.json")
    monkeypatch.setattr(journal_alertes, "ALERTES_JOURNAL", tmp_path / "journal.jsonl")
    monkeypatch.setattr(notify, "carte", lambda: {})
    bot = notify.TelegramNotifier("factice", "factice")
    envois = []
    bot._envoyer = Mock(side_effect=lambda t: (envois.append(t), True)[1])
    # acceptation distante vue, journal refusé : c'est la fenêtre mortelle
    monkeypatch.setattr(journal_alertes, "enregistrer", lambda e, chemin=None: False)

    api = Mock()
    api.market_snapshot.return_value.by_code.return_value = SimpleNamespace(
        last=110, name="Test", code="A", change_pct=0)
    moteur = alerts.AlertEngine(api, bot, {"A": {"max": 100}}, session_only=False)
    message, = moteur.check_once()
    moteur.delivrer(message)
    assert len(envois) == 1

    monkeypatch.undo()          # le journal redevient écrivable
    suite = alerts.AlertEngine(api, bot, {"A": {"max": 100}}, session_only=False)
    assert suite.check_once() == []      # ECHOUE aujourd'hui : le message est réémis
    assert len(envois) == 1              # ECHOUE aujourd'hui : 2 envois pour 1 alerte
```

### P2 — Décision à demander à LEO

Le choix **au moins une fois** (doublon possible) contre **au plus une fois** (perte possible) n'est pas
technique : pour une alerte de cours, un doublon se voit et se pardonne, une alerte manquée ne se voit
pas. Recommandation : rester *au moins une fois*, mais **rendre le doublon visible** (clé en pied de
message) et **le déclarer** (journal d'opérations + compteur). À arbitrer avant de relancer le cron
d'alertes.

---

## 9. Reproduction (hors dépôt)

```bash
# 1. export en lecture seule de la branche corrigée
git archive codex/fiabilisation -- src tests docs PLAN_IMPLEMENTATION.md \
  | tar -x -C "C:/Users/LEO/AppData/Local/hermes/cache/scratch/phase5_idem"

# 2. une dépendance de données (lecture seule, copiée hors dépôt)
cp data/divisions_officielles.json \
   "C:/Users/LEO/AppData/Local/hermes/cache/scratch/phase5_idem/data/"

# 3. la sonde (13 scénarios, 1 sous-processus par étape, sortie code 11/12/13/14 = interruption)
cd "C:/Users/LEO/AppData/Local/hermes/cache/scratch/phase5_idem"
"C:/Users/LEO/AppData/Local/hermes/hermes-agent/venv/Scripts/python" sonde_phase5.py

# 4. détail par scénario
cat "C:/Users/LEO/AppData/Local/hermes/cache/scratch/phase5_runs/resultats.json"
cat "C:/Users/LEO/AppData/Local/hermes/cache/scratch/phase5_runs/S3_arret_apres_acceptation_distante/remote.jsonl"
```

La sonde est **jetable** (répertoire `scratch`, purgé après 24 h d'inactivité). Aucun fichier du dépôt
n'a été écrit hormis le présent rapport : `git status --short` reste `?? audit/remediation_20261222/`.

---

## 10. Conclusion

Le dispositif de la branche `codex/fiabilisation` est **correct pour les cas qu'il contrôle** : clé
unique par alerte, état d'attente persistant, réconciliation par le journal, reprise bornée et unique.
Quatre scénarios sur treize (S1, S6a/S6d, S7, S8) le démontrent.

Il ne peut pas, et **aucun code ne pourra**, garantir l'unicité quand l'interruption tombe entre
l'acceptation par Telegram et l'écriture locale : **le service distant ne fournit aucune prise**. Ce qui
est corrigeable, c'est de **savoir** que l'opération est douteuse au lieu de la renvoyer en silence, et
de rendre le doublon **reconnaissable** sur le téléphone. C'est l'objet du journal d'opérations à états
et de la clé idempotente dérivée du contenu (§8, P1).

Entre-temps, **S9 (deux processus concurrents)** est le risque le plus probable en exploitation réelle :
il ne demande aucune panne, seulement un lancement manuel pendant le passage du cron.
