# RECTIFICATIONS DE L'AUDIT — demandées par LEO le 22/12/2026

Les quatre conclusions contestées sont rectifiées ci-dessous. Ce document prévaut sur
`audit/remediation_20261222/PHASE9-RAPPORT-FINAL.md` §7 sur les points traités.

---

## 1. Backtesting et frais — candidat rejet retiré : l'objection reste OUVERTE

**Ce que j'avais écrit (PHASE9 §7)** : « l'absence des frais ne peut pas transformer une égalité en
avantage ; la conclusion “pas d'avantage durable” est renforcée ». **C'était trop vite conclu.**

**Rectification.** Le moteur (148,4 %) et les témoins (148,0 %) ont tous deux été mesurés **sans
frais**. Ce constat ne dit rien de leurs performances **nettes** comparées : le coût d'un côté et
de l'autre n'est pas symétrique. Il dépend de la rotation (nombre d'ordres), des montants
(le minimum **1 000 F par ordre** pèse davantage sur les petits tickets), des durées de détention
(1 %/an de conservation) et des allers-retours (1,4 % par sens). Un portefeuille qui tourne plus
vite paie plus — et rien dans le moteur actuel ne le mesure.

**Statut** : objection Gemini **OUVERTE**. Aucune conclusion sur la supériorité nette des
stratégies tant qu'une `noyau_v2` n'a pas produit la simulation **comparative, frais inclus des
deux côtés** (LOT 08). La phrase « pas d'avantage durable » reste valable pour comparer des
performances **brutes**, et rien de plus.

## 2. Intégrité des 69 fichiers — le grep n'est pas une preuve d'absence de secrets

**Rectification.** Le `grep` de motifs (`sk-or|sk-ant|api_key|bot_token|password|BEGIN…`) a donné
**0 occurrence**. Ce n'est pas une preuve : un secret peut être encodé, partiel, sans motif
reconnaissable. Le grep est une **présomption**, pas un certificat.

**Ce que j'ai fait à la place — vérification individuelle** : `audit/lot01_backup/preuves/ledger_69_fichiers.csv`
(une ligne par fichier) confirme :

| | Décompte |
|---|---:|
| Fichiers ajoutés (A) | **40** — 23 src, 11 tests, 4 docs, 2 data |
| Fichiers modifiés (M) | **29** — 9 data, 9 src, 7 tests, 2 scripts, .gitignore, config.yaml |
| Déjà présents sur main | **29** (= les M) |
| Modules `.py` sans référence externe (orphelins) | **0** |
| Provenance | tous introduits par `1f59ebb` (backup du 20/12), aucun par un autre commit |

**Limites écrites** : c'est une analyse de provenance et d'usage, pas une preuve cryptographique.
Vérification complémentaire à faire hors lot : `git log -p 1f59ebb` sur chaque fichier sensible
(2 data, config.yaml, .gitignore) pour relever tout ajout de configuration.

## 3. Idempotence Telegram — reclassée **P1**

Accepté. Le lot 05 (ex-P2) passe en **priorité 1**, dans l'ordre : LOT 01 (en cours) →
LOT 02→05. Les 6 doublons et 1 perte reproduits (PHASE5) sont des anomalies **hautes**.

Précision demandée : « une base transactionnelle + message_id réduisent certains risques, mais
ne garantissent pas l'unicité absolue en présence d'une interruption après acceptation distante
et avant persistance locale ». **Noté** — le lot traitera les garanties réalisables (journal à
états, clé idempotente, verrou, fsync) et écrira les limites incompressibles (API Bot sans clé
d'idempotence, pas de relecture des messages sortants, fenêtre d'incertitude d'un envoi en cours).

## 4. Contre-expertise multi-modèles — par lot critique, pas une consultation globale

Accepté. Pour chaque lot : **deux modèles distincts** (A = DeepSeek, famille parente ; B = Google
Gemini via API) examinent **la conception** séparément, puis **le diff** est examiné par un
modèle différent de celui qui a produit le code (B). Arbitrage écrit dans le lot
(`CONTRE_EXPERTISE_MODELE_A.md`, `CONTRE_EXPERTISE_MODELE_B.md`, `DIFF_REVIEW.md`).
La consultation Gemini du 22/12 (PHASE8) reste un document **général**, pas une validation de lot.
