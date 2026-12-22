# PHASE 6 — Audit comptable et règles métier

**Date** : 22/12/2026 · **Périmètre** : relevé BSTrade du 14/12/2026, `data/portfolio_state.json`,
`data/spec_positions.json`, `data/portfolio.json`, `src/regles.py`, `src/portfolio.py`,
`src/strategie/speculation.py`.
**Régime** : LECTURE SEULE. Aucune règle financière, aucune donnée, aucun commit, aucune branche.
Seul fichier écrit : celui-ci.

**Conventions de preuve utilisées dans ce rapport**
- **FAIT** : chiffre ou comportement reproductible par une commande donnée ici.
- **HYPOTHÈSE** : explication plausible, non démontrable avec les données du dépôt.
- **NON TROUVÉ** : cherché, absent du dépôt (recherche indiquée).

---

## 1. Recalcul indépendant du relevé du 14/12/2026

Chaque ligne est recalculée à partir des seules colonnes `Qté`, `CMP` (arrondi à l'unité par le
courtier) et `Cours`. `Acq. affiché` est la colonne « Montant d'acquisition » du relevé ;
`CMP implicite = Acq. affiché / Qté`.

| Titre (code) | Qté | CMP affiché | Cours | Qté × Cours (recalculé) | Val. affichée | Qté × CMP (recalculé) | Acq. affiché | CMP implicite | PV recalculée | PV affichée | **Écart PV** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ONATEL BF (ONTBF) | 301 | 2 742 | 2 695 | 811 195 | 811 195 | 825 342 | 825 217 | 2 741,5847 | −14 147 | −14 022 | **−125** |
| PALM CI (PALC) | 26 | 8 641 | 7 550 | 196 300 | 196 300 | 224 666 | 224 655 | 8 640,5769 | −28 366 | −28 355 | **−11** |
| SGB CI (SGBC) | 7 | 38 967 | 37 000 | 259 000 | 259 000 | 272 769 | 272 766 | 38 966,5714 | −13 769 | −13 766 | **−3** |
| SMB CI (SMBC) | 2 | 17 238 | 17 600 | 35 200 | 35 200 | 34 476 | 34 476 | 17 238,0000 | +724 | +724 | **0** |
| SOLIBRA CI (SLBC) | 3 | 38 124 | 39 000 | 117 000 | 117 000 | 114 372 | 114 373 | 38 124,3333 | +2 628 | +2 627 | **+1** |
| SONATEL SN (SNTS) | 30 | 3 244 | 3 995 | 119 850 | 119 850 | 97 320 | 97 307 | 3 243,5667 | +22 530 | +22 543 | **−13** |
| **TOTAL** | | | | **1 538 545** | 1 538 545 | **1 568 945** | 1 568 794 | | **−30 400** | −30 249 | **−151** |

Écart = recalculé − affiché. **FAIT** (`python -c` en §12).

**Lecture** : le relevé est **cohérent avec lui-même** sur 5 des 6 lignes ; la seule base réellement
utilisée par le courtier pour « Montant d'acquisition » et « +/- Value » est le **CMP exact**
(colonne `CMP implicite`, ex. ONATEL 2 741,5847 ; SGBC 38 966,57 = exactement
`entry_price` de `data/portfolio.json`). La colonne « CMP » du relevé est un **arrondi à l'unité**,
et recalculer la plus-value depuis cet arrondi crée un biais de **−151 F** au total (0,0096 % du
coût : 151 / 1 568 794), dont **125 F sur ONATEL** à elle seule.

**Rendements affichés** (colonne « Rendement ») : recalculés comme `PV / Acq. affiché`, arrondis à
l'entier — ONATEL −1,70 % → −2 ; PALC −12,62 % → −13 ; SGBC −5,05 % → −5 ; SMBC +2,10 % → 2 ;
SLBC +2,30 % → 2 ; SNTS +23,17 % → 23. **FAIT** : les 6 valeurs affichées sont reproductibles.

### 1.1 Point 1 — valorisation totale 1 935 221 FCFA : **confirmé**

| Agrégat | Recalcul | Relevé | Écart |
|---|---:|---:|---:|
| Somme des montants à date | 811 195 + 196 300 + 259 000 + 35 200 + 117 000 + 119 850 = **1 538 545** | 1 538 545 | 0 |
| Liquidité | 396 676 (`portfolio_state.json` → `cash`) | 396 676 | 0 |
| **Total général** | 1 538 545 + 396 676 = **1 935 221** | 1 935 221 | 0 |
| Total montant investi | 825 217 + 224 655 + 272 766 + 34 476 + 114 373 + 97 307 = **1 568 794** | 1 568 794 | 0 |
| Total +/- value | 1 538 545 − 1 568 794 = **−30 249** | −30 249 | 0 |

**FAIT.** La valorisation totale du relevé est arithmétiquement juste, à la seule réserve de
l'arrondi des CMP (−151 F si on la recalcule depuis les CMP arrondis, cf. §1).

### 1.2 Point 2 — liquidité 396 676 FCFA : **confirmé**

`data/portfolio_state.json` → `"cash": 396676` et `"liquidite_reservee": 0`.
Relevé : « Total Liquidité 396 676 / Liquidité Disponible 396 676 / Liquidité Réservée 0 ».
**FAIT** : identique au franc près, aucune liquidité réservée.

### 1.3 Point 3 — apport de 394 359 FCFA et séparation apport / performance

| Vérification | Valeur | Statut |
|---|---:|---|
| `cash` avant le relevé (`git show 2d4991b^:data/portfolio_state.json`) | 2 317 | **FAIT** |
| `cash` après (`commit 2d4991b`) | 396 676 | **FAIT** |
| Différence | 396 676 − 2 317 = **394 359** | **FAIT** |
| Montant inscrit dans `apports[]` (`date 2026-12-14`) | 394 359,0 | **FAIT** |
| Cumul des apports déclarés | 544 500 + 394 359 = **938 859** | **FAIT** |
| Mouvements de titres entre le 16/11 et le 14/12 | aucun dans `history[]` (dernière entrée = achat_spec du 16/11) | **FAIT** |

**FAIT** : la différence de liquidité (394 359) est exactement le montant porté en `apports[]`.
La séparation « apport ≠ performance » est donc correctement appliquée **dans les données**.

Trois réserves, toutes vérifiables :

1. **Aucun code ne lit `apports[]`.** `grep -rn "apports" --include="*.py" src/ scripts/` → aucune
   occurrence (la seule correspondance du dépôt est un fichier d'archive sans rapport,
   `audit/etat_des_lieux/_archive_machine_complete/…`). La séparation est **déclarative**
   (champ + note `_definition_cash`), **non outillée** : rien n'empêche un calcul de performance
   d'ignorer les apports. **FAIT.**
2. **`apports[]` est incomplet.** L'historique du portefeuille commence le **18/08/2026** avec
   675 261,29 F (dont 118 261,29 F de liquidité, `history[0]`), alors qu'aucun apport antérieur au
   12/11/2026 n'est enregistré. Le capital engagé avant cette date est donc **hors traçabilité**.
   **FAIT** (lecture de `apports[]` : 2 entrées, 12/11 et 14/12 seulement).
3. **Aucune pièce bancaire.** L'origine des 394 359 F est une **déclaration de LEO** (motif inscrit
   dans `apports[]`) corroborée par la ligne « Liquidité Disponible 396 676 » du relevé ; il n'y a
   ni avis de crédit ni relevé bancaire dans le dépôt. **NON TROUVÉ** (recherche dans `data/`,
   `docs/`, `audit/`). Conséquence : `total général − cumul apports = 1 935 221 − 938 859 = 996 362 F`
   n'est **pas** une performance (le capital d'avant le 12/11 n'est pas dans `apports[]`) — ce
   nombre ne doit pas être présenté comme un gain.

### 1.4 Point 4 — écart entre +/- values du courtier et recalcul depuis les CMP arrondis

| Titre | PV courtier | PV recalculée (CMP arrondi) | Écart | Sens de l'arrondi du CMP |
|---|---:|---:|---:|---|
| ONATEL BF | −14 022 | −14 147 | **−125** | CMP affiché 2 742 > 2 741,5847 (arrondi vers le haut) → PV recalculée plus mauvaise |
| PALM CI | −28 355 | −28 366 | **−11** | 8 641 > 8 640,5769 |
| SGB CI | −13 766 | −13 769 | **−3** | 38 967 > 38 966,5714 |
| SMB CI | +724 | +724 | **0** | 17 238 exact |
| SOLIBRA CI | +2 627 | +2 628 | **+1** | 38 124 < 38 124,3333 (arrondi vers le bas) → PV recalculée moins mauvaise |
| SONATEL SN | +22 543 | +22 530 | **−13** | 3 244 > 3 243,5667 |
| **TOTAL** | **−30 249** | **−30 400** | **−151** | |

**FAIT.** Règle générale vérifiée : l'écart vaut `Qté × (CMP exact − CMP arrondi)`. 5 titres sur 6
sont affectés ; le signe dépend du sens de l'arrondi (SOLIBRA est le seul arrondi vers le bas).
Matériel : `825 217 − 301 × 2 742 = −125` ; `224 655 − 26 × 8 641 = −11` ;
`272 766 − 7 × 38 967 = −3` ; `114 373 − 3 × 38 124 = +1` ; `97 307 − 30 × 3 244 = −13`.

**Portée pratique** : −151 F sur 1,57 M F engagés, soit **0,0096 %** — sans effet sur une décision.
Le vrai sujet n'est pas le montant mais la **reproductibilité** : deux méthodes de calcul donnent
deux totaux différents (−30 249 / −30 400), et `data/spec_positions.json` stocke le CMP **arrondi**
(2 742) comme `entry_price`, donc **tous** les calculs du dispositif sur ONTBF (stop, paliers,
poids) partent d'une base déjà arrondie.

### 1.5 Point 5 — poids d'ONATEL : trois bases, trois réponses

| Base | Calcul | Poids ONATEL |
|---|---|---:|
| Portefeuille **titres** seul (6 lignes) — base du courtier | 811 195 / 1 538 545 | **52,72 %** |
| **Total général** (titres + liquidité) | 811 195 / 1 935 221 | **41,92 %** |
| **Noyau** seul (base du code pour `MAX_*`, cf. §1.6) | ONTBF absent de `data/portfolio.json` | **0 % / non mesuré** |

**FAIT.** Les 6 « Pondérations » du relevé sont reproduites à 0,01 pt près sur la base
1 538 545 (52,72 / 12,76 / 16,83 / 2,29 / 7,60 / 7,79) — la pondération du courtier **exclut la
liquidité**. Les deux chiffres cités dans la commande (52,72 % et 41,9 %) sont donc **tous les deux
justes**, mais sur deux bases différentes ; aucun des deux n'est la base utilisée par le code.

### 1.6 Point 6 — dénominateur officiel des limites de concentration dans le code

`src/regles.py` §4 « LIMITES DE CONCENTRATION (informatives : elles n'interdisent jamais) » :

| Constante | Valeur | Comparée à | Dénominateur réel |
|---|---:|---|---|
| `MAX_POSITION_WEIGHT` | 0,35 | `w_mkt` **et** `w_cost` | `total_stocks` (valeur marché du **noyau**) / `total_cost` (coût du **noyau**) |
| `MAX_BUY_WEIGHT` | 0,40 | calcul de `max_qty` | `total_cost` (coût du **noyau**) |
| `MAX_MARKET_WEIGHT` | 0,50 | `w_mkt` uniquement | `total_stocks` (valeur marché du **noyau**) |

Code (FAIT, `src/portfolio.py`) :

- `total_stocks = sum(p.quantity * price_of(p.code) for p in positions if not p.closed)` (l. 808-810),
  `positions = load_portfolio()` (l. 798) → **`data/portfolio.json` seulement** : PALC, SGBC, SLBC, SNTS.
- `total_cost = sum(p.quantity * p.entry_price for p in positions if not p.closed)` (l. 719).
- `w_mkt = p.quantity * price / total_stocks` (l. 735) ; `w_cost = p.quantity * p.entry_price / total_cost` (l. 736).
- `max_qty = int((MAX_BUY_WEIGHT * total_cost - p.quantity * p.entry_price) // price)` (l. 747).
- **Ni la liquidité, ni la poche spéculative n'entrent dans aucun des trois dénominateurs.**
  `1 935 221` (total général) et `1 538 545` (portefeuille titres) ne sont **jamais** des
  dénominateurs de ces limites. **FAIT** (`grep -rn "MAX_MARKET_WEIGHT\|MAX_POSITION_WEIGHT\|MAX_BUY_WEIGHT" src/ scripts/` : seuls `src/portfolio.py`, `src/regles.py`, et la liste de contrôle `scripts/auditer_constantes.py`).

Application aux seules lignes que le code voit (cours du 14/12) :

| Titre noyau | Qté | `entry_price` (`portfolio.json`) | Cours | Valeur | `w_mkt` (base 692 150) | Coût | `w_cost` (base 709 111,99) | Seuil franchi |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| PALC | 26 | 8 641,00 | 7 550 | 196 300 | 28,36 % | 224 666 | 31,68 % | aucun |
| SGBC | 7 | 38 966,57 | 37 000 | 259 000 | **37,42 %** | 272 765,99 | **38,47 %** | > 35 % sur les deux bases ; < 50 % |
| SLBC | 3 | 38 124,00 | 39 000 | 117 000 | 16,90 % | 114 372 | 16,13 % | aucun |
| SNTS | 30 | 3 243,60 | 3 995 | 119 850 | 17,32 % | 97 308 | 13,72 % | aucun |
| **TOTAL** | | | | **692 150** | 100 % | **709 111,99** | 100 % | |

**FAIT** (voir §12). Trois conséquences :

1. La ligne qui pèse **plus de la moitié du portefeuille de titres** (ONATEL, 52,72 %) est
   **structurellement invisible** pour ces trois limites : elle vit dans `data/spec_positions.json`,
   pas dans `data/portfolio.json`. Aucun alerting de concentration ne peut la signaler.
2. La règle « poches étanches » (`src/portfolio.py` l. 909-917 : impossible d'ouvrir une position
   noyau sur un code déjà détenu en poche spéculative) garantit qu'ONATEL **ne pourra pas**
   entrer dans le noyau tant que la ligne spéculative est ouverte → l'angle mort est durable.
3. Ces limites sont **informatives par doctrine** (`regles.py` : « elles n'interdisent jamais » ;
   elles ne colorent que le message d'un renforcement déjà déclenché par ailleurs, l. 740-753).
   L'angle mort est donc un défaut de **signalement**, pas de blocage.

---

## 2. Point 7 — origine et statut du stop à 2 331 FCFA

| Élément | Valeur | Source | Statut |
|---|---|---|---|
| `stop_loss` enregistré | **2 331** | `data/spec_positions.json` (ONTBF) | **FAIT** |
| `entry_price` enregistré | 2 742,0 | idem | **FAIT** |
| `highest` | 2 950 | idem | **FAIT** |
| `opened_at` | 2026-11-16 | idem | **FAIT** |
| Taux de stop du dispositif | `STOP_LOSS = 0.15` | `src/strategie/speculation.py` l. 43 | **FAIT** |
| Formule par défaut | `if self.stop_loss <= 0: round(entry_price * (1 - STOP_LOSS), 2)` | idem l. 169-170 | **FAIT** |
| 2 742 × 0,85 | **2 330,70** → arrondi à l'unité **2 331** | calcul | **FAIT** |
| 2 742,87 × 0,85 (CMP réel) | **2 331,44** → arrondi à l'unité **2 331** | calcul | **FAIT** |
| Marge au stop depuis le cours 2 695 | **13,51 %** | calcul | **FAIT** |
| Marge au stop depuis le plus haut 2 950 | **20,98 %** | calcul | **FAIT** |
| Perte si le stop est touché (vs CMP 2 742) | 301 × (2 742 − 2 331) = **123 711 F** | calcul | **FAIT** |
| Perte si exécution à 2 331 avec 1,4 % de frais | 301 × 2 331 × 0,986 = 691 808 F → **−133 409 F** vs coût 825 217 (**−16,16 %**) | calcul | **FAIT** |

**Origine** : le stop 2 331 est la **valeur écrite dans le fichier**, non recalculée au chargement
(la condition `stop_loss <= 0` est fausse). C'est cohérent avec −15 % du CMP porté au fichier
(2 742), arrondi à l'unité selon la convention du courtier. **Nuance FAIT** : le code, s'il avait dû
recalculer depuis 2 742, aurait produit **2 330,70** et non 2 331 (écart 0,30 F/action, soit 90 F sur
301 actions). Idem depuis le CMP réel : 2 331,44. Les trois valeurs convergent vers 2 331, mais
elles ne sont pas identiques — la convention d'arrondi n'est écrite nulle part.

**Statut du drapeau `hors_strategie`** : déclaré dans le dataclass (`speculation.py` l. 163-164,
avec un motif : « Aucun schéma actif à l'achat… Décision de LEO du 16/11/2026, ordre 987223. À NE PAS
compter dans les statistiques de réussite du dispositif »). **Aucun consommateur** :
`grep -rn "hors_strategie" --include="*.py" src/ scripts/ tests/` → **2 lignes, la déclaration
seule**. **FAIT.** Conséquence : le drapeau n'exclut ONTBF de **rien** aujourd'hui — ni des alertes,
ni du stop, ni d'une éventuelle agrégation de statistiques. **NON TROUVÉ** : aucun module du dépôt
n'agrège un taux de réussite à partir des positions réelles (`src/strategie/spec_fiche.py` utilise
des taux par schéma figés dans `spec_profiles.json`, pas les positions détenues) ; le drapeau est
donc aujourd'hui purement **documentaire**.

**Le stop s'applique bien à ONTBF** : `check_open_spec_positions()` (`speculation.py` l. 374-398)
boucle sur `load_positions()` sans filtrer `hors_strategie`, et envoie à 2 331 :
« 🔴 STOP — … Ton pari est tombé à … sous ton filet de 2 331 (−15 %). Action : VENDS TOUT, sans
discuter. Rappel : un pari perdant ne devient JAMAIS un investissement. » **FAIT.**
C'est ce message, et non le calcul, qui pose un problème de doctrine (§3).

---

## 3. Point 8 — compatibilité du stop avec la doctrine du noyau

Ce que dit le code, sans interprétation :

| Poche | Protection à la baisse | Source | Statut |
|---|---|---|---|
| **Noyau** (`data/portfolio.json`) | **aucun stop** ; seule une alerte informative à −10 % (`LOSS_ALERT_THRESHOLD = 0.10`, « moins-value ≥ −10 % : alerte de couverture par les dividendes ») | `src/regles.py` §5 ; aucun `stop` dans `src/portfolio.py` | **FAIT** |
| **Spéculatif** (`data/spec_positions.json`) | stop −15 % + paliers +20 / +35 / +50 %, puis stop suiveur −10 % (`STOP_LOSS`, `TAKE_1/2/3`, `TRAILING`, l. 43-47) | `src/strategie/speculation.py` | **FAIT** |
| Divergence assumée côté moteur de simulation | « aucun stop-loss −15 % modelise » ; « sorties +15 %/+20 % … contre +20/+35/+50 documentes » | `src/strategie/strategie_leo.py` l. 58-65 | **FAIT** |

**Le conflit, en une phrase** : ONTBF porte **deux étiquettes contradictoires** — elle est dans la
**poche spéculative** (donc soumise au stop −15 %, avec message « ton pari », « vends tout sans
discuter ») et marquée **`hors_strategie`** (« décision de LEO », « aucun schéma actif à l'achat »),
ce qui la déclare hors dispositif. Comme le drapeau n'est lu par aucun code, la ligne est traitée
**comme un pari du dispositif**, alors que sa fiche dit le contraire.

Trois points de doctrine soulevés (aucun n'est tranché ici) :

1. **Un stop sur une ligne de 52,72 % du portefeuille titres.** ONTBF est le premier poste du
   portefeuille (811 195 F), très au-delà de la « ligne Buffett » (50 %) et de `MAX_POSITION_WEIGHT`
   (35 %) **si on la mesure sur les titres** — mais aucune de ces limites ne la regarde (§1.6).
   Le seul garde-fou qui s'applique est un stop à −15 % du CMP, soit une vente **automatique
   suggérée** de 301 actions (~701 631 F bruts) sur un simple cours sous 2 331 F.
2. **`hors_strategie` n'a aucun effet.** Soit le drapeau doit être honoré (le stop ne s'applique
   pas / le message ne parle pas de « pari »), soit il doit être retiré. Aujourd'hui il documente
   une intention sans la mettre en œuvre. **FAIT** (aucun consommateur).
3. **Poches étanches.** La règle « un spéculatif ne devient jamais un investissement »
   (`portfolio.py` l. 909-917) empêche de basculer ONTBF au noyau ; combinée à `hors_strategie`,
   elle laisse la ligne dans un **troisième état** non prévu par la doctrine : ni noyau, ni pari
   du dispositif, mais logée dans la poche spéculative et soumise à ses règles.

---

## 4. Écarts de données constatés (non corrigés — LECTURE SEULE)

| # | Constat | Détail | Statut |
|---|---|---|---|
| A1 | **Quantité ONTBF incohérente** | `history[]` (16/11) : achat de **297** actions ; `spec_positions.json` et relevé du 14/12 : **301** actions. 4 actions sans trace d'achat. | **NON TROUVÉ** : `grep -c "ONTBF" data/trades_reels.json` → 0 ; aucun autre mouvement dans `history[]` |
| A2 | **Montant de l'achat du 16/11** | 814 632 = 297 × 2 705 × **1,014** exactement (prix d'exécution + frais 1,4 %). Cohérent avec `FRAIS_PAR_SENS = 0,014`. | **FAIT** |
| A3 | **Coût attendu pour 301 actions** | 301 × 2 705 × 1,014 = **825 603,87** ; le relevé affiche **825 217** (écart **386,87**). CMP implicite du courtier : 825 217 / 301 = **2 741,58**, soit 1,3525 % de frais sur 2 705 — pas 1,4 %. | **FAIT** (calculs) · **HYPOTHÈSE** : grille de frais légèrement différente, ou exécution en deux lots, ou arrondi de courtage au plancher. **NON TROUVÉ** : aucun avis d'opéré dans le dépôt |
| A4 | **CMP 2 742 stocké = CMP arrondi** | Le CMP réel qui explique la colonne « Montant d'acquisition » est 2 741,58 ; 2 742 est l'arrondi à l'unité. `spec_positions.json` (`entry_price`) et donc le stop, les paliers et la PV du dispositif reposent sur l'arrondi. | **FAIT** |
| A5 | **CMP sans frais vs avec frais** | `data/portfolio.json` porte SGBC 38 966,57 et SNTS 3 243,6 = coûts **frais inclus** (identiques aux CMP implicites du relevé), tandis que `spec_positions.json` porte ONTBF 2 742 (arrondi). Deux conventions de précision cohabitent dans `data/`. | **FAIT** |
| A6 | **`apports[]` incomplet** | Aucun apport enregistré avant le 12/11/2026 alors que l'historique démarre le 18/08 avec 675 261,29 F. | **FAIT** (§1.3) |
| A7 | **`apports[]` sans consommateur** | Aucun code ne lit le champ ; la séparation apport/performance n'est pas outillée. | **FAIT** |
| A8 | **`hors_strategie` sans consommateur** | Déclaré, jamais lu. | **FAIT** |
| A9 | **`data/spec_positions.json` : `stop_loss` ONTBF sans type flottant** | `2331` (entier) alors que SMBC porte `14450.0` — sans effet fonctionnel (comparaison `price <= pos.stop_loss`), signalé pour la forme. | **FAIT** |

---

## 5. Décisions à arbitrer par LEO

1. **Base de référence des +/- values** : retenir les chiffres du courtier (−30 249) ou les recalculs
   depuis les CMP arrondis (−30 400, écart −151 F) ? (Proposition : le courtier fait foi, et le CMP
   exact est conservé en donnée — cf. décision 2.)
2. **Stocker le CMP exact à côté du CMP arrondi** (ONTBF 2 741,58 — ou 2 742,87 si l'on retient
   2 705 × 1,014 ; PALC 8 640,58 ; SGBC 38 966,57 ; SLBC 38 124,33 ; SNTS 3 243,57) pour rendre les
   recalculs reproductibles.
3. **Écart A3 (coût ONTBF)** : demander au courtier l'avis d'opéré de l'ordre 987223 pour trancher
   entre 825 217 (relevé) et 825 603,87 (301 × 2 705 × 1,014) — 386,87 F d'écart.
4. **Écart A1 (297 vs 301 actions)** : identifier l'origine des 4 actions manquantes (achat non
   enregistré ? erreur de saisie du 16/11 ?).
5. **Compléter `apports[]`** avec le capital antérieur au 12/11/2026 (montant + date), ou fixer
   explicitement une date de départ de la mesure de performance. En l'état, aucune performance
   depuis l'origine n'est calculable depuis le dépôt.
6. **Outiller la séparation apport/performance** : aujourd'hui `apports[]` n'est lu par aucun code.
   Faut-il un calcul de performance net des apports (TWR ou plus simple : valeur − cumul apports à
   partir d'une date de référence) ?
7. **Dénominateur officiel des limites de concentration** : total général (1 935 221, liquidité
   incluse), portefeuille titres (1 538 545), ou noyau seul (692 150 — choix actuel du code) ?
   Les trois donnent 41,92 % / 52,72 % / non mesuré pour ONATEL, et 37,42 % / 16,83 % pour SGBC.
8. **Étendre ou non les limites de concentration à la poche spéculative** : en l'état, une ligne
   pesant 52,72 % des titres ne peut déclencher aucune alerte de concentration (angle mort §1.6).
9. **Statut du stop 2 331 sur une ligne `hors_strategie`** : maintenir la mécanique (le dispositif
   enverra « VENDS TOUT, sans discuter » sous 2 331) ou la désactiver pour les lignes marquées
   `hors_strategie` (décision manuelle de LEO) ?
10. **`hors_strategie`** : l'implémenter (filtre dans `check_open_spec_positions` et dans toute
    statistique de réussite) ou le retirer comme champ mort ?
11. **Convention d'arrondi du stop** : le code recalculerait 2 330,70 depuis 2 742, le fichier porte
    2 331, le CMP réel donnerait 2 331,44. Fixer une règle unique (arrondi à l'unité, documentée).
12. **Poches étanches vs ligne à 52 %** : confirmer que le noyau ne verra jamais ONATEL, ou prévoir
    une mesure de concentration **transversale** aux deux poches.

---

## 6. Ce qui n'a PAS été modifié, et test de non-régression reproductible

**Aucune** règle financière (`src/regles.py`, `src/taxation.py`, `src/strategie/speculation.py`),
**aucune** donnée (`data/*.json`), aucun commit, aucune branche, aucun checkout. `git status` :
seul ce fichier apparaît (dossier `audit/remediation_20261222/` non suivi).

Test reproductible (Python du venv Hermes), à rejouer pour vérifier chaque chiffre du rapport :

```bash
/c/Users/LEO/AppData/Local/hermes/hermes-agent/venv/Scripts/python -c "
P=[('ONTBF',301,2742,2695,-14022,825217),('PALC',26,8641,7550,-28355,224655),('SGBC',7,38967,37000,-13766,272766),('SMBC',2,17238,17600,724,34476),('SLBC',3,38124,39000,2627,114373),('SNTS',30,3244,3995,22543,97307)]
print('val', sum(q*c for _,q,_,c,_,_ in P), 'acq_recalc', sum(q*cmp for _,q,cmp,_,_,_ in P), 'acq_aff', sum(a for *_,a in P))
print('pv_aff', sum(v for _,_,_,_,v,_ in P), 'pv_recalc', sum(q*(c-cmp) for _,q,cmp,c,_,_ in P))
print('ecarts', [(n, q*(c-cmp)-v) for n,q,cmp,c,v,_ in P])
print('total_general', 1538545+396676, '| apport', 396676-2317, '| ontbf/titres', round(811195/1538545*100,2), '| ontbf/total', round(811195/1935221*100,2))
N=[('PALC',26,8641.0,7550),('SGBC',7,38966.57,37000),('SLBC',3,38124.0,39000),('SNTS',30,3243.6,3995)]
ts=sum(q*c for _,q,_,c in N); tc=sum(q*e for _,q,e,_ in N)
print('total_stocks', ts, 'total_cost', round(tc,2))
print('w_mkt', [(n, round(q*c/ts*100,2)) for n,q,_,c in N])
print('w_cost', [(n, round(q*e/tc*100,2)) for n,q,e,_ in N])
print('stop 2742*0.85', 2742*0.85, '=> unit', round(2742*0.85), '| 2742.87*0.85', round(2742.87*0.85,2), '| marge', round((2695-2331)/2695*100,2))
print('perte_stop', 301*(2742-2331), '| net_vs_cout', round(301*2331*0.986-825217), '| attendu 1.4%', round(301*2705*1.014,2), '| 297x2705x1.014', round(297*2705*1.014,2))
"
```

Sortie attendue (obtenue le 22/12/2026) :

```
val 1538545 acq_recalc 1568945 acq_aff 1568794
pv_aff -30249 pv_recalc -30400
ecarts [('ONTBF', -125), ('PALC', -11), ('SGBC', -3), ('SMBC', 0), ('SLBC', 1), ('SNTS', -13)]
total_general 1935221 | apport 394359 | ontbf/titres 52.72 | ontbf/total 41.92
total_stocks 692150 total_cost 709111.99
w_mkt [('PALC', 28.36), ('SGBC', 37.42), ('SLBC', 16.9), ('SNTS', 17.32)]
w_cost [('PALC', 31.68), ('SGBC', 38.47), ('SLBC', 16.13), ('SNTS', 13.72)]
stop 2742*0.85 2330.7 => unit 2331 | 2742.87*0.85 2331.44 | marge 13.51
perte_stop 123711 | net_vs_cout -133409 | attendu 1.4% 825603.87 | 297x2705x1.014 814632.39
```

Commandes de vérification des sources (lecture seule) :

```bash
git show 2d4991b^:data/portfolio_state.json | grep '"cash"'          # 2317 avant le relevé
grep -rn "MAX_MARKET_WEIGHT\|MAX_POSITION_WEIGHT\|MAX_BUY_WEIGHT" --include="*.py" src/ scripts/
grep -rn "total_stocks" --include="*.py" src/                         # portfolio.py l. 701, 735, 808, 820
grep -rn "hors_strategie" --include="*.py" src/ scripts/ tests/        # 2 lignes : la déclaration seule
grep -rn "apports" --include="*.py" src/ scripts/                      # aucune occurrence
grep -c "ONTBF" data/trades_reels.json                                 # 0
```

---

## 7. Synthèse en six lignes

- **Le relevé du 14/12 est juste** : 1 538 545 + 396 676 = 1 935 221 ; total investi 1 568 794 ;
  PV −30 249. Six lignes sur six se recalculent à l'identique.
- **L'apport de 394 359 F est correctement isolé** (396 676 − 2 317), mais `apports[]` n'est lu par
  aucun code et reste incomplet avant le 12/11/2026 : aucune performance depuis l'origine n'est
  calculable en l'état.
- **L'écart de +/- value est de −151 F au total** (0,0096 %), dû à l'arrondi à l'unité du CMP par le
  courtier ; ONATEL en porte 125 F. Les chiffres du courtier sont les plus fidèles.
- **Le poids d'ONATEL est 52,72 % du portefeuille titres et 41,92 % du total avec liquidité** : les
  deux chiffres sont vrais, sur deux bases différentes.
- **Le code ne mesure ni l'un ni l'autre** : `MAX_POSITION_WEIGHT` / `MAX_BUY_WEIGHT` /
  `MAX_MARKET_WEIGHT` se calculent sur le **noyau seul** (692 150 F), sans liquidité et sans poche
  spéculative → une ligne à 52,72 % des titres ne déclenche rien.
- **Le stop 2 331 F est bien −15 % du CMP arrondi (2 742 × 0,85 = 2 330,70 → 2 331)**, il s'applique
  à ONTBF, et le drapeau `hors_strategie` qui dit le contraire n'est lu par aucun code.
