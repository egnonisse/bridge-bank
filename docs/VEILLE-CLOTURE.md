# Veille spéculative de clôture • version 1 du 14 décembre 2026

## Décision

Les trois familles sont suivies à titre expérimental. Les alertes de spéculation ne doivent plus proposer d'ordre ni de taille de position. Le filet sur les positions déjà ouvertes et le portefeuille de dividendes restent indépendants. Les anciennes analyses demeurent accessibles en diagnostic local. Les règles sont chargées au prochain démarrage des commandes du dépôt.

| Famille | Déclencheur à la clôture |
|---|---|
| Cassure volume | Clôture supérieure au plus haut des 20 clôtures précédentes et volume au moins double de la médiane des 20 volumes précédents |
| Repli | Retour au-dessus de l'EMA20 après clôture au niveau ou en dessous, EMA20 supérieure à EMA50 |
| Marché porteur | Variation médiane des titres sur 20 observations positive et cassure avec trois signaux historiques au minimum |

Les volumes restent hors du score historique. La première famille en fait un test distinct. La médiane du marché est une approximation équipondérée par rang, indépendante du BRVM Composite. Le momentum historique conserve ses fenêtres calendaires. Les barres sont ajustées des divisions et limitées aux séances échangées. Les moyennes utilisent les 90 dernières observations.

## Vérification quantitative

Lancer depuis la racine du dépôt, sans notifier de destinataire.

```powershell
.\.venv\Scripts\python.exe -m src.backtesting.robustesse validation-privee-20261214\spec
.\.venv\Scripts\python.exe -m pytest -q tests/test_veille_cloture.py tests/test_regressions_audit.py
```

Le moteur de production et le rejeu utilisent la même fonction analyser. Le fichier robustesse.csv résume les mesures. temoins.csv donne les écarts individuels. Les dates témoins couvrent toutes les autres fenêtres admissibles du même titre et de la même année de signal, avec ouverture au plus 3 % au-dessus de la clôture. Comparaison aux pairs le même jour sur les autres titres admissibles. Le rendement Net est la conservation simple après frais proportionnels. P5 est la fréquence de hausse de 5 % avant stop de 15 %. Les colonnes Bas et Haut donnent les quantiles 2,5 et 97,5 % sur 2 000 rééchantillonnages de trimestres de signal. Minimum de six trimestres, donc pas d'intervalle en 2026. L'intervalle est exploratoire, sans correction pour essais multiples ni garantie d'indépendance entre trimestres. La sélection rétrospective, les périodes déjà examinées et les exclusions du cache limitent les conclusions.

En 2023–2025, la cassure avec volume augmente le taux de franchissement de 5 % à cinq séances de 8,97 points (intervalle de 5,12 à 13,06). Son avantage de rendement sur les mêmes dates témoins reste incertain (+0,43 point, intervalle de −0,17 à +1,04). Sa conservation cinq séances perd en moyenne 1,55 %. Les trois intervalles d’écart de rendement à 60 séances incluent zéro sur cette période.

## Exploitation

Les entrées spec alert, specveille et scripts/close_check.py convergent. Avant 15 h 30 UTC, la dernière clôture attendue est celle du jour ouvré précédent. Ensuite la séance du jour est attendue. Week-ends écartés, pas de calendrier de jours fériés embarqué. Un historique en retard déclenche une tentative de rafraîchissement. En l'absence d'au moins dix séries à jour de 90 observations, la veille se suspend. Aucun volume intrajournalier n'est extrapolé.

Un message regroupe les motifs d'un titre. Priorité au nombre de motifs puis au code. Trois notifications au plus par jour UTC en mode normal, sept jours de délai par titre, exclusions des positions ouvertes et délais après stop conservés. Le mode explicite --all court-circuite le délai et le quota déjà consommé. Le mode --print-only est réservé au relais du cron et marque les fiches imprimées comme livrées. Les autres envois sont enregistrés après succès. Le journal local data/veille_spec_v1.json conserve les motifs, la clôture et l'heure de livraison. Il ne transmet aucun ordre. Les simulations historiques par famille ne reproduisent pas le quota, la déduplication entre familles ou les contraintes du portefeuille. Pour l'évaluation prospective, retenir uniquement les ouvertures postérieures à la diffusion effective. Aucune promotion automatique.
