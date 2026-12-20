# Qualité des entrées et sorties spéculatives

## Reproduction

Depuis la racine sous PowerShell

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_entrees_spec.py tests/test_speculation.py tests/test_variantes.py
.\.venv\Scripts\python.exe -u -m src.backtesting.entrees_spec validation-privee-20261214\spec
```

Le script utilise le cache local ajusté et les paiements historiques. Il n’envoie aucun message. Le rapport diagnostic.md contient les empreintes de ces fichiers et du moteur. Aucun changement de la stratégie active.

## Population

- Séries 2017 au 11 décembre 2026, 90 observations de chauffe par titre. La liste des entreprises disponibles peut introduire un biais de survivance. Les signaux sont recalculés en clôture. Les rappels Telegram, la déduplication entre exécutions et les alertes intrajournalières historiques ne sont pas reproduits.
- Entrée à l’ouverture de la séance suivante sous plafond de +3 % par rapport à la clôture. Les horizons de 5, 10, 20 et 60 séances du marché incluent la séance d’achat. Aucune vente fictive en l’absence de cotation finale. Les séances intermédiaires sans échange observé sont ignorées. Une barre présente mais incohérente invalide la fenêtre. Ces filtres sur la disponibilité des données futures créent un risque de sélection. Consulter exclusions.csv. Aucune fenêtre ne traverse deux périodes de test.
- Chaque configuration conserve la première observation par titre, puis attend que sa fenêtre soit terminée. Les échantillons diffèrent selon l’horizon. Les actions d’une même journée peuvent être corrélées. Ce sont des moyennes de scénarios, sans gestion du capital simultané.
- Témoin temporel de chaque observation tiré sans remise parmi les autres dates admissibles du même titre et de la même année du signal, dix dates au plus, graine 20261214. Les dates témoins peuvent se recouper. Le témoin utilise la même sortie. Référence transversale par date, médiane des autres titres admissibles conservés jusqu’à la fin, au moins cinq. Ni l’une ni l’autre série ne représente le BRVM Composite officiel.

## Entrées

La règle Actuel appelle detect_signals et exige la cassure du maximum des 20 clôtures précédentes et au moins trois signaux en tout. Le momentum utilise les jours calendaires de change_pct. La variante Confluence séances remplace ce momentum par un gain supérieur à 10 % en 20 observations ou 20 % en 60. Les trois autres votes sont la cassure, le RSI strictement entre 50 et 70 et EMA20 supérieure à EMA50.

Signaux challengers sans ajustement de seuil sur les périodes de contrôle

- Momentum et cassure seuls, ou cassure avec volume au moins double de la médiane antérieure à 20 séances.
- RSI remontant de moins de 30 à plus de 30. Repli suivi d’un retour au-dessus de l’EMA20 lorsque EMA20 dépasse EMA50.
- Force relative positive et supérieure de cinq points au rendement médian sur 20 observations. Marché porteur si cette médiane est positive et le signal Actuel présent. Le fichier regimes.csv segmente toutes les familles.
- Compression de moins de 4 % sur dix cours précédents puis rupture par le haut. Accumulation approximée par la somme positive des variations ouverture-clôture pondérées par les volumes sur dix séances, variation absolue sur vingt séances inférieure à 5 %, volume supérieur à la médiane et clôture en hausse.
- Deux fenêtres de dix séances antérieures. Divergence si le creux récent baisse et son RSI augmente, puis le cours remonte. Creux ascendants si le creux récent est supérieur et le prix franchit le maximum des cinq séances précédentes. Accélération si la hausse en cinq séances dépasse 3 % et la variation des cinq précédentes.
- Technique dividende exige une cassure et un dividende positif déjà payé dans les 365 jours précédents. Ce filtre partiel ne reconstitue pas les comptes à leur date de publication. L’absence de calendrier complet des publications empêche de tester des PER historiques fiables. Aucun historique de carnet utilisé.

## Sorties et lecture

Probabilité brute de toucher une cible au moins une fois, puis probabilité de la toucher avant le stop fixe de −15 %. Si l’ouverture est déjà au-dessus de la cible, elle compte en premier. Sinon, lorsque les deux seuils sont franchis dans une même bougie, priorité au stop. Une ouverture sous le stop est exécutée au cours d’ouverture. Les prix extrêmes ne prouvent pas une exécution possible. MFE et MAE sont les variations brutes extrêmes sur toute la fenêtre, même si une stratégie aurait déjà vendu.

Neuf sorties sont comparées sur les mêmes entrées. Conservation, stop seul, paliers de 20/35/50 % par tiers avec retour au prix d’achat puis stop suiveur à 10 % actif à la séance suivante, et six cibles avec stop fixe. Les paliers donnent priorité au stop actif dans la séance. En fin de fenêtre le solde est vendu en clôture.

Rendements de prix sur capital normalisé, hors dividendes, sans arrondi à l’action entière. Les frais normaux de 1,4 % s’appliquent à chaque transaction. Stress sur 100 000 F de nominal, avec commission minimale selon le projet, glissement de 0,5 % par sens et garde de 0,8 % au prorata de 250 séances. Le profit factor divise la somme des gains par la valeur absolue des pertes après frais.

La sélection par famille maximise le rendement sous stress en 2017–2022 parmi les couples horizon/sortie comptant au moins 100 observations. Les contrôles 2023–2025 puis 2026 ne participent pas à ce choix. Ces périodes ont déjà été consultées dans des analyses précédentes et restent rétrospectives. Chaque période doit réunir 100 cas sans chevauchement par titre, moyenne nette positive, profit factor au moins 1,30, stress positif et surperformance des deux témoins. La multiplicité des essais peut créer de faux gagnants. Toute qualification exige en plus un suivi prospectif indépendant avec des règles figées. Aucun feu vert automatique.


## Contrôle du prix et de la diffusion au 15 décembre 2026

La commande specveille, spec alert, le relais texte et le contrôle de clôture utilisent la même qualification. La commande spec screen affiche les diagnostics sans marquer les alertes comme livrées et ignore le délai anti-répétition. Les positions ouvertes et leurs protections sont distinctes. Les notifications sont des observations, sans autorisation d’achat.

Le plafond prix-60-v1 conserve la borne de +3 % et prend le minimum des bornes applicables. Il tient compte de la moyenne exponentielle à 20 séances majorée de deux ATR à 14 séances, de la résistance antérieure, du BPA multiplié par le PER limite si disponible et du scénario moyen à 60 séances. Pour ce dernier et la résistance, la sortie hypothétique est multipliée par 0,986 puis divisée par 1,014 et par 1,03. La marge visée de 3 % après courtage et les deux ATR sont expérimentaux. Le plafond est arrondi au franc inférieur. Le support est le minimum des 20 clôtures précédentes. Un cours excessif à la clôture bloque la revue, mais un retour dans la zone à l’ouverture peut être mesuré virtuellement.

Reproduire avec python -m src.backtesting.filtre_prix validation-privee-20261214/spec puis python -m src.backtesting.revue_spec validation-privee-20261214/spec data depuis la racine. Ces commandes régénèrent les fichiers de preuves et laissent le filtre expérimental. Le détail indique la borne dominante, sans isoler l’effet causal de chaque règle.

Sur 899 observations par famille en 2023–2026 issues de temoins.csv, 78 sont retenues à la prochaine ouverture. La moyenne nette à 60 séances passe de 5,825 % à 0,163 % en imputant zéro aux refus. Parmi les 821 refus, 475 auraient gagné et 346 auraient perdu. Le scénario historique domine dans 397 refus, dont 211 gagnants. Les 131 historiques insuffisants ou incohérents sont inclus dans les refus. Les années sont rejouées à partir des sorties déjà connues au début de chaque année. Les données vont jusqu’au 11 décembre 2026. Un titre peut apparaître dans plusieurs familles. Ce test hors dividendes, carnet et BPA ne reproduit ni les quotas de diffusion ni un portefeuille.

Hermes lance la veille à 09 h 50 UTC, après la limite interne de 09 h 00. La fenêtre initiale est donc échue pour la clôture précédente. La mesure historique reste séparée du suivi filtré. Seules les mesures du filtre courant peuvent compter pour la qualification prospective. Pour récolter des observations valides, programmer une diffusion après clôture lorsque le cache est complet ou avant la limite interne. La planification existante est inchangée.
