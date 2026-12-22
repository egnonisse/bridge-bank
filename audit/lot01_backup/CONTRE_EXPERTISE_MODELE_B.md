# LOT 01 — Contre-expertise MODÈLE B (Google Gemini) — conception du backup

- Modele : `google/gemini-3-flash-preview` (API Gemini), date 22/12/2026
- Objet : revue critique de `SPECIFICATION.md` (avant implementation)
- Reponse BRUTE du modele, non editee.

---

Voici une contre-expertise technique de la spécification du LOT 01. Le design est globalement robuste, mais il repose sur des hypothèses fragiles concernant le comportement de Git sous Windows et la nature des "secrets".

---

### 1. Gravité Critique : Failles de sécurité et d'intégrité

**Le "Secret Scanning" est une passoire (Étape 2 / T10-T11)**
La spécification se limite à `git ls-tree --name-only`. C'est une erreur majeure. Un secret (clé API, token) est rarement un fichier nommé `secret.txt` ; il est injecté *dans* le code ou dans un `.env.local` que l'utilisateur aurait renommé.
*   **Risque :** Fuite de secrets réels dans le snapshot immuable poussé sur le remote.
*   **Correction :** Il faut a minima un `grep` (ou `git grep`) sur le contenu de l'arbre (`write-tree`) pour détecter des patterns (regex) et pas seulement des noms de fichiers.

**Instabilité du SHA de l'arbre (CRLF / MSYS)**
Avec `core.autocrlf=true`, Git transforme les fins de ligne. L'utilisation d'un `GIT_INDEX_FILE` temporaire sur Windows risque de générer un SHA d'arbre différent de celui de l'index principal si les variables d'environnement de normalisation ne sont pas strictement identiques lors du `read-tree` et du `add -A`.
*   **Risque :** L'idempotence (Étape 3) échouera systématiquement ou, pire, la restauration produira des fichiers avec des terminaisons de ligne corrompues (double CR).
*   **Test manquant :** Un test de "cross-platform roundtrip" (capturer sur Windows, restaurer sur Linux/WSL) pour vérifier que le SHA de l'arbre reste invariant malgré les réglages de ligne.

---

### 2. Gravité Haute : Risques opérationnels et Windows-spécifiques

**Le verrouillage `O_CREAT|O_EXCL` sous Windows**
Sur Windows, le système de fichiers (NTFS) et la couche MSYS gèrent les verrous de manière capricieuse. Si le processus Python est tué brutalement, le fichier `.sauvegarde.lock` restera. La spécification interdit la suppression automatique (Code 4).
*   **Risque :** Blocage définitif du pipeline de backup (DoS auto-infligé). Une intervention manuelle sur un serveur de build ou un poste utilisateur est un coût opérationnel caché.
*   **Cas limite :** Quid d'un crash disque ou d'un reboot pendant l'écriture du bundle ?

**Collision de chemins MSYS/Windows**
L'implémentateur va probablement passer un chemin Windows (ex: `C:\temp\index`) à `GIT_INDEX_FILE`. Git (version MSYS/Git-Bash) attend souvent des chemins de style POSIX (`/c/temp/index`).
*   **Risque :** Échec silencieux ou création de fichiers à des endroits aberrants.
*   **Erreur probable :** Oublier de convertir les chemins via `cygpath` ou d'utiliser des chemins relatifs stricts.

**La "Capture sans ref" n'est pas atomique (Étape 1)**
`git add -A` sur un gros dépôt prend du temps. Si un fichier est modifié *pendant* le `add`, Git peut se retrouver dans un état incohérent (index pointant vers un objet qui change).
*   **Risque :** `write-tree` échouera ou créera un arbre qui ne correspond à aucun état réel ("fantôme").
*   **Test insuffisant (T15) :** Comparer le status avant/après ne prouve rien sur ce qui s'est passé *pendant* les 10 secondes du `add`.

---

### 3. Gravité Moyenne : Failles de conception logique

**Divergence Push vs Bundle (Étape 4 et 5)**
Le `push` envoie un SHA, puis le `bundle` est créé. Rien ne garantit que le `remote` n'a pas évolué ou que le garbage collector de Git n'a pas nettoyé des objets entre-temps (bien que peu probable en si peu de temps).
*   **Risque :** Le manifeste pointe vers un SHA qui existe sur le remote mais dont le bundle local est corrompu ou incomplet.
*   **Correction :** Le bundle doit être la source de vérité. On devrait créer le bundle *d'abord*, puis pusher à partir du bundle ou du SHA validé par le bundle.

**Rétention simpliste (T26)**
Supprimer les "plus vieux" bundles sur la base de la date de fichier est dangereux sous Windows (le mtime change lors des copies/déplacements).
*   **Risque :** Suppression de la mauvaise sauvegarde.
*   **Correction :** La rétention doit se baser sur le contenu du JSON (date de snapshot) et non sur les métadonnées du système de fichiers.

---

### 4. Réponses aux questions spécifiques

1.  **Cas limites non couverts :** Le dépôt avec des sous-modules (le `add -A` ne les capture pas par défaut), les chemins de fichiers > 260 caractères (MAX_PATH Windows), et le changement de `core.autocrlf` entre deux sauvegardes.
2.  **Tests insuffisants :** **T15** (race condition) est une illusion de sécurité. **T23** (analyse statique) ne remplace pas un test d'exécution avec un remote configuré en `receive.denyNonFastForwards`.
3.  **Risques résiduels :** Corruption silencieuse des fins de ligne (CRLF) rendant la restauration inutilisable pour du code sensible (scripts shell, certificats).
4.  **Erreurs d'implémentation probables :** Mauvaise gestion des quotes dans `subprocess.run`, oubli du `binary mode` lors de l'écriture du manifeste JSON ou du SHA256, et confusion entre `stdout` (log) et `stdout` (données Git).

### 5. Verdict

**Design acceptable sous réserve de corrections majeures.** L'isolation via `GIT_INDEX_FILE` est excellente, mais la détection de secrets est superficielle et la gestion des spécificités NTFS/CRLF est trop évasive pour garantir une restauration fidèle à 100% sur Windows.

**Modifications impératives :**
1. Passer à un scan de contenu pour les secrets.
2. Forcer `core.autocrlf=false` dans l'environnement du processus de backup.
3. Utiliser des chemins relatifs pour le `GIT_INDEX_FILE`.
