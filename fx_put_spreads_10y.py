"""Put spreads built from ATM and 0.5% OUT-OF-THE-MONEY puts, GBP/USD, EUR/USD, USD/INR, GBP/JPY, USD/JPY, last 10 YEARS. Expiry (month end) must be >= 10 days away. Entry: daily red-cloud breakout (STRICT = flat top >= 10 days, RELAXED = any); exit at the cloud top else after 10 bars (60-bar version also).
 A) AS YOU WROTE IT: SELL the OTM put (99.5% of price) + BUY the ATM put = a BEAR put spread (pays if the price FALLS).   B) BULL put spread with the same two strikes: SELL the ATM put + BUY the OTM put (pays if the price holds/rises).
Prices MODELLED (Black-Scholes, r 6.5%, vol 1.1 x 20d realised vol); cost 2% of premiums. Returns = % of max risk."""
import numpy as np, pandas as pd, math, calendar
src = open("nostop_option_tenure.py").read().split("rows = []\nfor flat in (1, 10):")[0]; exec(src)
FILES = {"GBP/USD": "mk_gbpusd.csv", "EUR/USD": "mk_eurusd.csv", "USD/INR": "mk_usdinr.csv", "GBP/JPY": "mk_gbpjpy.csv", "USD/JPY": "mk_usdjpy.csv"}
put = lambda S, K, T, v: call(S, K, T, v) - S + K * math.exp(-0.065 * T)
rows = []
for name, f in FILES.items():
    df = pd.read_csv(f, index_col=0, parse_dates=True)[["Open", "High", "Low", "Close"]].dropna(); rv = np.log(df.Close).diff().rolling(20).std().shift(1) * math.sqrt(252)
    EXs = [pd.Timestamp(y, m, calendar.monthrange(y, m)[1]) for y in range(2015, 2028) for m in range(1, 13)]
    for flat, pat in ((10, "STRICT"), (1, "RELAXED")):
        for t in signals(df, 10, flat):
            e = [x for x in EXs if (x - t["d0"]).days >= 10][0]; i = df.index.get_loc(t["d0"])
            for X in (10, 60):
                u = dict(t)
                if t["days"] > X: k = i + X; u.update(d1=df.index[k], S1=df.Close.iloc[k], res="TIME EXIT", days=X)
                S0, S1, d0, d1 = u["S0"], u["S1"], u["d0"], u["d1"]; iv0 = 1.1 * rv.loc[:d0].iloc[-1]; iv1 = 1.1 * rv.loc[:d1].iloc[-1]
                if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: continue
                Ka, Ko = S0, S0 * 0.995; T0 = (e - d0).days / 365 + .1 / 365; pa0, po0 = put(S0, Ka, T0, iv0), put(S0, Ko, T0, iv0)
                if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; pa1, po1 = put(S1, Ka, T1, iv1), put(S1, Ko, T1, iv1)
                else: Ec = df.Close.loc[:e].iloc[-1]; pa1, po1 = max(Ka - Ec, 0.0), max(Ko - Ec, 0.0)
                cost = 0.02 * (pa0 + po0); width = Ka - Ko; base = dict(market=name, pattern=pat, X=X, signal=d0.date(), touched=u["res"] == "TOUCHED", days=u["days"], expiry=e.date(), move_pct=100 * (S1 / S0 - 1))
                debit = pa0 - po0; plA = (pa1 - po1) - debit - cost                    # A: long ATM put, short OTM put
                credit = pa0 - po0; plB = credit - (pa1 - po1) - cost                  # B: short ATM put, long OTM put
                if debit > 0 and width - debit > 0:
                    rows.append(dict(structure="A bear (sell OTM put, buy ATM put)", ret=100 * plA / debit, win=plA > 0, **base)); rows.append(dict(structure="B bull (sell ATM put, buy OTM put)", ret=100 * plB / (width - credit), win=plB > 0, **base))
R = pd.DataFrame(rows); R.to_csv("fx_put_spreads_10y_trades.csv", index=False)
for pat in ("STRICT", "RELAXED"):
    for st in R.structure.unique():
        print(f"\n===== {pat} | {st} | 10 years =====")
        for X in (10, 60):
            print(f"  --- exit at cloud top, else after {X} bars ---")
            for m in list(FILES) + ["ALL"]:
                Y = R[(R.pattern == pat) & (R.structure == st) & (R.X == X)]; Y = Y if m == "ALL" else Y[Y.market == m]
                if not len(Y): print(f"    {m:8s}: no trades"); continue
                print(f"    {m:8s}: {len(Y):3d} trades | touched {int(Y.touched.sum()):3d} | win {100*Y.win.mean():3.0f}% | avg return {Y.ret.mean():+6.1f}% of risk | sum {Y.ret.sum():+7.0f}% | avg win {Y.ret[Y.win].mean():+5.0f}% avg loss {Y.ret[~Y.win].mean():+5.0f}% | avg price move {Y.move_pct.mean():+.2f}%")
