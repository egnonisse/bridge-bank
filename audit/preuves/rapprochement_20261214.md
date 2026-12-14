# QA-003 · Rapprochement des 17 écarts du 14 décembre 2026

## Conclusion

Le rejeu du périmètre publié reproduit les chiffres de la référence du 13 octobre, sans changer les valeurs attendues, les formules de comparaison ou les tolérances. Le contrôle séparé sur les entrées de décembre conserve les écarts observés. La reproductibilité des publications ne garantit ni leur pertinence actuelle ni la performance future du portefeuille.

[Rejeu historique](verification_chiffres_octobre_2026_2026-12-14.txt) · [Contrôle courant](verification_chiffres_courant_2026-12-14.txt) · [Constat initial](verification_chiffres_2026-12-14.txt)

## Origine des différences

| Famille | Écarts | Périmètre publié | Cache du 14 décembre |
|---|---:|---|---|
| Entrée progressive | 1 | 43 227 observations | 44 046 |
| Rééquilibrage à dix ans | 3 | 1,3175 / 1,4019 / 1,4551 | 1,1139 / 1,3202 / 1,3401 |
| Détachements | 5 | 182 cas, baisse −3,564 %, capture 3,433 %, pertes 18,7 %, ratio 2,35 | 181 cas, −3,571 %, 3,295 %, 19,9 %, 2,34 |
| Attribution | 5 | Noyau 203,0 %, exposition 87,3 %, écarts −16,1 / −42,9 / −54,4 points | 298,8 %, 70,0 %, −30,8 / −100,4 / −116,8 points |
| Sorties, trois règles | 3 | −16,05 / −3,65 / −12,81 points | −14,94 / −3,37 / −11,86 points |

### Univers et dates

Les sorties archivées indiquent 47 titres, une dernière séance le 9 octobre et 116 dates d'entrée. Le cache courant contient 48 titres jusqu'au 11 décembre. Retirer BBGC du cache courant laisse les quatre chiffres de décembre inchangés. La reconstruction limitée au 9 octobre, avec les divisions de l’époque, retrouve les quatre valeurs publiées avant même la récupération des 113 séances anciennes. Les fenêtres admissibles et les clôtures finales dépendent des dates disponibles.

### Attribution et détachements

Sur les entrées d'octobre, substituer uniquement la série SNTS de décembre tronquée au 9 octobre suffit à faire passer le rendement du noyau de 203,0 à 298,8 % et l'exposition de 87,3 à 70,0 %. La série récente tient compte du [fractionnement du 26 octobre](https://www.brvm.org/fr/sonatel-sn-fractionnement-de-laction) alors que les montants historiques de ce moteur conservent leur unité d'origine.

Les cinq coupons SNTS de 2022 à 2026 sortent du filtre de rendement de 0,5 à 30 %. À calendrier identique, le nombre de cas tombe à 177. L'extension du calendrier ajoute quatre cas exploitables, ABJC, SHEC, PRSC et SMBC. Le total courant atteint ainsi 181. Les deux effets modifient la distribution et ses statistiques. Le contrôle courant est un diagnostic de dérive sur les scripts de publication. Ne pas interpréter cette attribution comme une performance actualisée.

### Sorties par paliers

La collecte se replie sur 730 jours en cas de délai dépassé. Le rafraîchissement du cache a déplacé le début de quatre séries au 16 décembre 2024. Une simple coupure de fin au 9 octobre 2026 a donc laissé 27 993 signaux de tendance au lieu de 28 051. Les deux autres règles comptaient déjà 9 162 et 1 049 signaux.

Le rapport de préparation est versionné au 12 octobre 2026 (206ad8b). Le repli calculé à cette date commence le 12 octobre 2024. La récupération des cours publics BS Trade du 1er octobre au 31 décembre 2024 a permis de vérifier les 37 barres communes au cache, toutes identiques sur date, ouverture, haut, bas, clôture et volume. Seules les 113 séances antérieures manquantes dans la fenêtre ont été reprises.

| Titre | Séances réintégrées | Séances communes vérifiées |
|---|---:|---:|
| ORAC | 42 | 11 |
| SAFC | 37 | 10 |
| SICC | 13 | 9 |
| UNLC | 21 | 7 |

Ces quatre séries passent de 397 à 455 signaux de tendance. Les 58 signaux supplémentaires ramènent le total à 38 262 transactions simulées. Les cours réels du projet ne sont pas modifiés.

## Provenance et contrôles

La reconstruction est une copie fonctionnelle. Le cache binaire original d'octobre n'était pas versionné. L'identité octet par octet avec ce fichier ne peut donc pas être établie.

1. Univers de `data/challenge_dataset.json`, historique brut local limité au 9 octobre 2026, complété sur les quatre séries indiquées.
2. Opérations sur titres, fondamentaux et historique long provenant de Git 35aeabc. Ajustements de nominal et nettoyage des valeurs aberrantes avant sérialisation. Les quatre compléments sont postérieurs aux opérations concernées.
3. Archive JSON compressée dans [entrees_20261009](entrees_20261009), 47 titres et 90 787 séances-titres. Chaque ligne de cours contient la date ISO, les quatre prix et le volume. Les empreintes SHA-256 portent sur le JSON décompressé. Les divisions sont conservées comme preuve de préparation. Les cours archivés sont déjà ajustés.
4. Les six scripts sont exécutés dans un dossier temporaire sans anciens résultats. Les données actives et la référence publiée restent intactes. Un échec de script bloque la comparaison. Le mode courant produit un rapport distinct et renvoie 1 si les mesures divergent.

```powershell
python -m pytest -q
python -m pytest -m preuve -q tests/test_preuves_publiees.py
python scripts/verifier_chiffres_publies.py --courant
```
