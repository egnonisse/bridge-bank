# LOT 01 — Contre-expertise MODÈLE A (DeepSeek) de la spécification « backup indépendant »

Relu : `SPECIFICATION.md`, `ETAT_INITIAL.md`, `TESTS_AVANT.md`, `PHASE3-BACKUP-CONCEPTION.md`.
Sondes dans `%LOCALAPPDATA%/hermes/cache/scratch/ce_probe` (dépôts jetables, remote nu local).
Aucune écriture dans le dépôt. Faits **mesurés**.

## 1. Bloquant — corriger la spec avant toute ligne de code

**B1. Le bundle ne contient pas `REF` : la restauration est cassée par construction.**
Spec §2 étape 7 : `git fetch <bundle> <REF>:refs/heads/restauree`, avec
`REF = refs/heads/sauvegarde/etat-travail`. Or le bundle est créé depuis `refs/sauvegarde/etat-travail`
(PHASE3 M7 + pseudo-code). Mesuré :

```
git bundle list-heads b1.bundle → … refs/sauvegarde/etat-travail
git fetch b1.bundle refs/heads/sauvegarde/etat-travail:refs/heads/restauree
  → fatal: couldn't find remote ref (rc=128) ; avec refs/sauvegarde/etat-travail → OK
```

Implémenté littéralement, `--verifier-restauration` **échoue toujours** (traceback, pas exit 6) :
l'exigence n° 14 « restauration en environnement vierge » n'est pas tenue. La ref lue dans le bundle
doit être une constante distincte de la ref distante.

**B2. La garde « état mouvant » (exit 3) est aveugle.** L'empreinte porte sur
`git status --porcelain=v1 -z`, qui ne donne qu'un *statut par chemin*. Mesuré : `a.txt` déjà « M »,
contenu remplacé → empreinte **identique**. Un agent qui enregistre `src/foo.py` pendant les secondes
de `git add -A` produit donc un snapshot déchiré et **exit 0, en silence**. Corriger : deux captures
successives (index neuf) et égalité des SHA d'arbre, ou `git hash-object` des chemins sales.

**B3. `--no-verify` a disparu de la spec (étape 4) mais reste dans le pseudo-code.**
`core.hooksPath = .githooks`, et `.githooks/pre-push` sort en `exit 1` (l. 66) quand un filet échoue :
sans `--no-verify`, la sauvegarde est refusée **précisément quand la copie de travail est cassée**.
Trancher explicitement (recommandé : `--no-verify` figé + test).

**B4. Écriture non déclarée, invariant faux.** `git update-ref refs/sauvegarde/etat-travail`
(requis par M7) écrit durablement dans `.git` : mesuré, `.git/refs/sauvegarde/etat-travail` existe et
`git for-each-ref` la liste. Or la spec annonce « Capture sans ref » (§2), M5 « aucune commande
destructrice », PHASE3 §1 « aucune ref locale touchée » — et T23 ne cherche pas `update-ref` :
l'invariant passe au vert sur une affirmation fausse.

## 2. Majeur — erreurs d'implémentation probables

**M1. 1er passage : 2ᵉ parent perdu.** `parent = distante or prec_sha or head` ⇒ au 1er run
`parent == head` ; mesuré : `git commit-tree T -p H -p H` → `error: duplicate parent … ignored`,
**rc=0**, commit à un parent. M5 et T13 (« 2ᵉ parent = HEAD ») ne tiennent pas au 1er snapshot.

**M2. Panne credential/réseau maquillée en « divergence » (exit 3).** Dans `pousser()`,
`… or "up to date" not in stderr` est vrai pour tout échec → un 403 `aiwatch-ci` (F18, panne déjà
connue) sort en exit 3. Et `snapshot_connu()` lance `git ls-remote` : mesuré **rc=128** sur remote
injoignable → selon `check`, traceback (retour de F12/F13) ou divergence muette. Aucun code de
sortie, aucun test T ne couvre ce cas — le plus probable.

**M3. Verrou avant validation du dossier.** `prendre_verrou()` précède `valider_destination()` :
dossier inexistant → mesuré `FileNotFoundError` (pas exit 4) ; dossier *dans* le dépôt → le verrou y
est déjà écrit avant le refus exit 1, contrairement à « aucune écriture » (T20).

**M4. `os.replace` non atomique sous Windows.** Mesuré : `PermissionError [WinError 5]` si un lecteur
tient `manifeste.json` (antivirus, OneDrive, éditeur). Push et bundle déjà faits → chaîne
désynchronisée. Prévoir 3 tentatives espacées, nettoyage du `.tmp`, test.

**M5. Manifeste unique = seul point de vérité.** Les 7 bundles gardés par la rétention n'ont plus
d'arbre attendu (`.sha256` ne couvre que le fichier) → invérifiables ; si `manifeste.json` disparaît,
idempotence et divergence retombent silencieusement sur `ls-remote`.

## 3. Tests insuffisants (T1..T32)

- **T15** : irréalisable en l'état (B2) ; le « hook de test » n'existe pas — aucune injection
  possible pendant `git add -A` sans substituer `git()`. Le test validera un mock.
- **T16/T17** : verrou écrit à la main ; aucun test ne lance **deux processus**. La course
  `O_CREAT|O_EXCL` annoncée par A-06 n'est pas démontrée.
- **T22** (dépôt vide) : `head` vide ⇒ `-p ""` ⇒ mesuré `fatal: not a valid object name` ⇒ traceback,
  pas exit 1. Le test doit exiger l'absence de traceback.
- **T30** (CRLF) : les fixtures `git init` de `tmp_path` n'ont pas `core.autocrlf=true` (réglage
  global du poste) → vert sans preuve. Il faut `git config core.autocrlf true` + fichier CRLF.
- **T26** : numérotation contradictoire (SPEC §4 : T26 = rétention N=8 ; matrice PHASE3 : T26 =
  interruption après bundle). La **rétention n'a aucun test**, ni le sort du `.sha256` jumeau, ni
  l'interdiction de supprimer le bundle du manifeste courant.
- **Absents** : remote injoignable / jeton expiré (M2) ; coupure **pendant** le push ; disque plein
  au bundle ; restauration depuis le **distant** (`git fetch origin refs/heads/sauvegarde/…`), jamais
  exercée alors que c'est l'étage censé survivre à la perte du poste ; fichier verrouillé par un autre
  processus Windows (R7) ; **identité git absente** (`commit-tree` → mesuré `fatal: empty ident name`).
- **T23** : ne couvre ni `update-ref` ni `--force-with-lease` (invoqué par M6).

## 4. Risques résiduels graves

1. Sauvegarde morte sans alerte : jeton unique, expiration 07/01/2027, cron `no_agent`.
2. Verrou coopératif : un `git` d'agent pendant la capture reste invisible (B2).
3. La ref de sauvegarde devient une branche GitHub ramenée par tout `clone`/`push --mirror` ; chaîne jamais élaguée.
4. M1..M4 démontrés sur dépôts jetables seulement, jamais sur le dépôt réel de l'incident du 20/12.

## 5. Verdict (3 lignes)

**À corriger avant implémentation.** Trois défauts de contrat (ref du bundle, `--no-verify` implicite,
garde anti-état-mouvant aveugle) et une écriture non déclarée feraient passer 32 tests verts sur un
mécanisme qui ne restaure pas et capture des snapshots déchirés. L'architecture Option 4+3 reste la
bonne : aucune faille ci-dessus ne la remet en cause.
