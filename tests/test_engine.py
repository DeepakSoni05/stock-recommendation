import io
import json
import unittest
import numpy as np
import pandas as pd
from stocklens.demo import demo_prices
from stocklens.engine import Config, capped_weights, max_drawdown, metrics, read_prices, run, target

class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prices=demo_prices(sessions=480)
        cls.config=Config()
        cls.report=run(cls.prices,cls.config)

    def test_clean_csv(self):
        self.assertEqual(read_prices(io.StringIO(self.prices.to_csv())).shape,self.prices.shape)

    def test_no_missing_zero_or_negative_prices(self):
        for bad in (0,-5,np.nan,np.inf):
            x=self.prices.copy();x.iloc[20,1]=bad
            with self.assertRaises(ValueError):
                read_prices(x.to_csv())

    def test_duplicate_dates_rejected(self):
        x=pd.concat([self.prices,self.prices.iloc[:1]])
        with self.assertRaises(ValueError): read_prices(x.to_csv())

    def test_duplicate_columns_rejected(self):
        x=self.prices.copy();x.columns=["DUP"]*len(x.columns)
        with self.assertRaises(ValueError): read_prices(x.to_csv())

    def test_normalized_returns_scale_invariant(self):
        x=self.prices.copy();x["ALPHA_FIN"]*=50
        other=run(x,self.config)
        self.assertEqual([v["asset"] for v in self.report["rankings"]],[v["asset"] for v in other["rankings"]])
        np.testing.assert_allclose(self.report["equity"]["strategy"],other["equity"]["strategy"],atol=1e-10)

    def test_allocation_fully_invested_with_caps(self):
        _,w=target(self.prices.drop(columns=[self.config.benchmark]).iloc[-127:],self.config)
        self.assertAlmostEqual(w.sum(),1.)
        self.assertEqual((w>0).sum(),4)
        self.assertLessEqual(w.max(),.4+1e-10)
        self.assertGreaterEqual(w.min(),0)
        extreme=capped_weights([100.,1.,1.],.4)
        np.testing.assert_allclose(extreme,[.4,.3,.3])

    def test_every_historical_rebalance_respects_cap(self):
        frame=pd.DataFrame(self.report["holdings_log"])
        np.testing.assert_allclose(frame.groupby("execution_date").weight.sum(),1.)
        self.assertLessEqual(frame.weight.max(),.4+1e-10)

    def test_future_price_changes_do_not_change_past(self):
        boundary=330; x=self.prices.copy()
        x.iloc[boundary:,:]*=np.exp(np.linspace(0,1.2,len(x)-boundary))[:,None]
        other=run(x,self.config)
        cutoff=x.index[boundary-1].strftime("%Y-%m-%d")
        originals=[v for v in self.report["holdings_log"] if v["execution_date"]<=cutoff]
        changed=[v for v in other["holdings_log"] if v["execution_date"]<=cutoff]
        self.assertEqual(originals,changed)
        idx=self.report["equity"]["date"].index(cutoff)
        np.testing.assert_allclose(self.report["equity"]["strategy"][:idx+1],other["equity"]["strategy"][:idx+1])

    def test_execution_day_prices_excluded_from_signal(self):
        first=self.config.lookback+1
        x=self.prices.copy();x.iloc[first,1:]*=np.arange(2,10)
        other=run(x,self.config)
        self.assertEqual(self.report["holdings_log"][:4],other["holdings_log"][:4])

    def test_fee_model(self):
        free=run(self.prices,Config(cost_bps=0))
        costly=run(self.prices,Config(cost_bps=50))
        self.assertEqual(free["trading_cost_nav_units"],0.)
        self.assertGreater(costly["trading_cost_nav_units"],0.)
        self.assertLess(costly["equity"]["strategy"][-1],free["equity"]["strategy"][-1])
        self.assertNotEqual(free["equity"]["strategy"][1],costly["equity"]["strategy"][1])

    def test_drawdown_includes_initial_peak(self):
        self.assertAlmostEqual(max_drawdown([100,120,90,108]),-.25)
        self.assertAlmostEqual(metrics([1.,.8,1.])["max_drawdown"],-.2)

    def test_benchmark_not_in_allocation(self):
        self.assertNotIn(self.config.benchmark,self.report["assets"])
        self.assertNotIn(self.config.benchmark,[v["asset"] for v in self.report["holdings_log"]])

    def test_signal_dates_precede_execution(self):
        self.assertTrue(all(x["signal_date"]<x["execution_date"] for x in self.report["rebalance_log"]))

    def test_validation(self):
        for c in [Config(top_n=99),Config(benchmark="MISSING"),Config(profile="invalid"),Config(cost_bps=-1),Config(cap=.2)]:
            with self.assertRaises(ValueError):run(self.prices,c)

    def test_serializable(self):
        json.dumps(self.report,allow_nan=False)

if __name__=="__main__":unittest.main()
