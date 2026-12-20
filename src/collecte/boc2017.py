"""Transcription de la première page des bulletins BRVM 2017."""
import hashlib
from ..infrastructure.ecriture import ecrire_json_atomique
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date,timedelta
from time import sleep
import requests
import pymupdf
from .archives_brvm import ROOT


def obtenir(j):
    fichier = ROOT/"boc2017"/(str(j)+".json")
    if fichier.exists():
        return
    url = f"https://www.brvm.org/sites/default/files/boc_{j:%Y%m%d}.pdf"
    if "--bis" in sys.argv:
        url = url.replace(".pdf","_0.pdf")
    try:
        sleep(.4)
        r = requests.get(url,timeout=(6,15))
        if r.status_code == 429:
            raise RuntimeError("Limitation BRVM")
        r.raise_for_status()
        if not r.content.startswith(b"%PDF"):
            raise ValueError("format")
        return fichier,url,r.content
    except (requests.RequestException,ValueError) as exc:
        print(j, str(exc)[:70],flush=True)


if __name__=="__main__":
    (ROOT/"boc2017").mkdir(parents=True,exist_ok=True)
    jours = [date(2017,1,1)+timedelta(days=i) for i in range(365)]
    with ThreadPoolExecutor(max_workers=3) as pool:
        limite = date.fromisoformat(sys.argv[-1]) if "--bis" in sys.argv else jours[-1]
        for paquet in pool.map(obtenir,[d for d in jours if d.weekday()<5 and d<=limite]):
            if paquet:
                fichier,url,brut = paquet
                with pymupdf.open(stream=brut,filetype="pdf") as doc:
                    texte = doc[0].get_text()
                ecrire_json_atomique(fichier,dict(url=url,sha256=hashlib.sha256(brut).hexdigest(),
                                                   texte=texte))


def extraire(texte,j):
    import re
    mois="janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
    s=" ".join(texte.lower().split()).replace(",",".")
    if not re.search(rf"\b0?{j.day} {mois[j.month-1]} 2017\b",s):
        return None
    if j>=date(2017,12,19):
        ligne=re.search(r"brvm composite (\d+\.\d{2}) variation jour",s[:180])
        if ligne:
            return float(ligne[1])
    m=re.search(r"brvm 10 brvm composite ouverture clôture (?:\d+\.\d\d ){3}(\d+\.\d\d)\b",s)
    if m and s.count(m[1])>=2:
        return float(m[1])


def precedent(texte,indice):
    import re
    s=" ".join(texte.lower().split()).replace(",",".")
    m=re.search(r"composite.{0,80}? (\d+\.\d\d) points contre (\d+\.\d\d) points précédemment",s)
    if m and float(m[1])==indice:
        return float(m[2])
