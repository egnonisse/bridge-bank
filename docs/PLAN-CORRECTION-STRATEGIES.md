# Plan de correction des stratégies BRVM

Décision du 14 décembre 2026. Version 1. Le diagnostic initial couvre les alertes reçues depuis le 12 août et les clôtures au 11 décembre. Il sert à choisir les hypothèses. Les entrées à compter du 15 décembre forment une série distincte. Aucune modification du capital ni aucun ordre automatique.

## Registre des travaux

Les variantes ci-dessous restent à tester hors production. Le responsable du contrôle technique conserve les résultats des deux versions. Le titulaire du compte décide de tout changement opérationnel.

| Priorité | Stratégie et familles regroupées | Correction à mettre à l’épreuve | Preuve attendue |
|---|---|---|---|
| P0 | Noyau (Ordre, Limite) | Rejouer les limites avant et après division, puis exclure le dividende non acquis | Quantité × limite conservée, aucun double ajustement, aucun coupon avant droit |
| P0 | Renforcement (Renfort, Concentration) | Comparer le premier signal admissible aux rappels, à enveloppe totale constante | Exposition par titre et perte maximale du portefeuille documentées |
| P1 | Value (Value, Analyse) | Distinguer les analyses rejetées, tester les seules décisions passant les filtres au jour du signal | Journal des rejets, PER et dividende connus ce jour-là, rendement sur coût |
| P1 | Panique | Tester un retour du RSI au-dessus de 30 après passage sous 30 | Entrée au plus tôt à l’ouverture après confirmation, pertes extrêmes comparées |
| P1 | Rebond (Rebond, Début) | Maintenir en veille et tester deux clôtures consécutives au-dessus du seuil de rebond initial | Comparer au premier franchissement, compter les entrées manquées |
| P2 | Cassure | Tester une deuxième clôture au-dessus du sommet initial des 250 séances | Compter les retours sous le sommet à cinq séances |
| P2 | Radar (Radar, Éveil) | Distinguer la détection seule de la validation fondamentale ultérieure | Taux de conversion et résultats séparés des deux groupes |
| P2 | Spéculation (Spéculation, Pari) | Rejouer les stops et paliers face à la conservation simple | Frais sur chaque exécution, scénario défavorable si stop et cible touchés le même jour |

## Règles de décision proposées

1. Figer la variante, les données et les coûts avant le premier essai. Une modification impose un nouveau lot prospectif. Toute confirmation décale l’entrée à la prochaine ouverture admissible. Conserver les signaux écartés et les échecs de cotation.
2. À chaque clôture mensuelle, comparer les versions sur le même univers et les mêmes dates. Suivre 30, 60, 90, 180 et 365 jours calendaires. La première séance à partir de l’échéance fait foi. Écarter les opérations qui se chevauchent sur un même titre dans une stratégie. Les titres peuvent rester corrélés.
3. Le contrôle automatique exige à chaque horizon retenu au moins 30 cas, cinq titres, aucun titre au-delà de 30 % des cas, une moyenne nette positive et un écart moyen positif face à la médiane des autres titres négociés aux mêmes dates. Retenir 180 et 365 jours pour Noyau, Renforcement et Value, 30 et 60 pour les autres. Ces seuils internes sont des conditions de revue. Ils ne prouvent aucune significativité statistique.
4. Avant adoption, vérifier manuellement que la variante améliore le résultat net par rapport à la règle initiale à budget identique, sans dégrader la perte maximale. Rejouer avec frais minimums, garde et glissement. Si les observations, les coûts ou les données nécessaires manquent, conserver le statut antérieur. Archiver le rapport et la décision motivée.
5. Première revue technique le 31 décembre 2026. Pour une entrée le 15 décembre, les premiers horizons théoriques tombent les 14 janvier, 13 février, 15 mars, 13 juin et 15 décembre 2027, sous réserve des séances disponibles. Aucun envoi programmé.

## Reproduction sous PowerShell

Depuis la racine du projet, le dernier fichier horizons.csv suffit au contrôle. Conserver les exports privés hors Git.

```powershell
$py = ".\.venv\Scripts\python.exe"
$d = "validation-privee-20261214"
& $py -m pytest -q tests/test_plan_corrections.py tests/test_nominal.py
& $py -m src.backtesting.plan_corrections $d
& $py -m src.backtesting.plan_corrections $d --verifier Rebond
$LASTEXITCODE
```

La commande simple écrit suivi-corrections.md avec l’empreinte SHA-256 du fichier lu. Avec --verifier, 0 rend la stratégie éligible à l’examen, 2 bloque la revue pour données insuffisantes ou objectifs manqués. Une erreur de lecture ou de validation invalide le bilan. Vérifier le nom de stratégie et les messages en console.

Pour actualiser, créer un dossier par version incluant alertes.csv au format du bilan initial (scénario B, entrée, statut, titre, famille, ID) et coupons.json. Ajouter les nouvelles observations et vérifier l’historique ajusté, les dividendes et les dates de détachement. Régénérer les horizons avec la dernière clôture disponible. Exemple de reproduction du lot initial dans un dossier de travail contenant ces fichiers.

```powershell
& $py -m src.backtesting.horizons $d 2026-12-11
& $py -m src.backtesting.plan_corrections $d
```

Le calcul actuel compare les rendements par action, avec 1,4 % par transaction et coupons disponibles, hors garde et glissement. Il ne simule pas encore les variantes du registre. Le fichier initial reste figé tant que de nouvelles entrées ne sont pas importées. Les regroupements expliquent les différences avec les chiffres par famille du rapport précédent.

## Exécution des huit variantes

Depuis la racine, avec le même export que celui ayant produit alertes.csv et le registre de coupons du dossier privé, exécuter les commandes suivantes. Utiliser un dossier distinct par version et conserver les sources et les résultats.

```powershell
$py = ".\.venv\Scripts\python.exe"
$d = "validation-privee-20261214"
$telegram = "$HOME\Downloads\ChatExport_2026-12-14\result.json"
& $py -m src.backtesting.variantes $d $telegram 2026-12-11
& $py -m src.backtesting.controle_variantes $d
& $py -m pytest -q tests/test_variantes.py tests/test_nominal.py tests/test_plan_corrections.py
```

Lire variantes.md, puis rejeu.csv pour les arbitrages et les cas écartés. decisions.md porte uniquement sur les signaux datés à compter du 15 décembre 2026. Un point de contrôle défavorable bloque la stratégie. La commande historique plan_corrections reste réservée à la référence initiale.

- Référence commune par famille, achat à la prochaine ouverture de marché sous plafond puis conservation. Sortie commune à la première séance à compter de J+H. La variante attend en liquidités sans intérêt. Chaque signal reçoit 100 000 F, y compris les rappels ignorés. Les courbes et poids reposent sur ce capital réservé dès le début. La perte maximale est le recul de clôture depuis le plus haut du portefeuille.
- Noyau teste les invariants de nominal et de dividende sur les deux branches. Aucune ancienne erreur comptable n’est réintroduite. Pour cette famille, une égalité est attendue et ne démontre aucun avantage de sélection. Les cours ajustés sont reconvertis en lots anciens, les coupons sont acquis avant détachement et imputés à cette date si payés à l’échéance. L’hypothèse de détachement SDSC du 26 octobre reste à confirmer.
- Renforcement ignore les rappels pendant la position. Rebond et Cassure figent la référence avant le signal. Panique exige un passage strict de moins de 30 à plus de 30. Les confirmations utilisent exclusivement des clôtures et l’achat attend l’ouverture suivante.
- Value et Radar utilisent le premier verdict explicite par titre publié à partir du signal, avant l’échéance. Un avis absent, négatif ou à vérifier conserve le cash. Le verdict des analystes sert de substitut aux fondamentaux historiques complets. Les informations d’aujourd’hui ne servent pas à reconstruire un PER passé.
- Spéculation simule un stop de 15 %, des tiers à +20 et +35 %, puis une liquidation à +50 %. Le stop remonte au prix initial puis suit le sommet de 10 % à partir de la séance suivante. Une ouverture sous le stop s’exécute à l’ouverture. En cas d’ambiguïté journalière, le stop déjà actif est prioritaire. Les tiers sont arrondis vers le bas.
- En conservation, le dernier cours connu sert à valoriser une journée intermédiaire sans transaction. Une entrée ou sortie sans cours et une journée sans fourchette exploitable pour les stops rendent le cas non mesurable. Les calculs ne modélisent pas la profondeur du carnet.
- Scénario normal à 1,4 % par transaction. Stress avec minimum de courtage du projet, 0,5 % de glissement par opération et 0,8 % de garde annuelle au prorata de 250 séances, hors minimum trimestriel du compte. Les pairs sont les autres titres cotés aux mêmes bornes, même enveloppe, conservation simple. Les cas sans chevauchement sont retenus par ordre chronologique par titre et groupe.
