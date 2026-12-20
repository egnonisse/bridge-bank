"""Étude temporelle avec témoins exhaustifs du même titre et de la même année."""
import sys
import random
from collections import defaultdict
from statistics import fmean, median
from pathlib import Path
from .entrees_spec import charger_cache, periode, valide, FIN, ecrire, stats, net, chemin
from ..strategie.veille_cloture import analyser, FAMILLES


def intervalle(rows, i):
    blocs = defaultdict(list)
    for r in rows:
        d = r[1]
        blocs[d.year, (d.month-1)//3].append(r[i])
    if len(blocs) < 6:
        return "", ""
    p = [(sum(x), len(x)) for x in blocs.values()]
    rng = random.Random(20261214)
    tirages = []
    for _ in range(2000):
        sample = rng.choices(p,k=len(p))
        tirages.append(sum(a for a,b in sample)/sum(b for a,b in sample))
    tirages.sort()
    return tirages[49], tirages[1949]


def run(dest):
    hist = charger_cache()
    series = {c:[b for b in s if b.volume>0 and b.close>0 and 2017<=b.date.year and b.date.date()<=FIN]
              for c,s in sorted(hist.items())}
    variations = defaultdict(list)
    for s in series.values():
        for i in range(20,len(s)):
            variations[s[i].date.date()].append(s[i].close/s[i-20].close-1)
    dates = sorted({b.date.date() for s in series.values() for b in s})
    index = {d:i for i,d in enumerate(dates)}
    obs = []
    for c,s in series.items():
        for i in range(89,len(s)):
            d = s[i].date.date()
            if len(variations[d]) >= 10:
                obs.append((c,d,s[i].close,analyser(s[i-89:i+1],median(variations[d]))))
    bars = {c:{b.date.date():b for b in s} for c,s in series.items()}
    result, detail = [], []
    for h in (5,10,20,60):
        pools = defaultdict(list)
        daily = defaultdict(dict)
        for c,d,close,motifs in obs:
            i = index[d]
            if i+h >= len(dates) or periode(d) != periode(dates[i+h]):
                continue
            ds = dates[i+1:i+h+1]
            a = bars[c]
            if ds[0] not in a or ds[-1] not in a or a[ds[0]].open > close*1.03:
                continue
            path = [a[j] for j in ds if j in a]
            if not all(map(valide,path)):
                continue
            p = path[0].open
            gain = net([path[-1].close/p],h)
            win = int(chemin(path)[3][1])
            daily[d][c] = gain,win,net([path[-1].close/p],h,True)
            pools[c,d.year].append((gain,win))
        fin, groupes = {}, defaultdict(list)
        for c,d,close,motifs in obs:
            if not motifs or c not in daily[d] or len(daily[d]) < 6:
                continue
            pool = pools[c,d.year]
            if len(pool)<2:
                continue
            gain,win,stress = daily[d][c]
            ref = median(x[0] for k,x in daily[d].items() if k!=c)
            for nom in motifs:
                if fin.get((c,nom),-1)>index[d]:
                    continue
                fin[c,nom] = index[d]+h
                delta = gain-(sum(x[0] for x in pool)-gain)/(len(pool)-1)
                diff = 100*(win-(sum(x[1] for x in pool)-win)/(len(pool)-1))
                row = (c,d,gain,delta,gain-ref,stress,win*100,diff)
                groupes[nom,periode(d)].append(row)
                detail.append((nom,h,*row))
        for (nom,lot),rows in sorted(groupes.items()):
            m,pf = stats([x[2] for x in rows])
            par_titre = defaultdict(list)
            for x in rows:
                par_titre[x[0]].append(x[3])
            result.append((nom,h,lot,len(rows),len(par_titre),m,pf,
                           *(fmean(x[j] for x in rows) for j in (3,4,5,6,7)),
                           *intervalle(rows,3),*intervalle(rows,7),
                           sum(fmean(a)>0 for a in par_titre.values())))
    ecrire(dest/"robustesse.csv","Signal Séances Lot N Titres Net PF Écart_dates Écart_pairs Stress P5 Écart_P5 Bas_net Haut_net Bas_P5 Haut_P5 Titres_supérieurs",result)
    ecrire(dest/"temoins.csv","Signal Séances Titre Date Net Écart_dates Écart_pairs Stress P5 Écart_P5",detail)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
