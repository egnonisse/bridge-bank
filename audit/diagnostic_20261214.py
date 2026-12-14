from datetime import date, timedelta
from types import SimpleNamespace as Obj
from unittest.mock import patch, Mock
from src.backtesting import backtest_noyau as b
from src import alerts
dates = [str(date(2025,1,1)+timedelta(days=i)) for i in range(50)]
bars = [Obj(date=d, close=100 if i<15 else 90) for i,d in enumerate(dates)]
facts = Obj(dividendes=[dict(ex_date=dates[15], montant=10/(1-b.IRVM))])
with patch("src.analyse.fondamentaux_historiques.fondamentaux_a_la_date",
           return_value=dict(net_yield=1,per=5,payout=0.4)):
    def run(hist, end):
        return b.backtester_noyau(hist, dict.fromkeys(hist,facts), dates[0],end,1000)
    print("drawdown attendu 0",run({"A":bars},dates[-1]).drawdown_max_pct)
    for n in [30,31]:
        print("selection",n,run({"A":bars[:n]},dates[10]).nb_titres)
    print("capital attendu 1000",run({"A":bars,"B":bars[11:]},dates[10]).valeur_finale)
with patch.object(alerts,"AlertEngine") as engine, patch.object(alerts.time,"sleep"):
    engine.return_value.check_once.return_value=[]
    alerts.run_loop(Mock(),Mock(),{},max_runs=3)
    print("iterations attendues 3",engine.return_value.check_once.call_count)
