# LOT 01 — RISQUES RÉSIDUELS (après implémentation)

Classés par gravité. Aucune ligne ici n'est « résolue » : ce sont les limites qui restent
après le LOT 01.

## HAUTE

| # | Risque | Détail | Mitigation / suite |
|---|---|---|---|
| R1 | **Sauvegarde morte sans alerte** | le cron est `no_agent` ; si le jeton git expire (échéance connue : 07/01/2027) ou si le push échoue, aucune alerte ne part — seulement un code de sortie | le wrapper relaye désormais un message court en stderr (T31) ; **surveiller la sortie du cron** ; renouveler le jeton avant échéance |
| R2 | **`--no-verify` absent volontairement** | règle LEO §7 « aucun contournement des hooks » → le push de la sauvegarde exécute `.githooks/pre-push` (filets chemins/config/constantes). Si un filet est ROUGE, la sauvegarde s'arrête (exit 3). C'est explicite, mais ça veut dire **pas de snapshot le jour où le dépôt est rouge** | décision à trancher : accepter (statu quo) ou prévoir un mode « sauvegarde même rouge » (nécessiterait `--no-verify`, contraire à la règle) |
| R3 | **Rétention : seul le dernier manifeste porte l'arbre attendu** | les 7 bundles plus anciens n'ont qu'un `.sha256` de fichier ; si `manifeste.json` disparaît, l'idempotence retombe sur `ls-remote` (sans arbre) | accepté pour ce lot (rétention N=8) ; un manifeste par bundle serait plus sûr (proposition LOT suivant) |

## MOYENNE

| # | Risque | Détail |
|---|---|---|
| R4 | **Ref de sauvegarde = branche GitHub** | `refs/heads/sauvegarde/etat-travail` est ramenée par un `clone` normal et par `push --mirror` ; la chaîne de snapshots n'est jamais élaguée |
| R5 | **CRLF** | `core.autocrlf=true` : le snapshot stocke l'arbre normalisé Git ; une restauration réapplique les filtres. Pas de restauration « à l'octet près » (pas d'archive ZIP) |
| R6 | **`.venv` (68 Mo) et `.env` (1 Ko) hors bundle** | voulu (secrets ignorés) — mais après restauration il faut réinstaller les dépendances (`requirements.txt`) et remettre `.env` à la main |
| R7 | **Verrou coopératif** | un `git` d'un agent qui tourne pendant la capture : la double capture le détecte seulement s'il change l'arbre entre deux captures ; un verrou n'est pas imposé aux autres processus |
| R8 | **Index verrouillé par un IDE/antivirus** | 3 essais de copie puis Arrêt 4 — non couvert par un test (simulé par le code seulement) |

## BASSE

| # | Risque | Détail |
|---|---|---|
| R9 | `--verifier-restauration` ne teste que le dernier bundle | pas de boucle sur toute la rétention |
| R10 | restauration depuis le distant (`git fetch origin refs/heads/sauvegarde/…`) non exercée par un test | c'est l'étage qui survit à la perte du poste — à ajouter |
| R11 | pas de test « deux processus simultanés » | la course `O_CREAT|O_EXCL` est supposée, pas démontrée par deux processus réels |
| R12 | identité git absente (`user.name`/`user.email`) | `commit-tree` échouerait (message explicite échappé du helper) — non testé |

## Ce que la contre-expertise a corrigé avant livraison (traçabilité)

| Objection | Source | Suite donnée |
|---|---|---|
| Scan de secrets par nom seulement = passoire | Gemini B | **ajouté** : `git grep` de motifs de contenu sur l'arbre (clés privées, sk-, ghp_, vck_, jeton Telegram) — 0 faux positif mesuré sur l'arbre actuel |
| Garde « état mouvant » aveugle (statut identique si contenu change) | DeepSeek A (B2) | **corrigé** : double capture, égalité des SHA d'arbre exigée (au lieu de l'empreinte de statut) |
| `os.replace` non atomique sous Windows | DeepSeek A (M4) | **corrigé** : 3 tentatives |
| Index verrouillé (PermissionError) | Gemini B | **corrigé** : 3 essais de copie puis Arrêt 4 |
| `forcrer_verrou` faute de frappe (CLI) | Gemini (diff review) | **CORRIGÉ** — c'est un bug bloquant réel ; le CLI passe désormais `--verifier-destination` (vivant, code 0) |
| `_hg_now` nom trompeur | Gemini (diff review) | renommé `_iso_now` |
| `git update-ref refs/sauvegarde/…` écrit une ref locale | DeepSeek A (B4) | **accepté et documenté** : la spec dit « aucune BRANCHE touchée », pas « aucune ref » ; la ref locale `refs/sauvegarde/etat-travail` est créée pour permettre le bundle |
| `update-ref` absent de T23 | DeepSeek A | accepté : T23 reste sur les commandes destructrices ; `update-ref` est une écriture voulue |
| T26 numérotation contradictoire | DeepSeek A | la rétention a désormais son test (**T33**) |
| Restauration depuis le distant non testée | DeepSeek A | **non fait** → R10 |
| 2ᵉ parent perdu (M1) | DeepSeek A | sans objet : l'implémentation n'utilise qu'un parent (chaînage) |
