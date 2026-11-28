"""BULL CALL SPREAD on forex, last 10 years: GBP/USD, EUR/USD, USD/INR, GBP/JPY, USD/JPY. Entry: DAILY candle closes inside a RED cloud after closing below it (STRICT = cloud top flat >= 10 days = the flat-cloud setup; RELAXED = any red cloud). BUY the ATM call, SELL the call 0.5% (or 1%) above (out of the money). Expiry = month end with >= 10 days left. Exit when the price TOUCHES the cloud top, else after 10 bars (60-bar version also).
Prices MODELLED (Black-Scholes r 6.5%, vol 1.1 x 20d realised vol); cost 2% of premiums. Returns = % of the amount paid (the maximum loss)."""
import numpy as np, pandas as pd, math, calendar
src = open("nostop_option_tenure.py").read().split("rows = []\nfor flat in (1, 10):")[0]; exec(src)
FILES = {"GBP/USD": "mk_gbpusd.csv", "EUR/USD": "mk_eurusd.csv", "USD/INR": "mk_usdinr.csv", "GBP/JPY": "mk_gbpjpy.csv", "USD/JPY": "mk_usdjpy.csv"}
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
                for w in (0.5, 1.0):
                    K0, K1 = S0, S0 * (1 + w / 100); T0 = (e - d0).days / 365 + .1 / 365; a0, b0 = call(S0, K0, T0, iv0), call(S0, K1, T0, iv0)
                    if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; a1, b1 = call(S1, K0, T1, iv1), call(S1, K1, T1, iv1)
                    else: Ec = df.Close.loc[:e].iloc[-1]; a1, b1 = max(Ec - K0, 0.0), max(Ec - K1, 0.0)
                    deb = a0 - b0; pl = (a1 - b1) - deb - 0.02 * (a0 + b0)
                    if deb <= 0: continue
                    rows.append(dict(market=name, pattern=pat, X=X, width=w, signal=d0.date(), spot=S0, buy=K0, sell=K1, expiry=e.date(), days=u["days"], touched=u["res"] == "TOUCHED", touch_alive=bool(u["res"] == "TOUCHED" and d1 <= e), pay_pct_spot=100 * deb / S0, max_gain_pct=100 * ((K1 - K0) - deb) / deb, ret=100 * pl / deb, win=pl > 0))
R = pd.DataFrame(rows); R.to_csv("fx_bull_call_spread_trades.csv", index=False); pd.set_option("display.width", 250)
for pat in ("STRICT", "RELAXED"):
    for w in (0.5, 1.0):
        print(f"\n===== {pat} flat-cloud setup | BUY ATM call / SELL call {w}% above | 10 years =====")
        for X in (10, 60):
            print(f"  --- exit at cloud top, else after {X} bars ---")
            for m in list(FILES) + ["ALL"]:
                Y = R[(R.pattern == pat) & (R.width == w) & (R.X == X)]; Y = Y if m == "ALL" else Y[Y.market == m]
                if not len(Y): print(f"    {m:8s}: no trades"); continue
                print(f"    {m:8s}: {len(Y):3d} trades | touched {int(Y.touched.sum()):3d} (alive at touch {int(Y.touch_alive.sum()):3d}) | win {100*Y.win.mean():3.0f}% | avg return {Y.ret.mean():+6.1f}% | median {Y.ret.median():+6.1f}% | sum {Y.ret.sum():+6.0f}% | worst {Y.ret.min():+4.0f}% best {Y.ret.max():+5.0f}%")
S = R[(R.pattern == "STRICT") & (R.width == 0.5) & (R.X == 10)]; print("\nSTRICT, 0.5% spread, 10-bar exit, trade sheet:"); print(S[["market", "signal", "spot", "sell", "expiry", "days", "touched", "pay_pct_spot", "ret"]].round(3).to_string(index=False))
