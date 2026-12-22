"""LOT 01 — Contre-expertise modèle B (Gemini) de la SPECIFICATION du backup.

Lit audit/lot01_backup/SPECIFICATION.md et le PHASE3 (extraits), demande une revue
critique et ecrit audit/lot01_backup/CONTRE_EXPERTISE_MODELE_B.md.
"""
import json
import re
import socket
import sys
import urllib.request
import urllib.error

_o = socket.getaddrinfo
socket.getaddrinfo = lambda h, p, f=0, *a, **k: _o(h, p, socket.AF_INET, *a, **k)

HERMES = r"C:/Users/LEO/AppData/Local/hermes"
BASE = r"C:/Users/LEO/projects/Bridge Bank"
SPEC = BASE + r"/audit/lot01_backup/SPECIFICATION.md"
DEST = BASE + r"/audit/lot01_backup/CONTRE_EXPERTISE_MODELE_B.md"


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
    spec = open(SPEC, encoding="utf-8").read()
    print("spec:", len(spec), "caracteres")

    sys_p = ("Tu es un ingenieur senior independant (contre-expertise). Tu ne flatte pas : "
             "tu cherches les failles de conception, les cas limites non couverts, les tests manquants "
             "ou mal cibles, les risques de corruption, les problemes Windows (git-bash, CRLF, verrous, "
             "chemins MSYS), les problemes de concurrence, et les affirmations non prouvees. "
             "Reponds en francais, en markdown, 500-800 mots, classe par gravite.")

    user = ("Voici la SPECIFICATION du LOT 01 (backup independant + restauration) d'un depot Git "
            "sur Windows (git-bash MSYS, core.autocrlf=true). Le mecanisme actuel fait "
            "`git add -A; git commit; git push --no-verify` sur la branche courante.\n\n"
            "--- SPECIFICATION ---\n" + spec + "\n--- FIN ---\n\n"
            "Questions : (1) quels cas limites la conception ne couvre-t-elle PAS ? "
            "(2) lesquels de ses 32 tests sont insuffisants pour prouver ce qu'ils pretendent ? "
            "(3) quels risques residuels graves restent apres ce design ? "
            "(4) quelles erreurs un implementateur va probablement faire en l'ecrivant ? "
            "(5) verdict : design acceptable ou non — et pourquoi, en 3 lignes.")

    model = None
    txt = None
    for essai in ("gemini-3-flash-preview", "gemini-flash-latest", "gemini-2.5-flash"):
        try:
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{essai}:generateContent?key={key}",
                data=json.dumps({
                    "systemInstruction": {"parts": [{"text": sys_p}]},
                    "contents": [{"parts": [{"text": user}]}],
                    "generationConfig": {"maxOutputTokens": 4096, "temperature": 0.3},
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

    entete = ("# LOT 01 — Contre-expertise MODÈLE B (Google Gemini) — conception du backup\n\n"
              f"- Modele : `google/{model}` (API Gemini), date 22/12/2026\n"
              "- Objet : revue critique de `SPECIFICATION.md` (avant implementation)\n"
              "- Reponse BRUTE du modele, non editee.\n\n---\n\n")
    open(DEST, "w", encoding="utf-8").write(entete + txt + "\n")
    print("OK", model, len(txt), "caracteres ->", DEST)


if __name__ == "__main__":
    main()
