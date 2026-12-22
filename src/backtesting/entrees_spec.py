"""Diagnostic de signaux de clôture. Aucune exécution réelle."""
import csv
import hashlib
import json
import random
import sys
from collections import defaultdict, Counter
from datetime import date
from pathlib import Path
from statistics import median, fmean
from types import SimpleNamespace

from ..collecte.history_io import charger_cache
from ..strategie.speculation import detect_signals, MIN_SIGNALS
from ..analyse.screening import rsi_wilder, ema
from ..taxation import BROKERAGE_FEE, commission, CUSTODY_ANNUAL
from ..infrastructure.paths import FUNDAMENTALS_HISTORIQUES, HISTORY_CACHE

H = (5, 10, 20, 60)
CIBLES = (3, 5, 8, 10, 15, 20)
LOT = ("2017-2022", "2023-2025", "2026")
NOMS = ("Actuel", "Confluence séances", "Momentum", "Cassure", "RSI retour",
        "Cassure volume", "Force relative", "Repli", "Technique dividende",
        "Marché porteur", "Compression", "Accumulation", "Divergence",
        "Creux ascendants", "Accélération")
FIN = date(2026, 12, 11)
SEED = 20261214


def periode(d):
    return LOT[0 if d.year <= 2022 else 1 if d.year <= 2025 else 2]


def signaux(bars, indice, dividendes):
    """Ne reçoit aucune bougie ultérieure à la décision."""
    b = bars[-1]
    c = [x.close for x in bars]
    p = c[-1]
    brut = detect_signals(SimpleNamespace(last=p), bars)
    casse = p > max(c[-21:-1])
    actuel = "breakout 20j" in brut and len(brut) >= MIN_SIGNALS
    m20 = p/c[-21]-1
    mom = m20 > .10 or p/c[-61]-1 > .20
    r = rsi_wilder(c)
    rp = rsi_wilder(c[:-1])
    tendance = ema(c, 20) > ema(c, 50)
    vol = median(x.volume for x in bars[-21:-1])
    cours_bas = min(c[-11:-1])
    precedent = min(c[-21:-11])
    ancien = min(range(len(c)-21, len(c)-11), key=c.__getitem__)
    recent = min(range(len(c)-11, len(c)-1), key=c.__getitem__)
    prix_vol = sum((x.close-x.open)*x.volume for x in bars[-10:])
    serre = max(c[-11:-1])/cours_bas < 1.04
    coupon = any(0 < (b.date.date()-d).days <= 365 for d in dividendes)
    conditions = (actuel, casse and sum((mom, 50 < r < 70, tendance)) >= 2,
                  mom, casse, rp < 30 < r, casse and vol > 0 and b.volume >= 2*vol,
                  m20 > indice+.05 and m20 > 0,
                  tendance and c[-2] <= ema(c[:-1], 20) and p > ema(c, 20),
                  casse and coupon, actuel and indice > 0,
                  serre and p > max(c[-11:-1]),
                  prix_vol > 0 and abs(m20) < .05 and b.volume > vol and p > c[-2],
                  cours_bas < precedent and rsi_wilder(c[:recent+1]) > rsi_wilder(c[:ancien+1])
                  and p > c[-2], cours_bas > precedent and p > max(c[-6:-1]),
                  p/c[-6]-1 > max(.03, c[-6]/c[-11]-1))
    return [nom for nom, oui in zip(NOMS, conditions) if oui]


def chemin(bars):
    """Ratios sur prix ajustés, entrée à l'ouverture, stop prioritaire en cas ambigu."""
    p = bars[0].open
    haut, bas, stop = 1., 1., .85
    touche = [False]*len(CIBLES)
    premier = [None]*len(CIBLES)
    fixe = None
    reste, recettes, stade, transactions = 3, 0., 0, []
    for b in bars:
        o, hi, lo = b.open/p, b.high/p, b.low/p
        haut, bas = max(haut, hi), min(bas, lo)
        for i, pct in enumerate(CIBLES):
            t = 1+pct/100
            if hi+1e-12 >= t:
                touche[i] = True
            if premier[i] is None:
                if o >= t:
                    premier[i] = t
                elif lo <= .85:
                    premier[i] = min(.85, o)
                elif hi+1e-12 >= t:
                    premier[i] = t
        if fixe is None and lo <= .85:
            fixe = min(.85, o)
        if reste:
            if lo <= stop:
                transactions.append(reste*min(o, stop)/3)
                reste = 0
            else:
                while stade < 3 and hi >= (1.2, 1.35, 1.5)[stade]:
                    transactions.append((1.2, 1.35, 1.5)[stade]/3)
                    reste -= 1
                    stade += 1
                    stop = 1.
                if stade >= 2:
                    stop = max(stop, hi*.90)
    fin = bars[-1].close/p
    if reste:
        transactions.append(reste*fin/3)
    gains = [v is not None and v > 1 for v in premier]
    return (100*(haut-1), 100*(bas-1), touche, gains,
            [[fin], [fixe if fixe is not None else fin], transactions]
            + [[v if v is not None else fin] for v in premier])


def net(ventes, n, stress=False):
    if not stress:
        return 100*(sum(ventes)*(1-BROKERAGE_FEE)/(1+BROKERAGE_FEE)-1)
    achat = 100000*1.005
    debite = achat+commission(achat)
    vente = sum(x-commission(x) for x in (v*99500 for v in ventes))
    return 100*(vente/debite-1-CUSTODY_ANNUAL*n/250)


def stats(r):
    gains = sum(x for x in r if x > 0)
    pertes = -sum(x for x in r if x < 0)
    return fmean(r), gains/pertes if pertes else (float("inf") if gains else 0.)


def admissible(n, moyenne, pf, stress, pairs, hasard):
    return n >= 100 and moyenne > 0 and pf >= 1.3 and stress > 0 and moyenne > max(pairs, hasard)


def valide(b):
    return b.volume > 0 and 0 < b.low <= min(b.open,b.close) <= max(b.open,b.close) <= b.high


def ecrire(path, entete, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(entete.split())
        for row in rows:
            w.writerow([round(x, 5) if isinstance(x, float) else x for x in row])

def run(dest):
    dest.mkdir(exist_ok=True, parents=True)
    hist = charger_cache()
    fonds = json.loads(FUNDAMENTALS_HISTORIQUES.read_text(encoding="utf8"))
    calendrier = sorted({b.date.date() for s in hist.values() for b in s
                         if date(2017,1,1) <= b.date.date() <= FIN and b.volume > 0})
    rang = {d:i for i,d in enumerate(calendrier)}
    variations = defaultdict(list)
    titres = {}
    for code, serie in sorted(hist.items()):
        s = [b for b in serie if b.date.date() in rang and b.close > 0 and b.volume > 0]
        titres[code] = s
        for i in range(20, len(s)):
            variations[s[i].date.date()].append(s[i].close/s[i-20].close-1)
    candidats = []
    for code, s in titres.items():
        payes = [date.fromisoformat(x["paiement"]) for x in fonds.get(code, {}).get("dividendes", [])
                 if x.get("paiement") and x.get("montant", 0)]
        for i in range(89, len(s)):
            d = s[i].date.date()
            if len(variations[d]) < 10:
                continue
            indice = median(variations[d])
            noms = signaux(s[i-89:i+1], indice, payes)
            candidats.append((code, d, s[i].close, noms, indice))
    print(len(candidats), "clôtures analysées", flush=True)
    sorties = ["Conservation", "Stop15", "Paliers"]+[f"Cible{x}" for x in CIBLES]
    resultats, proba, traces, regimes = [], [], [], []
    rng = random.Random(SEED)
    comptes = Counter()
    for h in H:
        pools, pairs, donnees, groupes = defaultdict(list), defaultdict(list), {}, defaultdict(list)
        derniere = {}
        indexes = {c:{b.date.date(): b for b in s} for c,s in titres.items()}
        for code, d, close, noms, indice in candidats:
            i = rang[d]
            if i+h >= len(calendrier) or periode(d) != periode(calendrier[i+h]):
                comptes[h,"frontière"] += 1
                continue
            js = calendrier[i+1:i+h+1]
            titre = indexes[code]
            if js[0] not in titre or js[-1] not in titre:
                comptes[h,"borne absente"] += 1
                continue
            suite = [titre[j] for j in js if j in titre]
            if not all(map(valide, suite)):
                comptes[h,"OHLC invalide"] += 1
                continue
            if suite[0].open > close*1.03:
                comptes[h,"limite"] += 1
                continue
            key = (code,d)
            pools[code,d.year].append(key)
            pairs[d].append((code, net([suite[-1].close/suite[0].open], h)))
            donnees[key] = (js[0], js[-1], suite, indice)
        cache = {}

        def evaluer(key):
            if key not in cache:
                a,b,t,g,ventes = chemin(donnees[key][2])
                cache[key] = (a,b,t,g,[net(v,h) for v in ventes],[net(v,h,True) for v in ventes])
            return cache[key]

        for code,d,close,noms,indice in candidats:
            key = code,d
            if not noms or key not in donnees:
                continue
            autres = [x for c,x in pairs[d] if c != code]
            if len(autres) < 5:
                continue
            debut, fin, bars, _ = donnees[key]
            for nom in noms:
                lot = periode(d)
                if derniere.get((nom,code), date.min) >= debut:
                    continue
                derniere[nom,code] = fin
                voisins = [k for k in pools[code,d.year] if k != key]
                if not voisins:
                    continue
                obs = evaluer(key)
                alea = [evaluer(k) for k in rng.sample(voisins, min(10, len(voisins)))]
                groupes[lot,nom].append((obs,alea,median(autres),indice > 0))
                if nom == "Actuel":
                    traces.append([lot,code,d,debut,fin,h,bars[0].open,obs[0],obs[1],
                                   *map(int,obs[3]),*obs[4],len(bars)])
        for (lot,nom), lignes in sorted(groupes.items()):
            base = [l[0] for l in lignes]
            n = len(base)
            for j, cible in enumerate(CIBLES):
                proba.append([lot,nom,h,cible,n,sum(x[2][j] for x in base),
                              sum(x[3][j] for x in base),100*fmean(x[2][j] for x in base),
                              100*fmean(x[3][j] for x in base),
                              100*fmean(fmean(y[3][j] for y in a) for _,a,_,_ in lignes)])
            for j, sortie in enumerate(sorties):
                m,pf = stats([x[4][j] for x in base])
                st = fmean(x[5][j] for x in base)
                random_net = fmean(fmean(y[4][j] for y in a) for _,a,_,_ in lignes)
                ref = fmean(x[2] for x in lignes)
                resultats.append([lot,nom,h,sortie,n,m,pf,st,ref,random_net,
                                  median(x[0] for x in base),median(x[1] for x in base),
                                  admissible(n,m,pf,st,ref,random_net)])
                for etat in (True,False):
                    r = [x[4][j] for x,_,_,positif in lignes if positif == etat]
                    if r:
                        regimes.append([lot,nom,h,sortie,"positif" if etat else "non_positif",len(r),*stats(r)])
        print(h, len(donnees), "fenêtres admissibles", flush=True)
    ecrire(dest/"probabilites.csv","Période Signal Séances Cible N Touchée Avant_stop P_brute P_avant_stop P_hasard_avant_stop",proba)
    ecrire(dest/"sorties.csv","Période Signal Séances Sortie N Net_pct PF Stress_pct Pairs_pct Hasard_pct MFE_médiane MAE_médiane Critères_historiques",resultats)
    ecrire(dest/"regimes.csv","Période Signal Séances Sortie Marché N Net_pct PF",regimes)
    ecrire(dest/"operations.csv","Période Titre Signal Entrée Fin Séances Ouverture MFE MAE T3 T5 T8 T10 T15 T20 "+" ".join(sorties)+" Barres_observées",traces)
    ecrire(dest/"exclusions.csv","Séances Motif N",[(h,k,v) for (h,k),v in comptes.items()])
    synthese(dest, resultats, proba)

def synthese(dest, rows, proba):
    table = {tuple(x[:4]):x for x in rows}
    texte = ["# Test des signaux spéculatifs", "", "Décision opérationnelle — aucune activation. Validation prospective absente.",
             "", "## Sorties sélectionnées sur 2017–2022 uniquement", "",
             "Pour chaque famille, meilleur rendement sous stress parmi les configurations avec au moins 100 cas. "
             "Le contrôle exige les critères simultanément en sélection, en 2023–2025 et en 2026.",
             "", "| Signal | Séances | Sortie | Net initial % | Net 2023–25 % | Net 2026 % | Trois périodes conformes |",
             "|---|---:|---|---:|---:|---:|---|"]
    for nom in NOMS:
        eligibles = [x for x in rows if x[0]==LOT[0] and x[1]==nom and x[4]>=100]
        if not eligibles:
            texte.append(f"| {nom} | — | Effectif insuffisant | — | — | — | Non |")
            continue
        x = max(eligibles,key=lambda a:a[7])
        lots = [table.get((p,*x[1:4])) for p in LOT]
        net = " | ".join(f"{v[5]:+.2f}" if v else "—" for v in lots)
        texte.append(f"| {nom} | {x[2]} | {x[3]} | {net} | {'Oui' if all(v and v[-1] for v in lots) else 'Non'} |")
    for p in LOT:
        texte.extend(["",f"## Règle actuelle • {p}", "", "Objectif avant stop de 15 % / dates tirées au hasard, en pourcentage.",
                      "", "| Objectif | 5 séances | 10 séances | 20 séances | 60 séances |","|---|---:|---:|---:|---:|"])
        for t in CIBLES:
            cellules = [f"{x[8]:.1f} / {x[9]:.1f}" for x in proba if x[:2]==[p,"Actuel"] and x[3]==t]
            texte.append(f"| +{t} % | "+" | ".join(cellules)+" |")
        texte.extend(["","| Séances | N | MFE médiane | MAE médiane | Conservation | Paliers | PF paliers | Stress paliers |",
                      "|---|---:|---:|---:|---:|---:|---:|"])
        for h in H:
            x = table.get((p,"Actuel",h,"Paliers"))
            if x:
                texte.append(f"| {h} | {x[4]} | {x[10]:.2f} % | {x[11]:.2f} % | {table[p,'Actuel',h,'Conservation'][5]:.2f} % | {x[5]:.2f} % | {x[6]:.2f} | {x[7]:.2f} % |")
    texte += ["", "## Empreintes SHA-256"]
    for p in [Path(__file__), HISTORY_CACHE, FUNDAMENTALS_HISTORIQUES]:
        texte.append(f"- {p.name}  `{hashlib.sha256(p.read_bytes()).hexdigest()}`")
    (dest/"diagnostic.md").write_text("\n".join(texte)+"\n",encoding="utf8")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
