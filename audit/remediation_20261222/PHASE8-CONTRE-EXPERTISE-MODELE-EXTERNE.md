# PHASE 8 — Contre-expertise par un modèle distinct (hors DeepSeek)

- Modele interroge : `google/gemini-3-flash-preview` (API Google Gemini)
- Date : 22/12/2026
- Objet : relire les 6 rapports (PHASE2 a PHASE7) et chercher contre-exemples, omissions, incoherences.
- Le texte ci-dessous est la reponse BRUTE du modele, non editee.

---

Voici la contre-expertise des rapports d'audit du projet Bridge Bank au 22/12/2026.

### a) Affirmations non étayées par une preuve suffisante
1.  **Phase 2 — Intégrité du commit 1f59ebb :** L'affirmation « 0 accidentel » sur les 69 fichiers est une conclusion hâtive. Bien que les types de fichiers soient légitimes (src, tests), l'audit ne prouve pas l'absence de secrets (clés API, tokens Telegram) ou de données sensibles dans les 40 fichiers ajoutés, alors que la Phase 4 démontre que des chemins privés sont écrits en dur.
2.  **Phase 5 — Impossibilité d'unicité :** L'affirmation « l'unicité de bout en bout est IMPOSSIBLE » est techniquement abusive. Si l'API Telegram ne propose pas de clé d'idempotence native, une base de données locale transactionnelle (SQLite/PostgreSQL) avec un état `SENT` lié au `message_id` retourné par Telegram permet de garantir l'unicité après redémarrage, à condition de traiter le cas du timeout.
3.  **Phase 7 — Avantage durable :** La conclusion « aucun avantage durable » (148,4 % vs 148,0 %) repose sur un moteur dont on admet qu'il ignore les frais (1,40-3,05 %) et la liquidité. Sans intégrer ces coûts, la comparaison avec le hasard est prématurée : le hasard, lui, ne paie pas de frais de courtage réels.

### b) Contre-exemples, angles morts et scénarios manquants
1.  **Angle mort Git (Phase 2/3) :** L'audit ignore le scénario d'une corruption de l'index local ou du répertoire `.git`. La stratégie de backup proposée reste intra-dépôt (refs/heads/sauvegarde). Si le disque dur Windows lâche ou si `.git` est corrompu, le backup local est perdu.
2.  **Scénario adversarial Telegram (Phase 5) :** Le rapport ne traite pas le "split-brain" où deux instances du bot tourneraient simultanément (ex: oubli d'un processus en arrière-plan après mise à jour), ce qui pulvériserait toute tentative d'idempotence locale.
3.  **Contre-exemple comptable (Phase 6) :** L'écart de 4 actions ONTBF (297 vs 301) n'est pas confronté à l'hypothèse d'une opération sur titre (OST) ou d'une erreur de saisie initiale dans `history.json`. L'audit se contente de noter l'absence de trace.

### c) Incohérences entre phases
1.  **Conformité vs Réalité :** La Phase 2 déclare le commit 1f59ebb comme « porteur » et valide, alors que la Phase 4 démontre que ce même code contient des violations directes de l'architecture (`parents[2]/"validation-privee-..."`) et 16 à 17 noms de fichiers en dur. Le commit est donc techniquement "toxique" pour la maintenance.
2.  **Doctrine vs Implémentation :** La Phase 6 révèle que le code calcule les limites sur le "Noyau seul" (709 112 F), ignorant la liquidité et le hors-stratégie, alors que la Phase 7 cherche à valider une performance globale. Le système de contrôle (limites) est aveugle à 63 % de la valeur réelle gérée (1 935 221 F).

### d) Priorisation des 12 décisions (Top 3 Prudence)
1.  **Décision 6 (Dénominateur des limites) :** PRIORITÉ ABSOLUE. Actuellement, ONATEL représente 41,92 % du total. Si le dénominateur reste le "noyau", le risque de concentration est masqué. Un crash d'ONATEL détruirait le portefeuille sans jamais avoir déclenché d'alerte de limite de poids.
2.  **Décision 5 (Apports[] à compléter) :** CRITIQUE. Sans historique des flux de trésorerie avant le 12/11, le calcul de performance (TWRR/MWRR) est faux. LEO prend des décisions sur des chiffres de PV/MV qui ne reflètent pas l'enrichissement réel.
3.  **Décision 7 (Stop sur hors_strategie) :** URGENT. Le code contient un stop à 15 % qui s'applique à des lignes marquées "hors_stratégie" (censées être gérées manuellement ou selon une autre logique). Risque de vente automatique non désirée sur un actif de fond de portefeuille.

### e) Risques résiduels classés par gravité
| Gravité | Risque | Description |
| :--- | :--- | :--- |
| **HAUTE** | **Insolvabilité du modèle** | La Phase 7 montre que les frais (jusqu'à 3 %) et le slippage ne sont pas simulés. Le projet pourrait être structurellement déficitaire malgré des signaux d'achat valides. |
| **HAUTE** | **Concentration aveugle** | 41,92 % sur une seule ligne (ONATEL) avec des limites de poids (35 %) calculées sur un sous-ensemble artificiel (Noyau). |
| **MOYENNE** | **Divergence comptable** | 4 actions ONTBF manquantes et écart de 151 F. L'absence de réconciliation avec les avis d'opéré (987223) rend le suivi fiscal et comptable suspect. |
| **MOYENNE** | **Dette technique (Chemins)** | 17 fichiers data en dur. Toute modification de l'arborescence brisera le collecteur et le backtest (Phase 4). |
| **BASSE** | **Doublons d'alerte** | Risque de spam Telegram par manque d'idempotence et de `fsync` sur le journal (Phase 5). |

**Conclusion de l'expert :** Le projet souffre d'un biais de confirmation. On documente avec précision des erreurs (Phase 2, 4, 6) sans remettre en question la viabilité du modèle (Phase 7). **L'absence de prise en compte des frais de courtage est la faille majeure qui invalide les conclusions de performance.**
