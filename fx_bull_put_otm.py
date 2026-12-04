"""BULL PUT SPREAD (credit spread) on GBP/USD, EUR/USD, USD/INR and USD/JPY (the 'USD' pair), last 5 years. Entry: daily candle closes inside a RED cloud after closing below it (STRICT = cloud top flat >= 10 days; RELAXED = any). SELL the put 0.50% OUT OF THE MONEY (strike = 99.5% of price), BUY the put one weekly-sigma below (protection). Profit if the price stays up/rises; max profit = credit received, max loss = width - credit.
Exit when the price TOUCHES the cloud top, else after 10 bars (and 60-bar version). Expiry = month end, first one with >= 10 days left. Prices MODELLED (Black-Scholes, r 6.5%, vol = 1.1 x 20-day realised vol); cost 2% of premiums. Returns = % of max risk. USD/INR also in Rs per lot of 1,000 USD."""
import numpy as np, pandas as pd, math, calendar
src = open("nostop_option_tenure.py").read().split("rows = []\nfor flat in (1, 10):")[0]; exec(src)
FILES = {"GBP/USD": "mk_gbpusd.csv", "EUR/USD": "mk_eurusd.csv", "USD/INR": "mk_usdinr.csv", "USD/JPY": "mk_usdjpy.csv"}
put = lambda S, K, T, v: call(S, K, T, v) - S + K * math.exp(-0.065 * T)
rows = []
for name, f in FILES.items():
    df = pd.read_csv(f, index_col=0, parse_dates=True)[["Open", "High", "Low", "Close"]].dropna(); rv = np.log(df.Close).diff().rolling(20).std().shift(1) * math.sqrt(252); END = df.index[-1]
    EXs = [pd.Timestamp(y, m, calendar.monthrange(y, m)[1]) for y in range(2015, 2028) for m in range(1, 13)]
    for flat, pat in ((10, "STRICT"), (1, "RELAXED")):
        for t in signals(df, 5, flat):
            e = [x for x in EXs if (x - t["d0"]).days >= 10][0]; i = df.index.get_loc(t["d0"])
            for X in (10, 60):
                u = dict(t)
                if t["days"] > X: k = i + X; u.update(d1=df.index[k], S1=df.Close.iloc[k], res="TIME EXIT", days=X)
                S0, S1, d0, d1 = u["S0"], u["S1"], u["d0"], u["d1"]; iv0 = 1.1 * rv.loc[:d0].iloc[-1]; iv1 = 1.1 * rv.loc[:d1].iloc[-1]
                if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: continue
                Ks = S0 * 0.995; Kb = Ks * (1 - iv0 * math.sqrt(7 / 365)); T0 = (e - d0).days / 365 + .1 / 365; ps0, pb0 = put(S0, Ks, T0, iv0), put(S0, Kb, T0, iv0)
                if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; ps1, pb1 = put(S1, Ks, T1, iv1), put(S1, Kb, T1, iv1)
                else: Ec = df.Close.loc[:e].iloc[-1]; ps1, pb1 = max(Ks - Ec, 0.0), max(Kb - Ec, 0.0)
                credit = ps0 - pb0; risk = (Ks - Kb) - credit; pl = credit - (ps1 - pb1) - 0.02 * (ps0 + pb0)
                if credit <= 0 or risk <= 0: continue
                rows.append(dict(market=name, pattern=pat, X=X, signal=d0.date(), spot=S0, sell_put=Ks, buy_put=Kb, expiry=e.date(), days=u["days"], touched=u["res"] == "TOUCHED", credit_pct_spot=100 * credit / S0, risk_pct_spot=100 * risk / S0, ret_on_risk=100 * pl / risk, rs_per_lot=pl * 1000 if name == "USD/INR" else np.nan, win=pl > 0))
R = pd.DataFrame(rows); R.to_csv("fx_bull_put_otm_trades.csv", index=False)
for pat in ("STRICT", "RELAXED"):
    print(f"\n===== {pat}, bull put spread, last 5 years =====")
    for X in (10, 60):
        print(f"  --- exit at cloud top, else after {X} bars ---")
        for m in list(FILES) + ["ALL"]:
            Y = R[(R.pattern == pat) & (R.X == X)] if m == "ALL" else R[(R.market == m) & (R.pattern == pat) & (R.X == X)]
            if not len(Y): print(f"    {m:8s}: no trades"); continue
            ex = f" | USD/INR total Rs{Y.rs_per_lot.sum():,.0f} per lot" if m == "USD/INR" else ""
            print(f"    {m:8s}: {len(Y):2d} trades | touched {int(Y.touched.sum()):2d} | win {100*Y.win.mean():3.0f}% | avg return on risk {Y.ret_on_risk.mean():+6.1f}% | sum {Y.ret_on_risk.sum():+6.0f}% | avg win {Y.ret_on_risk[Y.win].mean():+5.0f}% avg loss {Y.ret_on_risk[~Y.win].mean():+5.0f}% | worst {Y.ret_on_risk.min():+4.0f}%{ex}")
pd.set_option("display.width", 250); print("\nSTRICT, 10-bar exit, trade sheet:"); print(R[(R.pattern == "STRICT") & (R.X == 10)][["market", "signal", "spot", "sell_put", "buy_put", "expiry", "days", "touched", "credit_pct_spot", "risk_pct_spot", "ret_on_risk"]].round(3).to_string(index=False))
