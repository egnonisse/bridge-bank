"""Validation chronologique des règles expérimentales."""
import sys
from itertools import product
from random import Random
from collections import defaultdict
from statistics import median, fmean, pstdev
from pathlib import Path
from .entrees_spec import net, ecrire, valide, stats, FIN, charger_cache, chemin
from ..strategie.veille_cloture import analyser, FAMILLES

H = (5,10,20,60)
STOPS = (3,5,8,10,15)
CIBLES = (5,8,10,15,20)
REGLES = ["Garde","Tiers","ATR","Momentum"]+[f"S{s}_C{c}" for s,c in product(STOPS,CIBLES)]


def sorties(path, atr):
    p = path[0].open
    terminal = [path[-1].close/p]
    yield terminal
    yield chemin(path)[4][2]
    stop = max(.85, 1-2*atr/p)
    yield next(([min(stop,b.open/p)] for b in path if b.low/p<=stop),terminal)
    yield next(([path[i].open/p] for i in range(6,len(path))
                if path[i-1].close < path[i-6].close),terminal)
    bas = {s:next((i for i,b in enumerate(path) if b.low<=p*(1-s/100)),999) for s in STOPS}
    haut = {c:next((i for i,b in enumerate(path) if b.high+1e-9>=p*(1+c/100)),999) for c in CIBLES}
    for s,c in product(STOPS,CIBLES):
        i,j = bas[s],haut[c]
        cible = 1+c/100
        if i==j==999:
            yield terminal
        elif j<i or (i==j and path[i].open/p>=cible):
            yield [cible]
        else:
            yield [min(path[i].open/p,1-s/100)]


def choisir(options, an):
    scores = []
    for cle, years in options.items():
        stress = [r[1] for y,rows in years.items() if y<an for r in rows]
        if len(stress)>=100:
            scores.append((fmean(stress),cle))
    return max(scores)[1] if scores else None


def p_corrige(ecarts):
    tests = product((-1,1),repeat=len(ecarts))
    k = sum(sum(x*s for x,s in zip(ecarts,t))>=sum(ecarts)-1e-10 for t in tests)
    return min(1,len(FAMILLES)*k/2**len(ecarts))


def trajectoire(values):
    haut = capital = 1
    dd = 0
    for r in values:
        capital *= 1+r
        haut = max(haut,capital)
        dd = min(dd,capital/haut-1)
    return capital,dd


def risque(blocs):
    r = [fmean(x[0] for x in rows)/100 for rows in blocs]
    rng = Random(20261214)
    paths = [trajectoire(rng.choices(r,k=len(r))) for _ in range(5000)]
    capital,dd = trajectoire(r)
    taux = capital**(1/len(r))-1
    downside = fmean(min(x,0)**2 for x in r)**.5
    return (len(r),100*taux,100*dd,fmean(r)/pstdev(r) if pstdev(r) else "",
            fmean(r)/downside if downside else "",taux/abs(dd) if dd else "",
            sum(a<1 for a,b in paths)/50,sum(b<=-.5 for a,b in paths)/50,
            100*sorted(b for a,b in paths)[249])


def construire():
    series = {c:[b for b in s if b.volume>0 and b.close>0 and 2017<=b.date.year and b.date.date()<=FIN]
              for c,s in sorted(charger_cache().items())}
    marche = defaultdict(list)
    for serie in series.values():
        for i in range(20,len(serie)):
            marche[serie[i].date.date()].append(serie[i].close/serie[i-20].close-1)
    dates = sorted({b.date.date() for s in series.values() for b in s})
    rang = {d:i for i,d in enumerate(dates)}
    bars = {c:{b.date.date():b for b in s} for c,s in series.items()}
    med = {d:median(v) for d,v in marche.items() if len(v)>=10}
    candidats = []
    for c,s in series.items():
        for i in range(89,len(s)):
            d = s[i].date.date()
            if d not in med:
                continue
            obs = s[i-89:i+1]
            noms = tuple(analyser(obs,med[d]))
            atr = fmean(max(b.high,a.close)-min(b.low,a.close)
                        for a,b in zip(obs[-15:-1],obs[-14:])) if noms else 0
            candidats.append((c,d,s[i].close,noms,atr))
    options = {nom:defaultdict(lambda:defaultdict(list)) for nom in FAMILLES}
    for h in H:
        refs,pool = defaultdict(dict),defaultdict(list)
        fin,retenus = {},[]
        for c,d,close,noms,atr in candidats:
            i = rang[d]
            if i+h>=len(dates) or dates[i+h].year!=d.year:
                continue
            s = bars[c]
            a,b = s.get(dates[i+1]),s.get(dates[i+h])
            if not a or not b or not valide(a) or not valide(b) or a.open>close*1.03:
                continue
            refs[d][c] = net([b.close/a.open],h)
            pool[c,d.year].append(refs[d][c])
            if not noms:
                continue
            path = [s[j] for j in dates[i+1:i+h+1] if j in s]
            if not all(map(valide,path)):
                continue
            for nom in noms:
                if i>=fin.get((nom,c),-1):
                    fin[nom,c]=i+h
                    retenus.append((nom,c,d,path,atr))
        for nom,c,d,path,atr in retenus:
            autres = [r for k,r in refs[d].items() if k!=c]
            temoins = pool[c,d.year]
            if len(autres)<5 or len(temoins)<2:
                continue
            pair = median(autres)
            ref = (sum(temoins)-refs[d][c])/(len(temoins)-1)
            for regle,ventes in zip(REGLES,sorties(path,atr),strict=True):
                options[nom][h,regle][d.year].append(
                    (net(ventes,h),net(ventes,h,True),pair,ref,d,c,refs[d][c]))
        print(h,len(retenus),flush=True)
    return options


def bilan(rows):
    return (len(rows),*stats([x[0] for x in rows]),*(fmean(r[i] for r in rows) for i in (1,2,3,6)))


def run(dest):
    dest.mkdir(exist_ok=True,parents=True)
    grille,walk,total,risques,traces = [],[],[],[],[]
    for nom,options in construire().items():
        for (h,regle),years in options.items():
            for an,rows in years.items():
                grille.append((nom,an,h,regle,*bilan(rows)))
        blocs = []
        for an in range(2021,FIN.year+1):
            cle = choisir(options,an)
            if not cle or not options[cle].get(an):
                continue
            rows = options[cle][an]
            blocs.append(rows)
            walk.append((nom,an,*cle,*bilan(rows)))
            traces.extend((nom,an,*cle,*r) for r in rows)
        if not blocs:
            continue
        n,m,pf,st,pr,tm,garde = bilan(sum(blocs,[]))
        p = p_corrige([fmean(x[0]-x[3] for x in rows) for rows in blocs])
        ok = n>=100 and m>0 and pf>=1.3 and st>0 and m>max(pr,tm) and p<.05
        total.append((nom,n,m,pf,st,pr,tm,p,ok,garde))
        risques.append((nom,*risque(blocs)))
    entete = "Signal Annee Seances Regle N Net PF Stress Pairs Temoin Conservation"
    ecrire(dest/"walk.csv",entete,walk)
    ecrire(dest/"walk_grille.csv",entete,grille)
    ecrire(dest/"walk_bilan.csv","Signal N Net PF Stress Pairs Temoin P_corrige Admissible Conservation",total)
    ecrire(dest/"walk_risque.csv","Signal Annees TCAM Recul_annuel Sharpe Sortino Calmar P_perte_MC P_recul50_MC Recul_q05_MC",risques)
    ecrire(dest/"walk_traces.csv","Signal Annee Seances Regle Net Stress Pairs Temoin Date Titre Conservation",traces)
    texte=["# Validation glissante des sorties", "",
           "| Signal | Cas | Net % | PF | Stress % | Pairs % | Autres dates % | p ajusté | Revue statistique |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for nom,n,m,pf,st,pr,tm,p,ok,garde in total:
        texte.append(f"| {nom} | {n} | {m:.2f} | {pf:.2f} | {st:.2f} | {pr:.2f} | {tm:.2f} | {p:.4f} | {'Possible' if ok else 'Bloquée'} |")
    texte.extend(["", "Choix chaque janvier dès 2021 sur années antérieures depuis 2017. Minimum 100 cas et moyenne sous stress maximale parmi 116 couples durée-sortie par signal. Fenêtres purgées en fin d’année. 2026 partielle au 11 décembre.",
        "", "Achat prochaine ouverture sous plafond +3 %. Une fenêtre par titre sans chevauchement pour chaque durée de 5, 10, 20 ou 60 séances. Stops 3/5/8/10/15 % avec objectifs 5/8/10/15/20 %, conservation, stop fixe de deux ATR14 plafonné à 15 %, prochaine ouverture après momentum 5 négatif, tiers 20/35/50 % avec stop 15 %, seuil de revient puis suivi 10 %. Priorité au stop sauf ouverture au-dessus de la cible fixe. Séances intermédiaires absentes assimilées à des jours sans transaction. Bornes manquantes exclues.",
        "", "Rendement de prix sans dividendes, 1,4 % par opération. Stress sur 100 000 F avec glissement 0,5 %, minimum de courtage et garde sur durée entière. Pairs en conservation médiane le même jour. Témoins en conservation sur les autres dates du même titre et de la même année. Test par inversion des signes des écarts moyens annuels contre les témoins, Bonferroni sur trois familles. La grille est réservée à l’apprentissage. Six blocs au maximum, inférence fragile sous hypothèse de symétrie et indépendance.",
        "", "Risque approximé à enveloppes égales par opération annuelle, capitalisé en fin d’année. Ratios Sharpe et Sortino à taux nul. Calmar et recul sur fins d’année uniquement. Les 5 000 trajectoires rééchantillonnent les années avec remise. Le recul de 50 % mesure une perte extrême, sans mesurer la ruine réelle. Biais de survivance possible. Aucun feu vert automatique."])
    (dest/"walk.md").write_text("\n".join(texte)+"\n",encoding="utf8")
    print(total)


if __name__ == "__main__":
    run(Path(sys.argv[1]))

