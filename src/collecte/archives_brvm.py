"""Archives immuables de recherche, séparées des sources admises en production."""
import csv
import hashlib
import io
from ..infrastructure.ecriture import ecrire_json_atomique

import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE = "https://brvmdata.com/telechargements/"
CHAMPS = {
    "boc_order_book": "trading_date symbol buy_quantity sell_quantity buy_price sell_price market",
    "intra_equity_quotes": "snapshot_ts symbol price_open price_last volume",
    "bfin_security_sessions": "session_date symbol price_close trade_count asset_class",
    "boc_indices": "trading_date index_name value",
    "boc_equities": "trading_date symbol close_price volume",
    "fund_annual": "symbol published_date pit_excluded fiscal_year net_income shares",
    "fund_quarterly": "symbol published_date net_income",
    "fil_filings": "published_date title",
    "ref_corporate_actions": "symbol event_type ex_date",
    "ref_notices": "published_date title",
}
ROOT = Path(__file__).resolve().parents[2]/"validation-privee-20261214"/"spec"/"archives"


def verifier(nom, brut):
    lecteur = csv.DictReader(io.StringIO(brut.decode("utf-8-sig")))
    if not set(CHAMPS[nom].split()) <= set(lecteur.fieldnames or []):
        raise ValueError(f"Schéma inattendu {nom}: {lecteur.fieldnames}")
    n = 0
    for ligne in lecteur:
        if None in ligne or None in ligne.values():
            raise ValueError(f"Ligne tronquée {nom}")
        n += 1
    if not n:
        raise ValueError("Table vide")
    return n


def archiver(root=ROOT, complet=False, get=requests.get, noms=None):
    maintenant = datetime.now(timezone.utc)
    dest = root/maintenant.strftime("%Y-%m-%d")
    dest.mkdir(parents=True,exist_ok=True)
    bilan = {}
    for nom in noms or (CHAMPS if complet else ("boc_order_book","intra_equity_quotes")):
        url = BASE+nom+".csv"
        try:
            r = get(url,timeout=(8,40))
            r.raise_for_status()
            brut = r.content
            n = verifier(nom,brut)
            sha = hashlib.sha256(brut).hexdigest()
            fichier = dest/(nom+"-"+sha+".csv")
            if not fichier.exists():
                tmp = fichier.with_suffix(".part")
                tmp.write_bytes(brut)
                tmp.replace(fichier)
            if hashlib.sha256(fichier.read_bytes()).hexdigest()!=sha:
                raise ValueError("Empreinte incorrecte")
            bilan[nom] = dict(url=url, fichier=fichier.name, sha256=sha, lignes=n,
                              recu=datetime.now(timezone.utc).isoformat())
        except Exception as exc:
            bilan[nom] = dict(erreur=str(exc))
    rapport = dest/maintenant.strftime("%H%M%S-%f.json")
    ecrire_json_atomique(rapport,bilan)
    for nom,info in bilan.items():
        print(nom,info.get("erreur",info.get("lignes")))
    if any("erreur" in info for info in bilan.values()):
        raise RuntimeError(f"Collecte incomplète, voir {rapport}")
    return rapport


if __name__=="__main__":
    archiver(complet="--complet" in sys.argv)
