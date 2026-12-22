# PHASE 9 — Rapport final de la remédiation Bridge Bank

**Date** : 22/12/2026 · **Session** : remédiation en 9 phases demandée par LEO
**Livrables détaillés** : voir les 7 fichiers `PHASE2…PHASE8` de ce dossier + `REGISTRE.md`.

---

## 1. Résumé exécutif

L'incident Git du 20/12 est **circonscrit, expliqué, prouvé**. `main` est indemne. La branche
`codex/fiabilisation` porte la totalité du travail de Codex (20 commits) + un commit de backup
« 69 fichiers » (`1f59ebb`, porteur — interdit de le supprimer) + 2 commits de correctifs du 22/12.
9 rapports/outils ont été produits. **Aucune branche n'a été supprimée, aucun force-push, rien n'a été
fusionné sur main.**

Trois sources de danger restent ouvertes et sont listées en §8/§9 : la concentration aveugle
(41,9 % ONATEL hors limites), les frais non simulés du backtest, et le backup encore à réimplémenter.

---

## 2. État initial du dépôt (22/12/2026, avant intervention)

| Élément | Valeur |
|---|---|
| `main` (== origin/main) | `777f80b` « backup automatique — 2 fichiers » |
| `codex/fiabilisation` (== origin) | `7b37934` |
| Branches locales non poussées | `codex/lot-a-fondations` `31af792` · `lot-b-finances` `ae6088f` · `lot-c-exploitation` `30cc1e9` · `lot-d-validation` `3ae2469` |
| Merge-base main/codex | `6d50e36` (main +3 commits, codex +20) |
| Worktree | propre · `.git` 131 Mo · 518 fichiers suivis (~17 Mo) |
| Remote | unique, HTTPS github.com/egnonisse/bridge-bank |
| Hooks | `core.hooksPath = .githooks` (pre-push : chemins + configuration + constantes, PAS pytest) |
| Cron backup | `c3a1b9de4df9`, dimanche 09h · dernier run 20/12 10:08 **error** (« has no upstream branch ») |
| Snapshot de sécurité (phase 1) | `C:\Users\LEO\projects\bridge-bank-snapshots\bridge-bank-20261222-avant-remediation.bundle` — 31,9 Mo, SHA-256 `38beff031c9677ee426e689fabe2259d6359f1c209d6ae2b55857d278290f6de`, HEAD 777f80b, « complete history » |

## 3. Cause racine de l'incident

`scripts/git_backup.py` (avant le 22/12) enchaînait `git add -A -- . :(exclude)audit`, `git commit`,
puis `git push --no-verify` **sans nommer ni vérifier la branche**. Or le dépôt est resté sur
`codex/fiabilisation` du 14/12 10:50 au 22/12 12:40 (reflog). Le passage du dimanche 20/12 10:07 a donc
créé `1f59ebb` **sur la branche de travail**, puis le push a échoué (aucun upstream configuré pour
cette branche) — **origin a été protégé par accident**.

Contenu de `1f59ebb` : 40 ajoutés + 29 modifiés = **11 fichiers `data/*` (état) + 58 fichiers de
travail légitimes (32 src, 18 tests, 4 docs, 2 scripts, .gitignore, config.yaml) + 0 accidentel** ;
vérifié : **0 secret** dans le diff (grep `sk-or|sk-ant|api_key|bot_token|password|BEGIN …` → 0).
**`1f59ebb` est PORTEUR** : 40 fichiers créés n'existent nulle part ailleurs → revert/reset interdit.

« 6 chemins non conformes » = 6 signalements du filet `verifier_chemins --strict` sur **5 fichiers**
(`entrees_spec.py` ×2 l.145/285 ; `filtre_prix.py:59` ; `horizons.py:26` ; `variantes.py:173` ;
`enrichissement_spec.py:97`). Aucun état résiduel du cherry-pick abandonné (CHERRY_PICK_HEAD, sequencer,
MERGE_HEAD, stash, reflog : tous absents/vides).

## 4. Corrections réalisées le 22/12 (avant/pendant cette session)

| Commit | Branche | Objet |
|---|---|---|
| `2d4991b` | main | relevé 14/12 : cash 2 317 → 396 676, apport 394 359 dans `apports[]` |
| `69b692e` | main | `git_backup.py` : garde-fou « branche ≠ main → exit 1 » + `git push --no-verify origin main` |
| `777f80b` | main | backup automatique — 2 fichiers (veille) |
| `fe231b2` | codex/fiabilisation | 5 fichiers de chemins → `paths.py` (FUNDAMENTALS_HISTORIQUES, HISTORY_CACHE, chemin_data) |
| `e7a8fa3` | codex/fiabilisation | même garde-fou backup que 69b692e |
| `7b37934` | codex/fiabilisation | snapshot constantes régénéré (YIELD_MIN 5,4545 → 5,5309, cohérent : frais inclus) |
| — | origin | **`codex/fiabilisation` poussée le 22/12** (elle n'existait pas sur GitHub) |

**Cron `c3a1b9de4df9` mis EN PAUSE le 22/12 15:31** (état `paused`) — dimanche 27/12 09h ne tournera pas.

## 5. Registre des anomalies (consolidé)

**Codex 14/12 (17, toutes tracées dans `audit/registre_anomalies.csv` sur la branche codex)** :
BT-001 sélection dépendante du futur · BT-002 capital non investi perdu · BT-003 quantités finales
rétroactives · BT-004 dividendes dans le prix seul · BT-005 unités SNTS après fractionnement ·
BT-006 coupon ETIT (isolé, non confirmé) · QA-001 test réseau · QA-002 rejeu sur résultat périmé ·
QA-003 17 écarts au rejeu · AL-001 à AL-005 (boucle écourtée, reprise récursive, collision seconde,
délai avant envoi, séance locale) · A-001..A-003, R-001..R-002 (résolues).

**Nouvelles anomalies relevées le 22/12 (phases 4 à 7)** :
- **G1** — Le filet `verifier_chemins` a **3 angles morts** démontrés (motif `parents[N]`, `ROOT` non
  reconnu, contrôle 2 qui dérive sa liste de `paths.py`) → 16 noms (main) / 17 (codex) de fichiers data
  écrits **en clair** dans `src/`, aucun déclaré dans `paths.py` ; **doublon** `titres_inactifs.json`
  (cache_integrity.py:25 ↔ backtest.py:49) ; **1 violation directe** de `docs/architecture.md §6`
  (codex) `src/collecte/archives_brvm.py:26` ; 3 alias morts dans `scripts/`.
- **G2** — Idempotence Telegram : 13 scénarios → **6 doublons, 1 perte**. `envoye: false` = hypothèse
  pas mesure. Clé d'idempotence uniquement dans `data/alerts_state.json`. Aucun verrou inter-processus,
  aucun `fsync`, **0 id sur 281 entrées** du journal, lignes tronquées ignorées. Deux autorités de
  reprise concurrentes. **L'API Bot n'offre ni clé d'idempotence ni relecture des messages sortants.**
- **G3** — Comptable : relevé **arithmétiquement juste** (1 538 545 + 396 676 = 1 935 221 ; PV −30 249).
  Écart **−151 F** (0,0096 %) entre PV affichées et recalculées sur CMP arrondis. **Aucun code ne lit
  `apports[]`** (0 occurrence), et `apports[]` est incomplet avant le 12/11 → aucune performance depuis
  l'origine. **Dénominateur des limites = noyau seul** (692 150 F) → ONATEL (52,72 % des titres,
  41,92 % du total) **invisible** ; SGBC 37,42 % dépasse pourtant 35 %. **Le drapeau `hors_strategie`
  n'a aucun consommateur** → le stop 2 331 s'applique quand même à ONTBF. Écarts : **4 actions ONTBF
  (297 vs 301)** sans trace ; coût 825 603,87 attendu vs 825 217 affiché (386,87 F).
- **G4** — Backtesting : 7 limites de Codex confirmées et chiffrées (frais **absents** du moteur →
  1,40-3,05 % à l'entrée + 1 %/an ; liquidité non simulée → jusqu'à 12,1 séances ; fractions d'action
  101/102, résidu 3,52 % ; réinvestissement au détachement ; 9 entrées/102 > volume ; pas de benchmark ;
  pas de hors-échantillon). Résultat archivé 148,4 % vs 148,0 % (témoins) → **aucun avantage durable**.
- **G5** — Documentation : les commentaires de `69b692e`/`e7a8fa3`/script datent l'incident du « 14/12 »
  alors que `1f59ebb` est du 20/12 10:07 UTC. À corriger.

## 6. Preuves de reproduction (échantillon)

- Phase 2 : `git merge-base --is-ancestor 1f59ebb main` → non ; `git branch -a --contains 1f59ebb` →
  codex/fiabilisation seulement. Reconstitution du filet sur arbre `a62d0d8` → 6 lignes, code 1 ;
  sur `7b37934` → 0, code 0.
- Phase 4 : `verifier_chemins.py --strict` → 0 partout (main **et** codex exporté) ; `git hook run pre-push`
  → « ✓ filets verts » ; `auditer_constantes.py --comparer` → 239 (main) / 263 (codex) valeurs OK.
- Phase 5 : sonde jetable en scratch, `os._exit` en 6 moments → 6 doublons mesurés (S2, S3, S5, S6b, S9…).
- Phase 6 : recalcul Python indépendant — écarts titre par titre (ONATEL −125 F, PALC −11, SGBC −3,
  SNTS −13, SLBC +1, SMBC 0 → −151 F).
- Phase 7 : 190/190 coupons ont une date `paiement` (délai médian 2 j, non certifiée BRVM) ;
  somme des 7 cohortes = 102 lignes ; moyenne recalculée 148,37 % ≈ 148,4 % publié.
- Phase 8 (Gemini) : 4 971 caractères, réponse brute conservée.

## 7. Contre-expertise indépendante (Phase 8 — Gemini 3 flash, famille ≠ DeepSeek)

Points **acceptés** : ① l'affirmation « unicité IMPOSSIBLE » était trop forte — une base locale
transactionnelle + captation du `message_id` retourné réduit la fenêtre d'incertitude (mais ne supprime
pas le cas « envoyé, réponse perdue » : la limite reste sur la fenêtre d'un envoi en cours).
② « 0 accidentel » n'était pas prouvé → **vérifié depuis : 0 secret dans le diff**.
③ Les 4 actions ONTBF méritent l'hypothèse d'une opération sur titre — non testée ; à instruire (avis d'opéré).
④ Priorités : **dénominateur des limites** (ONATEL aveugle), **compléter `apports[]`**, **statut du stop sur
`hors_strategie`**.
Points **rejetés / nuancés** : « les conclusions de performance sont invalidées par l'absence des frais »
— non : le moteur (148,4 %) et les témoins (148,0 %) sont mesurés **sans frais tous les deux** ; ajouter
les frais aux deux ne peut pas transformer une égalité en avantage. La conclusion « pas d'avantage
durable » est plutôt **renforcée**. Gemini a raison sur le fond : un chiffre publiable doit passer par `noyau_v2`.

## 8. Limites scientifiques du backtesting (rappel)

Benchmark BRVM Composite **absent** (aucune série d'indice dans `data/`) ; pas de hors-échantillon
(fondamentaux ≥ 2021) ; frais et liquidité non simulés ; fractions d'action ; dividende réinvesti au
détachement ; 7 fenêtres se recouvrant toutes vers 2025 ; survivance de l'univers ; 4 ans d'un seul
régime haussier. **Données manquantes** : niveaux de l'indice, diviseurs, IRVM historique, certification
officielle des dates de paiement, fondamentaux ≤ 2019, carnets/slippage.

## 9. Risques résiduels (après ces 9 phases)

| Gravité | Risque | Pourquoi |
|---|---|---|
| **HAUTE** | Concentration aveugle | ONATEL ≈ 42-53 % hors de tout dénominateur de limite |
| **HAUTE** | Frais non simulés | tout chiffre de performance actuel est brut de frais |
| **MOYENNE** | 4 actions ONTBF sans trace, coût 386,87 F inexpliqué | réconciliation incomplète |
| **MOYENNE** | Dette des chemins (16-17 noms en clair + angle morts du filet) | reprise non bloquée |
| **MOYENNE** | Backup encore à réimplémenter (phase 3 = conception seulement) | cron en pause = pas de sauvegarde hebdo |
| **BASSE** | Doublons d'alertes Telegram | pas d'idempotence garantie |

## 10. Décisions nécessitant l'arbitrage de LEO

1. **Dénominateur des limites** : total général (1 935 221), portefeuille titres (1 538 545) ou noyau seul (692 150, aujourd'hui) — et étendre ou non aux hors-stratégie/spé.
2. **`apports[]`** : compléter avec le capital antérieur au 12/11 (date + montant) ou fixer une date de départ.
3. **Stop sur `hors_strategie`** : le maintenir (mécanique auto) ou le désactiver — et implémenter le drapeau ou le retirer.
4. **Base des plus-values** : chiffres du courtier (−30 249) ou recalculés sur CMP arrondis (−30 400).
5. **Stocker le CMP exact** à côté du CMP arrondi (ONTBF 2 741,58 ; PALC 8 640,58 ; SGBC 38 966,57 ; SLBC 38 124,33 ; SNTS 3 243,57).
6. **4 actions ONTBF et 386,87 F** : demander l'avis d'opéré de l'ordre 987223.
7. **Backup (phase 3)** : valider l'option retenue (snapshot sans ref `refs/heads/sauvegarde/etat-travail` + bundle sha256) et ses 8 questions (credential egnonisse, réactivation du cron…).
8. **Fusion de `codex/fiabilisation` dans main** : 1 conflit attendu (`data/portfolio_state.json`) — **décision LEO, aucune fusion faite**.
9. **Pousser les 4 branches `lot-a…d`** (locales seulement).
10. **`noyau_v2` (phase 7)** : engager les 28-38 h (18-25 h pour un chiffre publiable).

## 11. Plan de remédiation priorisé

| Priorité | Action | Effort |
|---|---|---|
| P1 | Trancher 1-3 (§10) et corriger le code : dénominateur des limites, `hors_strategie` consommé, `apports[]` lu | 2-4 h |
| P1 | Réimplémenter le backup selon la phase 3 (snapshot sans ref + bundle) + 32 tests ; puis lever la pause du cron | 4-8 h |
| P2 | Boucher les 3 angles morts de `verifier_chemins` ; déclarer les 16-17 noms dans `paths.py` ; supprimer le doublon `titres_inactifs.json` ; corriger `archives_brvm.py:26` | 3-5 h |
| P2 | Idempotence Telegram : journal d'opérations à états + clé idempotente en pied de message + verrou + fsync | 4-6 h |
| P2 | Réconcilier les 4 actions ONTBF (avis d'opéré 987223) + compléter `apports[]` | 1 h (attente document LEO) |
| P3 | `noyau_v2` (quantités entières, frais + minimums, volume, délais de paiement, hors-échantillon, benchmark) | 28-38 h |
| P3 | Corriger l'écart de datation « 14/12 » → 20/12 dans les commentaires | 10 min |

## 12. Conditions nécessaires avant toute fusion sur main

1. `pytest` vert sur `codex/fiabilisation` après rebase sur main (734 verts au 22/12 avant rebase — à refaire).
2. Le conflit `data/portfolio_state.json` résolu **en faveur du relevé 14/12** (cash 396 676, apport 394 359).
3. Les 3 angles morts du filet corrigés (sinon on fusionne une branche dont le garde-fou ne voit rien).
4. Décision écrite de LEO sur §10-1, §10-2, §10-3.
5. Le commit `1f59ebb` **conservé** (jamais de revert : 40 fichiers uniques).
6. Le hook pre-push vert **sans `--no-verify`** au moment de la fusion.

---

*Fin du rapport. Documents de référence : `PHASE2-AUDIT-GIT.md`, `PHASE3-BACKUP-CONCEPTION.md`,
`PHASE4-CHEMINS.md`, `PHASE5-IDEMPOTENCE.md`, `PHASE6-COMPTABLE.md`, `PHASE7-BACKTESTING.md`,
`PHASE8-CONTRE-EXPERTISE-MODELE-EXTERNE.md`, `REGISTRE.md`.*
