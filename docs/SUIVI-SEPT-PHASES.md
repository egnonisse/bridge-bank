# Livraison des sept phases • 15 décembre 2026

Les cases attestent de la livraison du code et des contrôles. Les archives manquantes et la validation prospective restent ouvertes. Chaque phase possède un contrôle reproductible. Une expérimentation terminée peut conclure au rejet du modèle.

- [x] 1. Comparer les sorties, les durées et les conditions d’entrée sur les trois familles de veille.
- [x] 2. Vérifier les fenêtres chronologiques, essais multiples, stress et simulations de risque.
- [x] 3. Mesurer les alertes livrées à 1, 5, 10, 20, 60 et 120 séances sans doublon.
- [x] 4. Plafonner le risque simulé par ligne, secteur, corrélation, liquidité et portefeuille.
- [x] 5. Évaluer la probabilité de gain net à 60 séances hors apprentissage et comparer le score de Brier à la fréquence de référence.
- [x] 6. Contrôler la provenance et la disponibilité à date des données de marché et fondamentales.
- [x] 7. Vérifier les preuves avant toute revue humaine et conserver le mode veille en cas de données absentes.

## Exécution reproductible

Dans la racine du projet, PowerShell, avec les cours ajustés et le dossier de recherche privé. Les deux premières commandes refont la base historique du 11 décembre 2026. Conserver le cache et ses empreintes pour reproduire exactement les chiffres.

```powershell
$p = ".\.venv\Scripts\python.exe"
$d = "validation-privee-20261214\spec"
& $p -m src.backtesting.entrees_spec $d
& $p -m src.backtesting.robustesse $d
& $p -m src.backtesting.walk_spec $d
& $p -m src.backtesting.planchers $d
& $p -m src.backtesting.calibration_spec $d
& $p -m src.backtesting.revue_spec $d data
& $p -m pytest tests/test_walk_spec.py tests/test_suivi_veille.py tests/test_sept_phases.py tests/test_enrichissement_spec.py tests/test_veille_cloture.py -q
```

## Interprétation et critères de clôture

1. Les trois conditions de veille restent figées. La sélection annuelle porte uniquement sur les sorties et les durées. Voir walk_grille.csv, walk.csv et walk_traces.csv. La validation purge les fenêtres traversant janvier. Les résultats s'entendent hors dividendes, sans slippage en scénario normal.
2. Voir walk.md, walk_bilan.csv et walk_risque.csv. Les six années de contrôle sont un échantillon court. Les pondérations annuelles du test et celles par opération des rendements diffèrent. Le test unilatéral contre les témoins est corrigé pour trois familles. Le scénario complémentaire planchers.csv tire 20 trimestres actifs avec remise sur 5 000 trajectoires. Chaque trimestre contient la moyenne des opérations initiées pendant cette période. Les seuils sont des pertes depuis le capital initial, pas des baisses depuis un sommet. Une ruine totale n'est pas identifiable si aucun bloc n'a perdu 100 %. Zéro observation ne garantit donc rien. Les deux simulations sont des scénarios simplifiés sans reconstruction de trésorerie intrajournalière.
3. La veille existante actualise data/suivi_veille_v1.json avant la sélection. Le premier fichier ne contient aucun envoi. Aucun message passé n'a été reclassé en preuve prospective. Pour une séance sans prix exploitable la mesure reste indisponible. La performance nette est hors coupon. Les alertes ne déclenchent aucun ordre.
4. Simulation uniquement. Le fichier privé facultatif data/budget_spec.json doit contenir la date ISO de clôture, capital, disponible, risque_existant en FCFA, quantites par code, secteurs par code y compris les candidats, et les plafonds en fractions du capital risque_ligne, risque_total, poids_titre, poids_secteur et poids_correle. part_volume est la fraction admissible du volume médian à 20 observations. Aucune hypothèse silencieuse sur le solde du compte. En l'absence de fichier vérifié, quantité nulle. Le scénario de perte prend le plus grand de 15 % et deux ATR14, 0,5 % de glissement par sens et les minimums du moteur fiscal. Corrélation des rendements sur 60 observations, seuil 0,70 et rapprochement prudent si moins de 30 paires. Le gap réel peut dépasser ce budget. Le calcul indépendant par alerte ne réserve aucune trésorerie.
5. calibration.json contient le modèle empirique par famille. Cible de conservation positive après frais à 60 séances. Quatre variables candidates, régime du marché, variation 20 observations, volatilité absolue et montant échangé. Un découpage à la médiane maximise la séparation sur le passé, puis les fréquences sont régularisées par 20 observations équivalentes. Les contrôles annuels 2023–2026 excluent les 120 derniers jours calendaires avant janvier de l'apprentissage. Une fréquence de référence constante est estimée sur le même passé. La publication du score exige un Brier strictement meilleur chaque année et au moins 100 observations de contrôle. Aucun modèle ne passe. Les informations fondamentales, lorsqu'elles existent, font l'objet d'un contrôle distinct.
6. Les schémas d'import sont décrits dans src/collecte/enrichissement_spec.py. Les fichiers attendus sont data/composite_officiel.json, data/carnet_historique.json et data/fondamentaux_publies.json. Les dates de réception et de publication sont obligatoires. Aucun des 48 titres ne dispose du contexte complet dans le diagnostic. L'alimentation des trois archives reste à réaliser.
7. Le moteur relit data/preuves_spec_v1.json et exige une version identique, une date de clôture ultérieure à la recherche, un test glissant admissible et le contrôle de conservation sur les trois périodes. Il exige également un budget exploitable, le contexte complet, un score validé et 100 mesures prospectives sans chevauchement par titre sur cinq titres au moins, concentration au plus 30 %, PF au moins 1,30, moyennes nettes, sous stress et relatives positives. La sortie maximale est une revue humaine. qualification.md est une photographie produite par revue_spec. Les contrôles prospectifs sont recalculés à chaque veille.
