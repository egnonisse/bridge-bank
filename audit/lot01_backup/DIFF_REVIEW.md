# LOT 01 — DIFF_REVIEW par un modele distinct (Google Gemini)

- Modele : `google/gemini-3-flash-preview` — n'a pas produit le code (ecrit par DeepSeek).
- Objet : revue du diff d'implementation (sauvegarde_etat.py, git_backup.py CLI, wrapper cron, tests T1..T32).
- Reponse BRUTE du modele, non editee.

---

Voici mon rapport de relecture pour le Lot 01. Le design global est sain et répond à l'incident du 20/12 en isolant totalement la capture de l'état de travail des branches de l'utilisateur.

### Verdict en 3 lignes
**ÉTAT : REJETÉ (Correction mineure requise).**
Le script CLI (`git_backup.py`) contient une faute de frappe bloquante qui empêche l'exécution par défaut. Une fois ce bug corrigé, l'implémentation est robuste, sécurisée et bien testée pour un environnement Windows.

---

### Gravité : Haute (Bloquants, Bugs réels)

**1. Bug de frappe dans `git_backup.py` (Ligne 31)**
```python
return se.sauvegarder(forcrer_verrou=args.forcer_verrou)
```
L'argument nommé est `forcrer_verrou` (avec un 'r' en trop). La fonction `sauvegarder` dans `sauvegarde_etat.py` attend `forcer_verrou`. Le script crashera systématiquement avec une `TypeError` lors d'un appel normal. **Correction immédiate nécessaire.**

**2. Risque de verrou sur `.git/index` (Windows)**
Dans `capturer()`, tu fais `shutil.copyfile(vrai_index, index_tmp)`. Sur Windows, si une opération Git (ou un IDE comme VSCode) est en train de rafraîchir l'index, ce fichier est verrouillé. `shutil.copyfile` échouera avec une `PermissionError`.
*   *Recommandation :* Encapsuler la copie dans un bloc `try/except` avec 2-3 tentatives espacées de 100ms, ou accepter l'échec comme un code 4 (verrou).

**3. Absence de vérification de l'espace disque**
Le mécanisme crée des bundles et des copies d'index. Sur un gros dépôt (Bridge Bank a des historiques lourds), si `C:\Users\LEO\...` est saturé, `os.replace` ou `write_bytes` échoueront. Vu que c'est un cron, une erreur "No space left on device" doit être explicitement gérée pour éviter des manifestes JSON tronqués (même si `ecrire_atomique` limite le risque).

---

### Gravité : Moyenne (Sécurité, Git, Windows)

**1. Fuite potentielle via `git add -A`**
L'utilisation de `git add -A` avec un `GIT_INDEX_FILE` temporaire est excellente pour l'isolation. Cependant, si un utilisateur a des fichiers volumineux non suivis (ex: `dump.sql` de 2 Go), ils seront inclus dans le bundle.
*   *Sécurité :* Ta liste `MOTIFS_NOMS_INTERDITS` est correcte, mais `git add -A` ignore le `.gitignore` pour les fichiers déjà indexés. Ton test `T29` couvre bien les fichiers ignorés, mais attention à la croissance de la taille des snapshots.

**2. Chemins Windows et `as_posix()`**
Dans `capturer()`, tu utilises `index_tmp.as_posix()`. C'est indispensable pour Git-Bash/Git-Windows. Par contre, `DOSSIER_DEFAUT` utilise un *raw string* avec des backslashes (`r"C:\..."`). C'est correct en Python, mais sois vigilant : si ce chemin est passé tel quel à une commande Git sans passer par `subprocess` (qui gère la conversion), Git pourrait mal l'interpréter. Ici, `_git` utilise une liste, donc c'est safe.

**3. Le "Distant Divergent" (Code 3)**
Ta détection de divergence (`distant != man.get("snapshot")`) est une sécurité manuelle. C'est bien, mais Git le ferait naturellement lors du `push` (échec du fast-forward). Ton approche est plus propre car elle évite de créer un commit inutile localement si on sait que le push échouera.

---

### Gravité : Faible (Conduite Git, Style)

**1. Nomenclature "hg"**
La fonction `_hg_now()` fait référence à Mercurial (Hg). Dans un dépôt Git, c'est déroutant pour les futurs mainteneurs. Préfère `_get_iso_now()`.

**2. Redondance du contrôle des secrets**
`controler_secrets` fait un `ls-tree` puis un `git grep`. C'est efficace. Cependant, `git grep` sur un arbre (`arbre`) est déjà très puissant. Tu pourrais simplifier la logique en n'utilisant que `git grep` pour tout (y compris les noms de fichiers via `--name-only`).

**3. Rétention des fichiers `.sha256`**
Le code de rétention supprime bien le bundle et son `.sha256`. C'est propre.

---

### Analyse des tests (32 cas)

La couverture est excellente, notamment :
*   **T15 (État mouvant) :** Crucial pour la fiabilité des snapshots.
*   **T23 (Analyse statique) :** Très bonne idée pour interdire `git checkout` ou `reset` dans le code de capture.
*   **T30 (AutoCRLF) :** Indispensable pour Bridge Bank sur Windows.

**Cas limite non couvert :**
*   **Le dépôt "Dirty Index" :** Que se passe-t-il si l'index réel (`.git/index`) est corrompu ou en plein milieu d'un merge conflict ? `git read-tree HEAD` (ou la copie de l'index) pourrait se comporter de manière imprévue. Un test avec un conflit non résolu dans l'index réel serait un plus.

---

### Recommandations pour validation

1.  **Corriger** `forcrer_verrou` en `forcer_verrou` dans `scripts/git_backup.py`.
2.  **Renommer** `_hg_now` pour éviter la confusion de SCM.
3.  **Ajouter** un log explicite dans le wrapper cron si `capture_output` est trop volumineux (actuellement tu ne prends que les 300 derniers caractères, ce qui est parfait pour un log cron).

**Verdict final :** Le Lot 01 est techniquement supérieur à l'ancien mécanisme. L'isolation via `GIT_INDEX_FILE` est la "bonne manière" de faire des snapshots Git sans polluer le workflow. **Approuvé après correction du bug de frappe.**
