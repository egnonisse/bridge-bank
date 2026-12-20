from types import SimpleNamespace
import pytest
from src.backtesting.walk_spec import REGLES, choisir, p_corrige, sorties, trajectoire


def b(o=100,h=100,l=100,c=100):
    return SimpleNamespace(open=o, high=h, low=l, close=c)


def test_fenetre_stricte():
    options={(5,"A"):{2020:[(0,1)]*100,2021:[(0,-5)]*100},
             (10,"B"):{2020:[(0,-1)]*100,2021:[(0,10)]*100}}
    assert choisir(options,2020) is None
    assert choisir(options,2021)==(5,"A")
    assert choisir(options,2022)==(10,"B")


def test_conflit_et_gap():
    x=dict(zip(REGLES,sorties([b(h=130,l=70)],3),strict=True))
    assert len(x)==29
    assert x["S5_C8"]==pytest.approx([.95])
    assert x["ATR"]==pytest.approx([.94])
    y=dict(zip(REGLES,sorties([b(),b(70,90,65,80)],3),strict=True))
    assert y["S8_C8"]==[.7]


def test_momentum_ouverture_suivante():
    x=dict(zip(REGLES,sorties([b()]*5+[b(100,100,96,97),b(91,100,90)],3)))
    assert x["Momentum"]==[.91]


def test_signes():
    assert p_corrige([1]*6)==pytest.approx(3/64)
    assert p_corrige([0]*6)==1
    assert trajectoire([.1,-.5])==pytest.approx((.55,-.5))
