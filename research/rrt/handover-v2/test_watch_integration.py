import unittest
import pandas as pd
from cv03_watch45 import confirmed_windows


class WatchIntegration(unittest.TestCase):
    def setUp(self):
        dates = pd.date_range("2020-01-01", periods=70)
        self.f = pd.DataFrame(dict(date=dates, high=104., low=100., close=102.,
                                   ema7=101., sma30=100., macd=1., ema7_cross_down_sma30=False))
        self.n = 18
        for n in [18, 30]:
            self.f.loc[n, "ema7_cross_down_sma30"] = True
            self.f.loc[n:n+1, "ema7"] = 99
        self.w = pd.DataFrame({"date":dates[[18,30]], "warning":True})
        self.events = [{"time": d.strftime("%Y-%m-%d"), "kind":"gom_tich_luy"} for d in dates]

    def test_confirmation_breach_fast_recovery_overlap_and_expiry(self):
        n = self.n
        self.f.loc[n+4, "low"] = 97
        self.f.loc[n+8, "low"] = 97
        self.f.loc[n+24,"high"] = 110
        self.f.loc[n+25:,"close"] = 111
        self.f.loc[n+25:,"high"] = 113
        rows = confirmed_windows(self.f, self.w, self.events)
        first = [r for r in rows if r["N"] == self.events[n]["time"]]
        self.assertEqual([r["offset"] for r in first],list(range(2,45)))
        self.assertFalse(first[2]["yellow"])
        self.assertEqual(first[2]["notes"], ["Vào vùng bán tháo"])
        self.assertEqual(first[3]["notes"], ["Vừa thoát vùng bán tháo","Phục hồi nhanh – Khả năng vượt đỉnh ước tính 50%"])
        self.assertEqual(first[7]["notes"], ["Vừa thoát vùng bán tháo"])
        self.assertEqual(first[23]["top"],110)
        self.assertEqual(first[23]["notes"],["Đã tăng giá sau khi gom"])
        self.assertFalse(any(r["yellow"] for r in first[23:]))
        for k in range(n, len(self.f)+1):
            prefix=self.f.iloc[:k]
            out=confirmed_windows(prefix, self.w[self.w.date.isin(prefix.date)],self.events[:k])
            self.assertEqual(out,[r for r in rows if r["date"] <= self.events[k-1]["time"]])

    def test_unknown_support_or_ineligible(self):
        self.f.loc[:self.n-1,"close"]=100
        rows=confirmed_windows(self.f,self.w,[])
        self.assertTrue(all(not r["yellow"] and r["top"] is None for r in rows))
        self.assertIsNone(rows[0]["support"])

if __name__ == "__main__":
    unittest.main()
