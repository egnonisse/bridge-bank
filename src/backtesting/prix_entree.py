"""Rejeu apparié des prix sur les occurrences déjà retenues dans temoins.csv."""
from collections import defaultdict
from pathlib import Path
from statistics import fmean
import csv
import sys
from .entrees_spec import charger_cache, periode, net, ecrire, valide
from .robustesse import intervalle


def remplir(path, plafond, jours, intra):
    for i,b in enumerate(path[:jours]):
        if b is None:
            continue
        if b.open <= plafond+1e-8:
            return i,b.open
        if intra and b.low < plafond-1e-8:
            return i,plafond
    return None


def sortie(path):
    p = path[0].open
    for b in path:
        if b.open >= 1.05*p:
            return 1.05
        if b.low <= .85*p:
            return min(.85,b.open/p)
        if b.high+1e-8 >= 1.05*p:
            return 1.05
    return path[-1].close/p


def run(dossier):
    hist = charger_cache()
    titres = {c:{b.date.date():b for b in s if b.volume>0 and b.close>0} for c,s in hist.items()}
    calendrier = sorted(set().union(*(set(s) for s in titres.values())))
    index = {str(d):i for i,d in enumerate(calendrier)}
    groupes = defaultdict(list)
    traces = []
    with (dossier/'temoins.csv').open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f,delimiter=';'):
            c, h, famille = r['Titre'],int(r['Séances']),r['Signal']
            i = index[r['Date']]
            d = calendrier[i]
            s = titres[c]
            prix = s[d].close
            path = [s.get(j) for j in calendrier[i+1:i+1+h]]
            assert len(path)==h and valide(path[0]) and valide(path[-1])
            base = net([path[-1].close/path[0].open],h)
            assert abs(base-float(r['Net']))<.00001
            for nom, plafond, duree, intra in [
                ('Ouverture +3',3,1,False),('Ouverture +1',1,1,False),
                ('Ouverture 0',0,1,False),('Ouverture -1',-1,1,False),
                ('Ouverture -2',-2,1,False),('Ouverture -3',-3,1,False),
                ('Limite -1 J1',-1,1,True),('Limite -1 J3',-1,3,True),
                ('Limite -2 J3',-2,3,True),('Limite -3 J3',-3,3,True),
                ('Sortie +5 ou -15',3,1,False)]:
                entree = remplir(path,prix*(1+plafond/100),duree,intra)
                gain = stress = 0.
                if entree:
                    j,p = entree
                    ratio = path[-1].close/p if not nom.startswith('Sortie') else sortie([b for b in path if b])
                    gain = net([ratio],h-j)
                    stress = net([ratio],h-j,True)
                cle = famille,h,nom
                obs = (c,d,base,gain,gain-base,stress,entree is not None)
                for lot in (periode(d),'Total'):
                    groupes[lot,*cle].append(obs)
                if famille=='Cassure volume' and h==5:
                    traces.append((c,d,prix,path[0].open,nom,entree[0]+1 if entree else '',entree[1] if entree else '',base,gain,stress))
    rows = []
    for k,obs in sorted(groupes.items()):
        executes = [x[3] for x in obs if x[6]]
        rates = [x[2] for x in obs if not x[6]]
        ic = intervalle(obs,4) if k[2] in (5,60) and k[3] in ('Ouverture -1','Ouverture -3','Limite -1 J3') else ('','')
        rows.append((*k,len(obs),len(executes),fmean(executes) if executes else '',
                     *(fmean(x[j] for x in obs) for j in (3,4,5)),
                     sum(x>0 for x in rates),sum(x<0 for x in rates),
                     sum(x>0 for x in executes),min(executes,default=''),*ic))
    ecrire(dossier/'prix_entree.csv','Lot Famille Séances Méthode N Achats Net_achat Net_signal Écart_base Stress_signal Gains_manqués Pertes_évitées Gains_réalisés Pire_achat Bas_delta Haut_delta',rows)
    ecrire(dossier/'prix_details.csv','Titre Date Référence Ouverture Méthode Séance_achat Prix_achat Net_base Net_signal Stress_signal',traces)


if __name__=='__main__':
    run(Path(sys.argv[1]))
