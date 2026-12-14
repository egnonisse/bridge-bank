# Bridge Bank · Suivi des travaux du 14 décembre 2026

**Décision** · Les corrections passent les contrôles ciblés. Les simulations restent exploratoires. Aucune modification des seuils de stratégie ou des données réelles. La publication de nouveaux chiffres reste suspendue.

## Tableau de suivi

| Lot | Travail livré | Limites et suite |
|---|---|---|
| A · Référence et moteur | Sauvegarde des six fichiers de données modifiés sous `.git/fiabilisation-20261214100738` avec contrôle des empreintes. Code initial 6d50e36. Diagnostics reproduits et tests intégrés. | Le dossier privé Git est une copie locale, sans protection contre la perte du disque. |
| B · Données et portefeuille | 48 séries vérifiées, contrôle de cohérence des positions ouvertes et tests sur les dividendes réinvestis. | Quatre avertissements de données. Les soldes, prix de revient après opérations et commissions ne sont pas rapprochés d'un relevé indépendant. |
| C · Exploitation | File persistante, reprise bornée, identifiants par message, séance UTC, nombre de cycles. Transport simulé. | Un arrêt après acceptation distante mais avant journalisation peut encore produire un doublon. Les anciens messages sans identifiant restent liés par horodatage. La concurrence entre processus et la restauration complète restent à éprouver. |
| D · Mesures | Sept cohortes de rendement, quatre de revenu, témoins aléatoires, ratios de risque, contrôle des sous-processus de rejeu. | Pas de comparaison validée au BRVM Composite dividendes compris, de période hors échantillon indépendante ou de simulation complète des coûts et volumes. |

Les changements sont regroupés dans les branches locales `codex/lot-a-fondations`, `codex/lot-b-finances`, `codex/lot-c-exploitation` et `codex/lot-d-validation`. L'intégration locale se fait sur `codex/fiabilisation`. Aucun envoi distant. Le script de sauvegarde hebdomadaire utilise la branche courante et un push sans destination explicite. Vérifier la branche avant son prochain lancement. Le journal et le portefeuille sont déjà suivis dans Git. La migration vers un stockage privé distinct reste à décider avant tout changement du mécanisme de sauvegarde.

## Résultats au 11 décembre 2026

Rendements cumulés simulés en pourcentage du capital initial, dividendes réinvestis. La colonne « moteur » isole les changements comptables et la sélection. La colonne « final » ajoute la conversion SNTS et l'exclusion du coupon ETIT contesté. Les témoins sont les médianes de 100 paniers par date avec graine 7.

| Début | Initial | Moteur | Final | Témoin | Baisse maximale finale |
|---|---:|---:|---:|---:|---:|
| 03/01/2022 | 134,14 | 134,14 | 134,14 | 162,2 | −28,71 |
| 01/07/2022 | 436,70 | 436,70 | 175,39 | 153,4 | −19,34 |
| 03/01/2023 | 291,82 | 305,36 | 177,84 | 162,6 | −15,28 |
| 03/07/2023 | 216,59 | 184,92 | 135,81 | 146,6 | −17,17 |
| 02/01/2024 | 194,53 | 181,94 | 137,54 | 132,3 | −22,21 |
| 01/07/2024 | 156,34 | 156,34 | 142,56 | 133,1 | −21,93 |
| 02/01/2025 | 145,34 | 145,34 | 135,31 | 145,6 | −21,83 |

Le rendement total moyen des sept fenêtres atteint 148,4 % contre 148,0 % pour les médianes. Aucune des sept cohortes ne franchit le seuil empirique de 5 %. Les quatre cohortes annuelles de revenu produisent 10,36 % du capital initial par an en moyenne contre 8,38 % pour les témoins. Une seule franchit ce seuil. Les fenêtres se recouvrent et les comparaisons multiples ne sont pas corrigées. Les résultats ne démontrent pas d'avantage durable.

Les titres doivent coter dès la première séance disponible. Cette convention exclut les entrées tardives et peut défavoriser les titres peu liquides. Le simulateur utilise la clôture de sélection pour l'exécution, des fractions d'action et un réinvestissement au détachement. Il ne reproduit ni le décalage de paiement ni les coûts complets. Neuf entrées sur 102 dépassent le volume observé ou ont un volume inconnu. Les ratios de Sharpe et Sortino sont annualisés sur les séances observées avec taux de référence et cible nuls. Les prix reportés peuvent sous-estimer le risque d'illiquidité.

## Sources et arbitrages

- Le [fractionnement SONATEL publié par la BRVM](https://www.brvm.org/fr/sonatel-sn-fractionnement-de-laction) est de dix actions pour une au 26 octobre 2026. Le cache local des prix est ajusté. Le chargeur du noyau convertit les montants historiques identifiés et accepte une valeur déjà convertie. Un montant différent aux dates étalonnées demande une revue. Le cache brut et les autres stratégies restent inchangés.
- La [BRVM indique 0,16 cent USD pour ETIT](https://brvm.org/fr/esv/paiement-de-dividendes?page=16) le 16 juin 2022. La valeur 100,8944 XOF est isolée dans les simulations du noyau. Cette exclusion réduit les flux simulés et peut modifier la sélection. Obtenir le montant XOF crédité avant de la remplacer.
- Le [calendrier BRVM de septembre 2025](https://www.brvm.org/sites/default/files/20250929_-_calendrier_de_paiement_des_dividendes_-_exercice_2024_0.pdf) distingue 1 320 et 680,67 pour FILTISAC, avec des retenues distinctes. Le taux uniforme du modèle demeure une approximation. Le [calendrier de juillet 2026](https://www.brvm.org/sites/default/files/20260713_-_calendrier_de_paiement_des_dividendes_-_exercice_2025.pdf) indique notamment un taux de 12 % pour les personnes physiques sur les montants bruts marqués. Les tarifs du compte ne sont pas vérifiés sur pièce.
- BBGC est absent des fondamentaux. SEMC et SICC n'ont pas de cote depuis plus de 30 jours au contrôle. Vérifier le statut de cotation avant de corriger la source. Ce délai est un signal de revue uniquement.

## Reproduction

Exécuter à la racine avec le Python du projet. Pour les tests et le rejeu, travailler sur une copie avec données et sans fichier .env. Le rejeu écrit des sorties dans data et audit/preuves.

```powershell
python -m pytest -q
python scripts/verifier_chemins.py --strict
python scripts/verifier_configuration.py
python scripts/auditer_constantes.py --comparer
python -m scripts.controle_financier
python -m scripts.mesurer_risque_noyau
python scripts/tester_noyau.py
python scripts/tester_revenu_vs_hasard.py
python -m pytest -m preuve tests/test_preuves_publiees.py -q
```

Le contrôle financier retourne 1 tant qu'une anomalie est signalée. Les nouveaux tests s'intègrent à la CI existante. Aucun changement de planification, de source externe ou d'alerte réelle. Les mesures sont conservées dans [le dossier de validation](audit/fiabilisation/07_validation). Les cas individuels figurent dans [le registre](audit/registre_anomalies.csv).

## Validation et écarts publiés

- 654 tests standards réussis sur une copie indépendante. Le test long est sélectionné séparément. Les contrôles des chemins, de la configuration et des 239 paramètres sont conformes.
- Le [rapport de rejeu du 14 décembre](audit/preuves/verification_chiffres_2026-12-14.txt) recense **17 écarts** avec la référence du 13 octobre. L'entrée progressive passe de 43 227 à 44 046 observations. On compte également trois écarts sur le rééquilibrage, cinq sur les détachements, cinq sur l'attribution et trois sur les sorties par paliers. La validation longue ne présente pas d'écart enregistré.
- Le contrôle des références gelées vérifie les fichiers archivés. Le test long relance les scripts sur les entrées actuelles. Les références restent inchangées. Il manque les versions exactes des entrées d'octobre pour attribuer chaque différence au code ou aux données. L'attribution utilise un autre moteur que le noyau corrigé. Revoir en priorité la cohérence des unités et la liste des titres à chaque date.
- L'ancien calcul des sorties a atteint la limite de 1 800 secondes. La version limitée aux séances du trade passe 12 contrôles d'équivalence. Le test long travaille en répertoire temporaire et ne recopie que le rapport. Une exécution directe de `scripts/verifier_chiffres_publies.py` peut toujours réécrire les fichiers de mesure.
- Dans le dossier des mesures, `mesures.csv` précède la correction SNTS, `risque.csv` l'intègre et `risque-final.csv` ajoute l'isolement ETIT. Les fichiers `temoin-final.txt` et `revenu-final.txt` donnent les comparaisons. `reference.txt` identifie les versions et empreintes des entrées.
