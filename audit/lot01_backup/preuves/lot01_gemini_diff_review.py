"""LOT 01 — revue du DIFF par un modele distinct (Gemini) de celui qui a produit le code."""
import json
import re
import socket
import subprocess
import sys
import urllib.error
import urllib.request

_o = socket.getaddrinfo
socket.getaddrinfo = lambda h, p, f=0, *a, **k: _o(h, p, socket.AF_INET, *a, **k)

HERMES = r"C:/Users/LEO/AppData/Local/hermes"
BASE = r"C:/Users/LEO/projects/Bridge Bank"
DEST = BASE + r"/audit/lot01_backup/DIFF_REVIEW.md"


def env():
    e = {}
    for line in open(HERMES + "/.env", encoding="utf-8", errors="ignore"):
        m = re.match(r"^([A-Z0-9_]+)=(.+)", line.strip())
        if m:
            e[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return e


def main():
    key = env().get("GEMINI_API_KEY")
    if not key:
        print("PAS DE CLE"); sys.exit(2)

    diff_wrapper = subprocess.run(
        ["git", "diff", "HEAD", "--", "scripts/cron/bridgebank_backup.py"],
        cwd=BASE, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    new_files = {}
    for f in ("scripts/sauvegarde_etat.py", "scripts/git_backup.py", "tests/test_sauvegarde_etat.py"):
        new_files[f] = open(BASE + "/" + f, encoding="utf-8").read()

    paquet = ("### diff du wrapper cron (modifié)\n```diff\n" + diff_wrapper + "\n```\n\n")
    for f, c in new_files.items():
        paquet += f"### {f} (nouveau contenu complet)\n```python\n{c}\n```\n\n"
    print("paquet:", len(paquet), "caracteres")

    sys_p = ("Tu es un relecteur de code senior independant. Tu ne flatte pas. Tu cherches "
             "les bugs reels, les problemes de securite, les cas limites non couverts, les erreurs "
             "de conduite git, les problemes Windows (git-bash, CRLF, verrous, chemins). "
             "Reponds en francais, markdown, 600-900 mots max. Classe par gravite.")

    user = ("Voici l'IMPLEMENTATION du LOT 01 d'un depot Git (Bridge Bank, Windows/git-bash) : "
            "un mecanisme de sauvegarde qui REMPLACE l'ancien (`git add -A; git commit; "
            "git push --no-verify` sur la branche courante — cause d'un incident).\n\n"
            "Design : snapshot sans ref via GIT_INDEX_FILE temporaire (copie de .git/index) -> "
            "git add -A -> git write-tree -> git commit-tree -p <parent> -> push origin "
            "<sha>:refs/heads/sauvegarde/etat-travail -> bundle -> manifeste JSON. "
            "La restauration : git init + fetch du bundle + checkout dans un dossier temporaire.\n\n"
            + paquet + "\n\n"
            "Questions : (1) bugs bloquants ou risques de perte de donnees ? "
            "(2) problemes de securite (secrets, injection, chemins) ? "
            "(3) cas limites non couverts par les 32 tests ? "
            "(4) erreurs de conduite git (refs, casse, concurrence, Windows) ? "
            "(5) verdict en 3 lignes : le diff est-il acceptable pour validation ?")

    model, txt = None, None
    for essai in ("gemini-3-flash-preview", "gemini-flash-latest", "gemini-2.5-flash"):
        try:
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{essai}:generateContent?key={key}",
                data=json.dumps({
                    "systemInstruction": {"parts": [{"text": sys_p}]},
                    "contents": [{"parts": [{"text": user}]}],
                    "generationConfig": {"maxOutputTokens": 4096, "temperature": 0.2},
                }).encode(),
                headers={"Content-Type": "application/json"})
            r = json.loads(urllib.request.urlopen(req, timeout=280).read().decode("utf-8", "ignore"))
            txt = r["candidates"][0]["content"]["parts"][0]["text"]
            model = essai
            break
        except urllib.error.HTTPError as e:
            print("echec", essai, e.code)
        except Exception as e:  # noqa: BLE001
            print("echec", essai, type(e).__name__, str(e)[:120])
    if not txt:
        print("AUCUN MODELE"); sys.exit(1)

    entete = ("# LOT 01 — DIFF_REVIEW par un modele distinct (Google Gemini)\n\n"
              f"- Modele : `google/{model}` — n'a pas produit le code (ecrit par DeepSeek).\n"
              "- Objet : revue du diff d'implementation (sauvegarde_etat.py, git_backup.py CLI, "
              "wrapper cron, tests T1..T32).\n"
              "- Reponse BRUTE du modele, non editee.\n\n---\n\n")
    open(DEST, "w", encoding="utf-8").write(entete + txt + "\n")
    print("OK", model, len(txt), "->", DEST)


if __name__ == "__main__":
    main()
