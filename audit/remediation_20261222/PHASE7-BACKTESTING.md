# Phase 7 — Fiabilisation scientifique du backtesting

**Date** 22/12/2026 · **Mode** lecture seule (aucune écriture dans le dépôt hors ce fichier, aucun commit, aucun changement de branche)
**Références lues sur `codex/fiabilisation` = `7b37934`** : `audit/rapport_20261214.md`, `PLAN_IMPLEMENTATION.md`,
`audit/registre_anomalies.csv`, `src/backtesting/backtest_noyau.py` (382 l.), `src/backtesting/base_noyau.py` (54 l.),
`src/analyse/fondamentaux_historiques.py`, `scripts/tester_noyau.py`, `scripts/mesurer_risque_noyau.py`,
`audit/fiabilisation/07_validation/*` (mesures conservées).
**Données lues sur `main` = `777f80b`** : `data/history_clean.pkl`, `data/fondamentaux_historiques.json`,
`data/divisions_officielles.json`, `data/fundamentals_cache.json`, `data/brvm_28ans.json`,
`data/brvm_28ans_ajuste.json`, `data/brvm_officiel_echantillon.json`, `data/regime_marche.json`, `data/titres_inactifs.json`.
Les sondes ont été exécutées **sur une copie scratch** (`git archive codex/fiabilisation` + copie des 5 fichiers de données) ;
le dépôt n'a pas été touché.

**Conventions de preuve** — **FAIT** : vérifié par lecture de code ou par exécution, chiffre reproductible.
**HYPOTHÈSE** : raisonnement sur la base des données présentes, non encore mesuré par simulation.
**NON TROUVÉ** : la donnée n'existe pas dans le dépôt (recherche exhaustive effectuée).

---

## 1. Verdict en une page

Les sept limites reconnues par Codex se répartissent en **deux familles très inégales**.

| # | Limite | Donnée nécessaire dans le dépôt ? | Correction possible sans nouvelle donnée | Effet sur la conclusion « aucun avantage durable » |
|---|---|---|---|---|
| 1 | Benchmark BRVM Composite dividendes compris | **NON TROUVÉ** (aucune série de niveau d'indice, aucune capitalisation) | **non** | **sans objet** : la conclusion reste limitée à la comparaison « noyau vs paniers aléatoires » |
| 2 | Période hors échantillon indépendante | **partielle** : historique 2017, fondamentaux 2021+ | **partiellement** (découpage chronologique 2022-2023 / 2024-2025) | ne change pas le verdict, renforce la robustesse du protocole |
| 3 | Frais incomplets | **oui** (barème dans `src/taxation.py`) | **oui** | abaisse le **niveau** des deux séries (~5-6 pts de capital), **l'écart** noyau/témoin reste presque intact |
| 4 | Contraintes de liquidité | **oui** (volume sur 100 % des barres) | **oui** | dégrade le noyau **plus** que le témoin (les témoins achètent les mêmes titres : effet quasi nul) |
| 5 | Fractions d'action | **oui** (aucune donnée manquante) | **oui** | **coût mesuré : 3,52 % du capital laissé en liquidités** ; les rendements publiés sont sur-estimés |
| 6 | Réinvestissement au détachement | **oui** : 190/190 coupons datés (`paiement`), délai médian 2 jours | **oui** (sous réserve de fiabiliser la date de paiement) | effet **faible** (≤ 6 séances de décalage) mais sens du biais à corriger |
| 7 | 9 entrées / 102 > volume observé | **oui** (volume présent) | **oui** : exécution étalée ou partielle | **9 lignes identifiées nominativement**, jusqu'à 12,1 séances pour absorber |

**Conclusion de phase.** Cinq limites sur sept (3, 4, 5, 6, 7) sont corrigeables **avec les seules données présentes** :
elles ne demandent aucun nouvel historique et ne justifient pas d'attendre. Une (2) est partiellement corrigeable par
découpage chronologique. Une seule (1) est **bloquée par une donnée absente** : le niveau du BRVM Composite n'existe nulle part
dans le dépôt. Aucun chiffre de rendement de référence n'est fabriqué ici ; la conclusion publiée « 148,4 % contre 148,0 % »
reste, à ce stade, **une mesure de niveau non comparable à l'indice** et **sur-estimée** par les limites 3, 5 et 6.

---

## 2. Socle vérifié le 22/12 (ce sur quoi la suite s'appuie)

### 2.1 Résultats conservés — **FAIT**, relus dans `audit/fiabilisation/07_validation/risque-final.csv`

| Début | Fin | Titres | Prix seul % | + coupons en cash % | Total % | Baisse max % | Annualisé % | Sharpe | Sortino | Entrées volume insuffisant |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2022-01-03 | 2026-12-11 | 6 | 76,099 | 123,179 | 134,142 | −28,707 | 18,809 | 0,850 | 1,274 | 2 |
| 2022-07-01 | 2026-12-11 | 7 | 101,538 | 154,247 | 175,390 | −19,335 | 25,588 | 1,554 | 2,426 | 0 |
| 2023-01-03 | 2026-12-11 | 14 | 123,255 | 155,592 | 177,843 | −15,278 | 29,636 | 2,172 | 3,405 | 4 |
| 2023-07-03 | 2026-12-11 | 17 | 93,225 | 121,399 | 135,810 | −17,171 | 28,309 | 2,110 | 3,194 | 2 |
| 2024-01-02 | 2026-12-11 | 16 | 103,374 | 128,044 | 137,540 | −22,209 | 34,209 | 2,381 | 3,563 | 0 |
| 2024-07-01 | 2026-12-11 | 20 | 111,848 | 133,171 | 142,555 | −21,926 | 43,679 | 3,158 | 4,751 | 0 |
| 2025-01-02 | 2026-12-11 | 22 | 108,124 | 131,070 | 135,306 | −21,828 | 55,497 | 3,768 | 5,733 | 1 |

- Somme des titres = **102** ; somme de la dernière colonne = **9**. Les chiffres « 102 » et « 9 » du rapport du 14/12 sont
  donc **exacts et reproductibles** depuis ce CSV (**FAIT**).
- Moyenne des 7 totaux = **148,37 %** (recalcul : 1 038,586 / 7). Le « 148,4 % » publié est conforme (**FAIT**).
- Empreintes des entrées archivées dans `reference.txt` (dont `history_clean.pkl` = `aa06f029…`). **Point de vigilance** :
  ces empreintes datent du 14/12 ; les données de `main` ont changé depuis (relevé du 14/12, `2d4991b`) → toute nouvelle
  mesure doit ré-archiver ses propres empreintes, sinon la comparaison avant/après sera bancale.

### 2.2 Inventaire réel des données utiles (**FAIT**, mesuré)

| Donnée | Fichier | Contenu mesuré |
|---|---|---|
| Historique de cours + volumes | `data/history_clean.pkl` | 48 titres, **93 923 barres**, `2017-01-02 → 2026-12-21`, **100 % des barres avec `volume` > 0** |
| Fondamentaux point-in-time | `data/fondamentaux_historiques.json` | 47 titres, **190 coupons**, 38 titres ≥ 3 coupons, **23 titres ≥ 3 exercices de BPA** (le docstring du module annonce 35/48 : **écart non expliqué**), BPA 2020-2025, fourchette des détachements `2017-09-27 → 2026-10-22` |
| Dates de paiement des coupons | même fichier, champs `record` et `paiement` | **190/190 renseignés**, délai détachement→paiement **1 à 6 jours, médiane 2, moyenne 2,7** |
| Opérations sur titres | `data/divisions_officielles.json` | **38 divisions** datées avec facteur, périmètre post-2017 ; 8 opérations neutres écartées, **regroupements écartés** (BOAM 2017-09-20 ×0,5 et 2021-10-06 ×0,184466), titres douteux listés |
| Cache fondamentaux courant | `data/fundamentals_cache.json` | 48 titres, `{per, dps, scraped_at}` — **pas de capitalisation** |
| Séries longues | `data/brvm_28ans.json` / `_ajuste.json` | 77 dates semestrielles 1998→2026, **cours par titre** — **ce n'est pas un indice** |
| Échantillon officiel | `data/brvm_officiel_echantillon.json` | ~12 dates, `{prec, cours, vol}` par titre — contrôle, pas indice |
| Régime de marché | `data/regime_marche.json` | état `baissier`, moyenne, écart, date — **pas un niveau d'indice** |
| Titres inactifs | `data/titres_inactifs.json` | SEMC et SICC, dernière barre `2026-09-15` (vérifié 22/12) |

Contrôles complémentaires (**FAIT**) :
- **Le cache de cours est ajusté des divisions** : BOAM 2021-10-06 (regroupement 19 pour 103) ne montre aucun saut
  (1 980 → 1 840), BICC 2017-10-06 (10 pour 1) est déjà divisé (8 944 → 8 500), et SNTS cote 4 385-4 700 en octobre 2026
  alors que le cours réel du 07/10/2026 était 44 980 → **le cache est exprimé en unités post-fractionnement**.
  C'est cohérent avec `aligner_snts()` (base_noyau.py:10-33) qui divise les coupons antérieurs au 26/10/2026.
- **BBGC** : présent dans l'historique, **absent des fondamentaux** → jamais sélectionnable.
- **Aucun niveau d'indice BRVM Composite dans `data/`** (recherche `composite` sur `data/*.json` : zéro occurrence).
- **Aucune capitalisation boursière dans `data/`** → la pondération officielle de l'indice est **irreconstructible**.

### 2.3 Ce que le moteur fait réellement — **FAIT**, par lecture de `src/backtesting/backtest_noyau.py`

- `simuler_position`, l. 103-150 : `actions = capital / cours_entree` (l. 126-127) → **quantités fractionnaires**.
- l. 130-147 : boucle dividendes ; `ic = _index_dates(dates, dx)` (l. 134) indexe le **cours du jour de détachement**
  ; `nouvelles = net / cours_j` (l. 142) → **réinvestissement au détachement**, `paiement` jamais lu.
- `backtester_noyau`, l. 194-214 : sélection point-in-time correcte (`fondamentaux_a_la_date`, l. 206) sur la première
  séance commune ; l. 220 : `part = capital / len(retenus)` → **tout le capital est investi**, aucune part ne reste en cash
  par construction ; l. 240 : `liquidites = part × (titres retenus − titres effectivement simulés)`.
- `panier_aleatoire_noyau`, l. 344-382 : témoin = 100 tirages de paniers équipondérés, **même fonction `simuler_position`**
  → le témoin porte exactement les mêmes biais que le noyau (ce qui neutralise une partie de l'effet sur **l'écart**,
  mais pas sur le **niveau**).
- Recherche textuelle dans `backtest_noyau.py` : **`commission` 0 occurrence, `frais` 0, `volume` 0, `floor` 0**
  (seules 3 occurrences de `round(` pour l'affichage) → les limites 3, 4, 5, 7 sont **absentes du code, pas seulement
  approximées**.
- `scripts/mesurer_risque_noyau.py`, l. 45-49 : le volume n'est utilisé que comme **compteur d'alerte**
  (`(barre.volume or 0) < capital_initial / cours_entree`), jamais comme contrainte.
- l. 33 : `fin = max(date des barres)` → **les 7 cohortes partagent la même date de fin** ; `tester_noyau.py`, l. 37-38 :
  les 7 dates d'entrée se recouvrent (2022-01 → 2025-01 pour une fin 2026-12) → **aucune période indépendante**.

---

## 3. Les sept limites, une par une

### L1 — Absence de benchmark BRVM Composite dividendes compris

**Où c'est dans le code.** `backtest_noyau.py:344-382` (`panier_aleatoire_noyau`) : le seul comparateur est un tirage
aléatoire de titres ; `tester_noyau.py:59-63` en prend la médiane et calcule une p-value empirique. Aucun indice n'entre
dans la comparaison.

**Ce que ça change dans les résultats.** Le « témoin » mesure *« le hasard parmi les titres cotés aujourd'hui »*, pas
*« le marché »*. Deux écarts structurels :
1. **Survivor-bias** : l'univers est constitué des 48 titres présents dans le cache ; les titres radiés ou durablement
   illiquides (SEMC et SICC s'arrêtent au 15/09/2026) n'ont pas d'équivalent sortie de l'univers. Un panier aléatoire
   tiré dans cet univers **survit par construction**, ce qui **relève la barre du témoin** et rend le noyau artificiellement
   plus proche du hasard.
2. **Pas de pondération de marché** : un panier équipondéré de 6 à 22 titres n'a ni la pondération ni la couverture de
   l'indice.
Sens du biais : **indéterminé** pour l'écart, mais la conclusion « aucun avantage durable » **n'est pas une défaite contre
le marché**, elle est une absence d'écart contre un placebo. C'est une conclusion plus faible que ce que le lecteur croit lire.

**La donnée existe-t-elle ?** **NON TROUVÉ.** Vérifié : `data/brvm_28ans.json` et `data/brvm_28ans_ajuste.json` contiennent
77 dates semestrielles de **cours par titre** (ex. `19980930 : {BICC: 32000, …}`), pas une série de niveaux d'indice ;
`brvm_officiel_echantillon.json` donne `{prec, cours, vol}` par titre à ~12 dates ; `regime_marche.json` ne stocke qu'un
état et une moyenne ; **aucune capitalisation boursière** dans `data/` ; aucune série « BRVM Composite » nulle part.

**Verdict.** Sans la série de niveaux de l'indice (et, pour un indice pondéré, son historique de diviseurs ou les
capitalisations), la comparaison « noyau vs BRVM Composite dividendes compris » est **impossible à produire**. Ce qu'on
peut faire honnêtement avec les données présentes : un **benchmark équipondéré exhaustif reconstructible** (les 48 titres
du cache, dividendes réinvestis selon les mêmes règles v2, sans sélection), explicitement étiqueté comme **substitut**,
jamais comme « le BRVM Composite ». Effort : faible (réemploi direct du moteur v2).

### L2 — Absence de période hors échantillon indépendante

**Où c'est dans le code.** `tester_noyau.py:36-38` (`CAPITAL`, `COHORTES`), `mesurer_risque_noyau.py:33` (fin unique) :
sept cohortes de 2022-01 à 2025-01, toutes évaluées jusqu'à la **même** dernière barre. Les fenêtres se recouvrent,
partagent les mêmes titres, la même date de fin, le même régime haussier ; les comparaisons multiples ne sont pas corrigées
(le rapport du 14/12 le reconnaît : « aucune des sept cohortes ne franchit le seuil empirique de 5 % »).

**Ce que ça change.** Trois cohortes sur sept (2022-07, 2023-01, 2023-07) sont des **redémarrages dans le même régime**
que les autres, pas des tirages indépendants. Un « seuil empirique de 5 % » calculé sur des fenêtres qui se recouvrent
n'a pas la valeur d'un test à 5 %.

**La donnée existe-t-elle ?** **Partiellement.**
- Cours : `history_clean.pkl` remonte au **2017-01-02** → le support prix existe pour 5 années de plus.
- Fondamentaux : `fondamentaux_historiques.json` s'arrête aux exercices **BPA 2020-2025**. Avec la règle conservatrice du
  module (`DATE_PUBLICATION_BPA = "{annee}-06-30"`, `fondamentaux_historiques.py:58-66`), le premier exercice exploitable
  est **2020, connu le 30/06/2021** → **aucune sélection fondamentale n'est possible avant juin 2021**. Le docstring du
  module le dit lui-même : « la source ne remonte pas avant 2021 : la période exploitable est 2022-2026 ».
  → **Le krach de mars 2020 n'est pas mesurable** avec les données du dépôt.

**Verdict.** Faisable et à faire : **découpage chronologique** (ex. formation 2022-01→2023-12, validation
2024-01→2026-12) avec règle unique figée avant lecture des résultats — plus une **sensibilité** par cohorte. Mais **pas
une vraie période hors échantillon** : elle reste dans le même régime de marché et sur les mêmes titres. Toute phrase du
type « validé hors échantillon sur un cycle complet » serait **fausse**.

### L3 — Simulation incomplète des frais

**Où c'est dans le code.** **Nulle part** : `commission` / `frais` = **0 occurrence** dans `backtest_noyau.py` (mesuré).
Le barème existe pourtant et est déjà calibré dans le dépôt :
- `src/taxation.py:24-32` : `BROKERAGE_RATE = 0,008`, `BROKERAGE_MIN = 1 000 F`, `TVA_RATE = 0,18`,
  `BRVM_FEES_RATE = 0,00456`, `CUSTODY_PER_QUARTER = 0,002` (+ plancher 2 500 F/trimestre) ;
- `src/taxation.py:35-49` : `commission(montant)` = `max(montant × 0,008 ; 1 000) × 1,18 + montant × 0,00456` ;
- `src/regles.py:56-58` : `FRAIS_PAR_SENS = 0,014`, `FRAIS_MINIMUM = 1 000`.
Le module de backtest n'importe **rien** de cela.

**Ce que ça change — mesuré (FAIT, sonde sur les 7 cohortes avec le barème du dépôt).**

| Cohorte | Titres | Part par ligne | Frais d'achat (barème, min 1 000 F/ordre) | % du capital | Conservation (0,20 %/trim, min 2 500 F) | Total ≈ sur la durée |
|---|---:|---:|---:|---:|---:|---:|
| 2022-01-03 | 6 | 166 667 F | 14 000 F | 1,40 % | 10 000 F/an = 1,00 % | ≈ 6,3 % |
| 2022-07-01 | 7 | 142 857 F | 14 000 F | 1,40 % | idem | ≈ 5,8 % |
| 2023-01-03 | 14 | 71 429 F | 21 080 F | 2,11 % | idem | ≈ 6,0 % |
| 2023-07-03 | 17 | 58 824 F | 24 620 F | 2,46 % | idem | ≈ 5,9 % |
| 2024-01-02 | 16 | 62 500 F | 23 440 F | 2,34 % | idem | ≈ 5,3 % |
| 2024-07-01 | 20 | 50 000 F | 28 160 F | 2,82 % | idem | ≈ 5,2 % |
| 2025-01-02 | 22 | 45 455 F | 30 520 F | 3,05 % | idem | ≈ 5,0 % |

Lecture honnête : **le plancher de 1 000 F par ordre fait tout le dégât** — plus la cohorte est diversifiée, plus la
ligne est petite, plus le coût relatif monte (1,40 % → 3,05 %). La conservation seule coûte **1,00 % du capital par an**
sur 1 M F (plancher 2 500 F/trimestre > 0,20 % × capital).

**Conséquence sur les chiffres publiés (HYPOTHÈSE, à confirmer par simulation).** Un coût de 5 à 6,3 % du capital sur la
durée retire, au premier ordre, **5 à 6 points** aux 134-178 % publiés. En revanche, comme `panier_aleatoire_noyau`
appelle la **même** `simuler_position`, le témoin paierait **le même prix** : **l'écart noyau/témoin ne bougerait
guère**, seul le **niveau** baisse. Autrement dit : corriger L3 ne renverse pas le verdict, mais **interdit de publier
148 % comme un rendement atteignable** et **interdit de comparer le revenu annuel 10,36 % aux 8,38 % du témoin sans
avoir passé les deux au même barème**.

**Donnée manquante ponctuelle.** Le **taux d'IRVM** est instable dans l'historique (le commentaire de `src/taxation.py:16-19`
cite 10 % en 2019, 15 % en janvier 2025, 12 % en 2026) et le module applique **12 % à toutes les dates**, y compris avant
2022. Barème et TVA non plus ne sont pas datés. Pour un backtest 2022-2026 c'est acceptable ; pour remonter avant 2022,
**NON TROUVÉ** : aucun historique de taux par date.

### L4 — Simulation incomplète des contraintes de liquidité

**Où c'est dans le code.** `backtest_noyau.py` entier : **0 occurrence de `volume`** (mesuré). `simuler_position` (l. 103-150)
achète `capital / cours_entree` actions sans jamais regarder si la séance a de quoi absorber la quantité.
`mesurer_risque_noyau.py:45-49` **compte** les dépassements mais ne les corrige pas.

**Ce que ça change — mesuré (FAIT).** Sur la séance d'entrée, le rapport `quantité demandée / volume du jour` atteint :

| Cohorte | Titre | Part | Cours | Actions | Volume du jour | Séances nécessaires |
|---|---|---:|---:|---:|---:|---:|
| 2022-01-03 | BOAN | 166 667 | 5 150 | 32,36 | 5 | **6,5** |
| 2022-01-03 | STAC | 166 667 | 720 | 231,48 | 25 | **9,3** |
| 2023-01-03 | BICC | 71 429 | 6 840 | 10,44 | 5 | 2,1 |
| 2023-01-03 | SPHC | 71 429 | 4 995 | 14,30 | 14 | 1,0 |
| 2023-01-03 | CABC | 71 429 | 1 170 | 61,05 | 8 | **7,6** |
| 2023-01-03 | STBC | 71 429 | 6 900 | 10,35 | 2 | **5,2** |
| 2023-07-03 | STAC | 58 824 | 1 005 | 58,53 | 30 | 2,0 |
| 2023-07-03 | CABC | 58 824 | 1 010 | 58,24 | 55 | 1,1 |
| 2025-01-02 | NEIC |45 455 | 750 | 60,61 | 5 | **12,1** |

Le pire cas (NEIC, 02/01/2025) : il faudrait **12 séances** au rythme de la séance d'entrée pour constituer la ligne.
La convention « exécution à la clôture de la séance de sélection » (l. 122-127) suppose donc une exécution **instantanée
d'un ordre 12 fois supérieur au volume échangé** — physiquement impossible. Les 9 lignes concernées sont aussi, par
construction, les plus **illiquides**, donc les plus sensibles au prix de report (forward-fill du drawdown, l. 300-309) :
la surestimation du rendement est concentrée là.

**La donnée existe-t-elle ?** **Oui, entièrement** : `volume` est présent sur **93 923/93 923 barres** (100 %), aucune
valeur manquante. **Correction faisable sans nouvelle donnée.**

### L5 — Fractions d'action

**Où c'est dans le code.** `backtest_noyau.py:126-127` (`actions = capital / cours_entree`), `l. 142`
(`nouvelles = net / cours_j`), `l. 145` (`pos.actions += nouvelles`) : aucune troncature, aucune contrainte d'entier.

**Ce que ça change — mesuré (FAIT, sonde sur les 102 lignes).**
- **101 lignes sur 102** détiennent un nombre d'actions non entier.
- **0 ligne** a moins d'une action (aucune ne disparaît par arrondi) — le risque « ligne impossible » n'est pas réalisé
  au capital de 1 M F, mais il le serait avec un capital plus petit ou plus de titres.
- **Résidu de trésorerie après arrondi à l'entier**, par cohorte :

| Cohorte | Part | Résidu non investi | % du capital |
|---|---:|---:|---:|
| 2022-01-03 | 166 667 | 4 190 F | 0,42 % |
| 2022-07-01 | 142 857 | 17 949 F | 1,79 % |
| 2023-01-03 | 71 429 | 20 200 F | 2,02 % |
| 2023-07-03 | 58 824 | 47 750 F | 4,78 % |
| 2024-01-02 | 62 500 | 47 068 F | 4,71 % |
| 2024-07-01 | 50 000 | 54 457 F | 5,45 % |
| 2025-01-02 | 45 455 | 54 495 F | 5,45 % |

**Total : 246 109 F de capital jamais investi sur 7 000 000 F engagés = 3,52 %** (et jusqu'à 5,45 % sur les cohortes
récentes, celles qui portent les plus gros nombres de titres). L'ancien moteur investit ces 3,5 % comme s'ils étaient
placés ; en réalité ils restent en espèces (non rémunérées). **Le biais est donc à la baisse sur les rendements publiés
et il grandit avec la diversification** — exactement l'effet qui fait le mieux paraître le noyau.

**Donnée manquante ?** Aucune. **Faisable immédiatement.**

### L6 — Réinvestissement au détachement plutôt qu'à l'encaissement réel

**Où c'est dans le code.** `backtest_noyau.py:130-147` : `ic = _index_dates(dates, dx)` (l. 134) prend le **cours du jour
de détachement** et `nouvelles = net / cours_j` (l. 142) y achète immédiatement. Le champ `paiement` de chaque coupon
n'est **jamais lu** (champs utilisés : `ex_date`, `montant`).

**Ce que ça change.** Le dividende détaché n'est **pas encore crédité** : il ne peut pas acheter au cours du détachement.
Sur les données du dépôt, le décalage est **court** : délai détachement→paiement de **1 à 6 jours, médiane 2, moyenne 2,7**
sur les **190 coupons** (FAIT, mesuré). Effet attendu sur un rendement cumulé sur ~4 ans : **faible** (quelques séances
de cours sur le montant réinvesti), sens du biais non systématique. **Mais** deux points bloquent une correction propre :
1. Le champ `paiement` provient de la source `stockanalysis` (`history:[{dt, amt, record, pay}]`, voir
   `fondamentaux_historiques.py:26-30`) et **n'a jamais été rapproché d'un calendrier officiel BRVM**. Les avis BRVM
   cités dans `PLAN_IMPLEMENTATION.md` (calendriers de septembre 2025 et juillet 2026) montrent des **dates de paiement
   distinctes** des dates de détachement, avec des retenues différentes selon les titres (ex. FILTISAC 1 320 et 680,67
   séparés — et l'on retrouve bien 2 000,67 dans nos données, ce qui **corrobore les montants** mais **pas les dates**).
   → la date `paiement` est **utilisable comme borne inférieure** mais demanderait validation sur un avis de paiement réel.
2. Le module applique `IRVM = 12 %` uniforme : les retenues réelles varient (le rapport du 14/12 le note déjà).
   → **HYPOTHÈSE** : date de paiement fiable à ±3 jours ; **NON TROUVÉ** : confirmation officielle par titre.

**Donnée manquante ?** Non pour la décalage lui-même (190/190 dates présentes) ; oui pour sa **certification officielle**.

### L7 — Neuf entrées sur 102 dépassant le volume observé

**Où c'est dans le code.** `scripts/mesurer_risque_noyau.py:45-49` : compteur, aucune contrainte ; `backtest_noyau.py`
ignore le volume (0 occurrence).

**Ce que ça change.** Les 9 lignes sont **identifiées nominativement** (FAIT, sonde reproductible, total = 9 = la somme
de la colonne du CSV archivé). Voir le tableau de L4 pour les 9. Deux lignes (BOAN 2022-01-03 et NEIC 2025-01-02) exigent
plus de **6 séances** au volume du jour, soit une exécution qui **change le prix** — la clôture du jour d'entrée n'est pas
atteignable. Ces 9 lignes représentent 9 % des lignes, mais elles sont concentrées sur les cohortes 2022-01 à 2023-07
(8 des 9), donc sur les rendements **les plus forts** (134 % à 178 %) : le biais de liquidité joue **contre le noyau
publié**, plus que contre le témoin (qui, lui, achète aléatoirement des titres parfois liquides).

**Donnée manquante ?** Aucune : le volume est là. Ce qui manque est une **règle d'exécution** (participation maximale
par séance), pas une donnée.

---

## 4. Méthodologie cible — moteur `noyau_v2`

Objectif : un moteur où **chaque chiffre est reconstituable à la main** et où une même décision d'investisseur est
rejouée séance par séance, sans emprunt au futur.

### 4.1 Principes non négociables

1. **Comptabilité par séance** : pour chaque titre, chaque séance, une ligne `{date, code, quantite, dernier_cours_connu,
   cash, valeur}` ; `valeur = cash + Σ(quantite × dernier_cours_connu)` ; `cash ≥ 0` **vérifié chaque séance**.
2. **Aucune décision ne lit une donnée postérieure** : les filtres n'utilisent que `fondamentaux_a_la_date` (déjà
   point-in-time, `fondamentaux_historiques.py`), les cours d'exécution sont au plus tôt la séance **suivante** la
   décision.
3. **Toute hypothèse est un paramètre nommé, archivé et remis dans le rapport** (frais, participation, délai, taux) :
   pas de constante enfouie.
4. **Le témoin subit exactement le même coût** que le noyau (mêmes frais, mêmes contraintes, mêmes délais) — sinon la
   comparaison est truquée dans l'autre sens.

### 4.2 Spécification bloc par bloc

| Bloc | Règle cible | Donnée disponible |
|---|---|---|
| **Quantités entières** | `q = floor(montant_investissable / (cours × (1 + frais_unitaire)))` ; le reliquat reste en **cash** et n'est jamais investi ; interdiction de ligne à 0 action (la part est reversée au cash et comptée) | ✅ rien à chercher |
| **Frais proportionnels + minimums** | `commission(montant)` de `src/taxation.py:35-49` (courtage 0,80 % **min 1 000 F**, TVA 18 %, BRVM 0,456 %) à **l'achat** et **à la vente** ; **conservation** `max(0,20 % de la valeur du portefeuille ; 2 500 F) / trimestre` ; **IRVM** appliqué sur chaque coupon (paramètre daté, voir 4.4) | ✅ barème présent ; ⚠️ taux par date **NON TROUVÉ** avant 2022 |
| **Contraintes de volume** | participation maximale **α** de la séance (α = 25 % par défaut, sensibilité 10/25/50 %) ; un ordre non rempli est **reporté** à la séance suivante au cours de clôture suivant, avec un **plafond de N séances** (N = 20) au-delà duquel la ligne est **abandonnée et la part reste en cash** ; alerte si `quantité > volume × α` | ✅ volume sur 100 % des barres |
| **Délais d'encaissement** | le dividende est **créé** à `ex_date` (droit acquis), **crédité au cash** à `paiement` (champ du dépôt), et **réinvesti à la première séance de cotation ≥ date de crédit**. Sur `ex_date` → `paiement`, l'argent est **en transit** : ni cash, ni actions, mais **compté dans la valeur du portefeuille** (créance) | ✅ 190/190 dates `paiement` (⚠️ non certifiées BRVM) |
| **Liquidités réellement disponibles** | le cash non investi **reste le cash** (rendement 0, comme aujourd'hui) ; aucune levée de toute-puissance : un achat ne peut jamais rendre le cash négatif ; **le résidu d'arrondi est suivi** et apparaît en ligne dans le rapport | ✅ |
| **Opérations sur titres** | appliquer `divisions_officielles.json` **à la date d'effet** : `quantité × facteur` et `cours / facteur` pour les divisions **et** les regroupements (aujourd'hui les regroupements sont *écartés* : BOAM 2017-09-20 et 2021-10-06) ; contrôle : la valeur du portefeuille ne doit **pas** se sauter à la date d'opération | ✅ 38 divisions datées, ⚠️ regroupements à réintégrer, `_titres_douteux` à statuer |
| **Dates réelles d'information** | filtres sur `fondamentaux_a_la_date` (BPA connu au 30/06 N+1 ; coupon connu à `ex_date`) ; **aucune** interpolation ; un titre sans fondamentaux à la date est **non sélectionnable** (BBGC exclu, déjà le cas) | ✅ règles présentes |
| **Benchmark comparable** | (a) **SUBSTITUT** : panier équipondéré exhaustif de tous les titres du cache remplissant la condition d'existence à la date, mêmes règles v2 ; (b) si un jour la série est obtenue : le BRVM Composite, dividendes réinvestis | ⚠️ (a) ✅ / (b) **NON TROUVÉ** |
| **Validation chronologique hors échantillon** | fenêtre de **formation** (2022-01 → 2023-12) et fenêtre de **validation** (2024-01 → 2026-12) figées ; règles et paramètres **écrits avant** de lire la validation ; rapport des deux séparément ; aucune ré-optimisation ensuite ; sensibilité par cohorte conservée pour comparaison avec l'ancien protocole | ✅ partiellement (pas de pré-2021) |

### 4.3 Invariants et tests de non-régression (livrables du moteur v2)

Un test par invariant, tous **exécutables hors réseau** :
1. `Σ(quantités × dernier_cours) + cash = valeur_du_compte` **à chaque séance** (test chaque jour, pas seulement le dernier).
2. `cash ≥ 0` et `quantité entière ≥ 0` à chaque séance.
3. **Prolonger l'historique après la date de fin ne change rien** (déjà BT-001, à conserver).
4. **Arrondi** : un titre coûtant plus que la part laisse `q = 0` → la part reste en cash, le total ne bouge pas d'un franc.
5. **Frais** : un aller-retour à cours constant rend `−2 × commission − conservation`, jamais 0.
6. **Volume** : une ligne demandant 10× le volume du jour s'exécute sur ≥ 10 séances ou est abandonnée, cash à l'appui.
7. **Délai** : un coupon de 1 000 F détaché le J et payé le J+2 n'achète **pas** au cours de J.
8. **Opération sur titres** : à la date d'effet, la quantité est multipliée par le facteur et la valeur **reste continue**.
9. **Symétrie** : noyau et témoin passent par la **même** fonction d'exécution (test de contrat : un seul moteur,
   deux politiques de sélection).

### 4.4 Paramètres à écrire AVANT de lancer (décision à arbitrer par LEO)

- `α` (participation maximale au volume) : 25 % par défaut, sensibilités 10 % / 50 %.
- `N` (plafond de report) : 20 séances.
- **IRVM** : 12 % (valeur du dépôt) ; sensibilité 10 % / 15 % pour couvrir l'historique contradictoire.
- **Délai de crédit** : champ `paiement` du dépôt ; sensibilité « détachement + 2 séances ».
- **Capital de référence** : 1 000 000 F (inchangé, pour permettre la comparaison avant/après) + une sensibilité à
  500 000 F et 2 000 000 F (le plancher de 1 000 F/ordre change le coût relatif).

### 4.5 Sorties — comparaison avant/après

Le dossier `audit/fiabilisation/07_validation/` **n'est jamais écrasé** : il devient la référence « avant ».
La nouvelle production va dans un dossier distinct (proposé : `audit/fiabilisation/08_noyau_v2/`) avec :
`parametres.json` (tous les paramètres + empreintes SHA-256 des 5 fichiers d'entrée), `mesures_v2.csv`,
`journal_comptable.csv.gz` (une ligne par titre et par séance, pour rejouer), `comparaison_avant_apres.csv`
(sept cohortes × {avant, v2, écart}) et `benchmark_substitut.csv`.

---

## 5. Données manquantes et conclusions devenues impossibles

| # | Donnée manquante | Où elle devrait être | Conclusion impossible de ce fait |
|---|---|---|---|
| 1 | **Série du niveau du BRVM Composite** (au moins quotidienne 2017→2026) | `data/` (absent, `NON TROUVÉ`) | « le noyau bat / ne bat pas l'indice du marché » ; toute comparaison à l'indice |
| 2 | **Historique des diviseurs ou des capitalisations** de l'indice | `data/` (absent, `NON TROUVÉ`) | reconstituer l'indice soi-même ; pondérer un panier comme le marché |
| 3 | **Historique de l'IRVM par date et par titre** (10 % 2019 / 15 % janv. 2025 / 12 % 2026) | `src/taxation.py:16-19` (commentaire seul) | un backtest net d'impôt **exact** avant 2022 ; toute comparaison de rendement net historique |
| 4 | **Certification officielle des dates de paiement** (avis de paiement / calendriers BRVM par titre) | `data/` (seulement `paiement` du fournisseur) | un réinvestissement « au jour réel du crédit » certifié ; la date retenue reste une **reconstitution** |
| 5 | **Cours exécutables intrajournaliers / carnet d'ordres** | absent (`NON TROUVÉ`) | toute simulation de **slippage** ; l'exécution reste au cours de clôture |
| 6 | **Fondamentaux antérieurs à 2021** (BPA 2019 et avant, coupons avant le premier exercice) | absent (`NON TROUVÉ`) | une période **hors échantillon indépendante** ; la mesure d'un krach (2020) ; toute validation « sur cycle complet » |
| 7 | **Statut de radiation / déclaration de défaut par titre et par date** | absent (seulement `titres_inactifs.json` = 2 titres) | un univers **sans survivance** ; la neutralisation complète du biais de sélection |
| 8 | **Tarification datée des frais** (courtage, TVA, conservation avant 2022) | `src/taxation.py` (barème « actuel », non daté) | un backtest à frais **exacts** avant 2022 ; l'extrapolation des coûts au-delà de l'échantillon |
| 9 | **Taux secondaires / réglementation sur le capital** (registre des titres, exécutions multiples) | absent | une réconciliation avec un relevé historique antérieur au 14/12 |

**Corollaire important** : la ligne 1 seule bloque la phrase « le noyau ne fait pas mieux que le marché ». La formulation
**honnête et disponible** est : « la sélection ne se distingue pas d'un placebo aléatoire tiré des mêmes titres, après
correction des frais, de la liquidité et des arrondis » — **ou** son contraire si v2 dit le contraire.

---

## 6. Plan de mise en œuvre (plan, pas implémentation) et estimation d'effort

| Lot | Contenu | Fichiers touchés (proposés) | Test de non-régression obligatoire | Effort |
|---|---|---|---|---:|
| **P7-1 · Socle comptable** | moteur séance par séance : quantités entières, cash persistant, journal comptable, valeur = cash + Σ quantités ; exécution à **J+1** après décision | `src/backtesting/noyau_v2.py` (nouveau, ~250 l.) | les 9 invariants de §4.3, dont `Σ = valeur` chaque séance | **6-8 h** |
| **P7-2 · Frais** | brancher `commission()` + conservation trimestrielle + IRVM paramétré, sur l'achat **et** la vente, dans le noyau **et** le témoin | `noyau_v2.py`, `tests/test_frais_backtest.py` (nouveau) | aller-retour à cours constant = `−2×commission − conservation` ; jamais 0 | **3-4 h** |
| **P7-3 · Liquidité** | plafond de participation α, ordres partiels reportés, plafond N, abandon → cash ; alerte au-delà | `noyau_v2.py`, `tests/test_liquidite_backtest.py` | demande 10× le volume → ≥ 10 séances ou abandon, cash à l'appui | **4-6 h** |
| **P7-4 · Dividendes** | crédit à `paiement` (créance en transit), réinvestissement à la première séance cotée ≥ crédit ; sensibilité au délai | `noyau_v2.py`, `tests/test_dividendes_backtest.py` | coupon détaché J payé J+2 → pas d'achat au cours de J | **3-4 h** |
| **P7-5 · Opérations sur titres** | réintégrer les regroupements écartés, appliquer quantité × facteur / cours ÷ facteur à la date d'effet ; statuer sur les `_titres_douteux` | `noyau_v2.py`, `src/collecte/divisions_officielles.py` (lecture), test dédié | valeur du portefeuille **continue** à la date d'opération | **4-5 h** |
| **P7-6 · Benchmark + hors échantillon** | panier équipondéré exhaustif étiqueté **substitut** ; convolution formation 2022-2023 / validation 2024-2026 figée avant lecture ; `parametres.json` + empreintes | `scripts/noyau_v2_benchmark.py`, `scripts/noyau_v2_validation.py` | une cohorte rejouée deux fois donne le même CSV ; changer fin ≠ changer le début | **5-7 h** |
| **P7-7 · Rapport avant/après** | tableau 7 cohortes × {avant (07_validation), v2, écart}, les 4 sensibilités (α, IRVM, délai, capital), et une section « ce que la correction a changé » | `audit/fiabilisation/08_noyau_v2/*` + ce document en annexe | rejeu complet reproductible en local, hors réseau | **3-4 h** |
| **Total** | | | | **28-38 h** (≈ 4-5 jours-homme, ~1 semaine en temps réellement disponible) |

**Séquence minimale pour obtenir un chiffre publiable** : P7-1 → P7-2 → P7-3 → P7-6 (≈ **18-25 h**).
Les lots P7-4 et P7-5 corrigent des biais **de second ordre** (délai ≤ 6 jours, divisions déjà ajustées dans le cache) :
ils sont nécessaires à la rigueur, pas au verdict.

**Ce qui ne coûte rien et doit être dit tout de suite** : les résultats publiés
(`audit/fiabilisation/07_validation`) sont **sur-évalués** d'au moins les frais (1,40 à 3,05 % à l'entrée + 1,00 %/an de
conservation) et le résidu d'arrondi (3,52 % du capital) ; ils sont **comparés à un placebo, pas à l'indice** ; ils sont
**mesurés sur 4 ans de marché haussier avec 7 fenêtres qui se recouvrent**. Aucun chiffre de cette série ne doit être
présenté comme un rendement atteignable ou comme une preuve d'avantage.

---

## 7. Limites irréductibles (même avec un moteur parfait)

1. **4 ans, un seul régime.** 2022-2026 est haussier ; le krach de 2020 n'est pas couvert (fondamentaux à partir de 2021).
   Un noyau défensif se juge sur 10-20 ans et à travers un krach : **c'est hors de portée avec ces données**.
2. **Survivance.** L'univers est celui des 48 titres présents dans le cache aujourd'hui. Les titres radiés/illiquides
   ne sont représentés que par SEMC et SICC (dernière barre 15/09/2026). Aucune correction ne supprimera ce biais sans
   un historique des radiations (**NON TROUVÉ**).
3. **Prix de report.** Pour les titres peu liquides, la « dernière cote connue » est une convention comptable, pas un
   prix exécutable. Le drawdown et le rendement des lignes illiquides restent **optimistes**.
4. **Petites tailles et planchers.** À 1 M F réparti sur 20 lignes, le plancher de 1 000 F/ordre et 2 500 F/trimestre
   pèse 3 à 5 % : ce n'est pas une erreur de modèle, c'est **la réalité des coûts Bridge Securities** à cette taille.
   Toute stratégie « noyau » doit être jugée **à son échelle réelle de capital**.
5. **Sept fenêtres qui se recouvrent** ne sont pas sept tirages indépendants : les p-values publiées ne sont pas des
   p-values au sens strict. Corriger les comparaisons multiples ne rendra pas le résultat plus favorable.
6. **Le dividende ETIT du 16/06/2022** reste isolé (100,8944 XOF, conversion depuis 0,16 cent USD non justifiée) :
   tant qu'un avis de paiement réel ne donne pas le montant crédité, la série ETIT est **tronquée**.
7. **Le backtest ne prouve jamais une stratégie** : il teste une **cohérence**. Un bon protocole réduit la probabilité de
   se tromper, il ne certifie pas un rendement futur — surtout sur une place de 48 titres.

---

## 8. Ce qui ne doit pas être publié en attendant

- « 148,4 % contre 148,0 % » comme **preuve d'absence d'avantage** : à ce stade c'est une **absence d'écart contre un
  placebo**, pas contre le marché (L1), et les deux séries sont **sur-évaluées** (L3, L5, L6).
- « Rendement de référence », « surperformance », « validé » : aucun de ces mots n'est adossé à une donnée présente.
- Toute comparaison au **BRVM Composite** : aucune série d'indice n'existe dans le dépôt. Toute mention chiffrée serait
  une fabrication.
