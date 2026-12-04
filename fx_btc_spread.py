"""SAME LOGIC on forex and crypto: daily candle closes inside a RED cloud after closing below it (STRICT = cloud top flat >= 10 days; RELAXED = any), buy a WIDE BULL CALL SPREAD (buy ATM call, sell call one weekly-sigma above ~ same as 1.9% on Nifty), first expiry with >= 5 days left, exit at the cloud top else after 10 bars (and the 60-bar version for comparison). No stop. Last 10 years.
USDT has no price chart of its own (it is ~1 USD), so USD/INR is used as the stand-in for USDT/INR. Option prices MODELLED: Black-Scholes r 6.5%, vol = 1.1 x 20-day realised vol, cost 2% of premium. Forex expiry = last day of month; BTC/ETH = weekly Friday. Results as % of the amount paid (debit)."""
import numpy as np, pandas as pd, math, calendar
src = open("nostop_option_tenure.py").read().split("rows = []\nfor flat in (1, 10):")[0]; exec(src)
FILES = {"USD/INR (USDT proxy)": ("mk_usdinr.csv", 252, "M"), "EUR/USD": ("mk_eurusd.csv", 252, "M"), "GBP/USD": ("mk_gbpusd.csv", 252, "M"), "USD/JPY": ("mk_usdjpy.csv", 252, "M"), "AUD/USD": ("mk_audusd.csv", 252, "M"), "BTC": ("d_btc.csv", 365, "W"), "ETH": ("d_eth.csv", 365, "W")}
def rdd(f): d = pd.read_csv(f, index_col=0, parse_dates=True)[["Open", "High", "Low", "Close"]].dropna(); return d
def expiries(kind, a, b):
    if kind == "W": return list(pd.date_range(a, b, freq="W-FRI"))
    return [pd.Timestamp(y, m, calendar.monthrange(y, m)[1]) for y in range(a.year, b.year + 1) for m in range(1, 13)]
rows = []
for name, (f, ann, kind) in FILES.items():
    try: df = rdd(f)
    except Exception as ex: print(name, "no data", ex); continue
    rv = np.log(df.Close).diff().rolling(20).std().shift(1) * math.sqrt(ann); END = df.index[-1]; START = END - pd.DateOffset(years=10); EXs = expiries(kind, df.index[0], END + pd.Timedelta(days=60))
    for flat, pat in ((10, "STRICT"), (1, "RELAXED")):
        for t in signals(df, 10, flat):
            es = [x for x in EXs if (x - t["d0"]).days >= 5]; e = es[0]; i = df.index.get_loc(t["d0"])
            for X in (10, 60):
                u = dict(t)
                if t["days"] > X: k = i + X; u.update(d1=df.index[k], S1=df.Close.iloc[k], res="TIME EXIT", days=X)
                S0, S1, d0, d1 = u["S0"], u["S1"], u["d0"], u["d1"]; iv0 = 1.1 * rv.loc[:d0].iloc[-1]; iv1 = 1.1 * rv.loc[:d1].iloc[-1]
                if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: continue
                off = iv0 * math.sqrt(7 / 365); K0 = S0; K1 = S0 * (1 + off); T0 = (e - d0).days / 365 + .1 / 365; a0, b0 = call(S0, K0, T0, iv0), call(S0, K1, T0, iv0)
                if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; a1, b1 = call(S1, K0, T1, iv1), call(S1, K1, T1, iv1)
                else: Ec = df.Close.loc[:e].iloc[-1]; a1, b1 = max(Ec - K0, 0.0), max(Ec - K1, 0.0)
                deb = a0 - b0; pl = (a1 - b1) - deb - 0.02 * (a0 + b0); tc = u["res"] == "TOUCHED"
                rows.append(dict(market=name, pattern=pat, X=X, signal=d0.date(), spot=S0, buy=K0, sell=round(K1, 4), expiry=e.date(), days=u["days"], touched=tc, touch_alive=bool(tc and d1 <= e), pay_pct_spot=100 * deb / S0, ret_pct=100 * pl / deb, profit=pl > 0))
R = pd.DataFrame(rows); R.to_csv("fx_btc_spread_trades.csv", index=False)
for pat in ("STRICT", "RELAXED"):
    print(f"\n===== {pat} pattern =====")
    for X in (10, 60):
        print(f"  --- exit at cloud top, else after {X} bars ---")
        for m in FILES:
            Y = R[(R.market == m) & (R.pattern == pat) & (R.X == X)]
            if not len(Y): print(f"    {m:22s}: no trades"); continue
            print(f"    {m:22s}: {len(Y):2d} trades | touched cloud top {int(Y.touched.sum()):2d} ({100*Y.touched.mean():3.0f}%) | alive at touch {int(Y.touch_alive.sum()):2d} | win {100*Y.profit.mean():3.0f}% | avg return {Y.ret_pct.mean():+6.1f}% of premium | sum of returns {Y.ret_pct.sum():+7.0f}% | worst {Y.ret_pct.min():+5.0f}% best {Y.ret_pct.max():+5.0f}%")
        Z = R[(R.pattern == pat) & (R.X == X)]; print(f"    {'ALL MARKETS':22s}: {len(Z):2d} trades | win {100*Z.profit.mean():3.0f}% | avg return {Z.ret_pct.mean():+6.1f}% | median {Z.ret_pct.median():+6.1f}%")
S = R[(R.pattern == "STRICT") & (R.X == 10)]; pd.set_option("display.width", 250); print("\nSTRICT, 10-bar exit, trade sheet:"); print(S[["market", "signal", "spot", "sell", "expiry", "days", "touched", "pay_pct_spot", "ret_pct"]].round(2).to_string(index=False))
