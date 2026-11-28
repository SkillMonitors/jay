"""HOW MANY DAYS until the price touches the cloud top after a red-cloud breakout (daily candle closes inside a red cloud after closing below it). Last 10 years, every market. Days = trading bars (BTC/ETH: calendar days); calendar days also shown. Max wait 60 bars."""
import numpy as np, pandas as pd
src = open("nostop_option_tenure.py").read().split("rows = []\nfor flat in (1, 10):")[0]; exec(src)
F = {"Nifty 50": "mk_nifty_50.csv", "Bank Nifty": "mk_bank_nifty.csv", "Sensex": "mk_sensex.csv", "Nifty Midcap 50": "mk_midcap50.csv", "USD/INR": "mk_usdinr.csv", "EUR/USD": "mk_eurusd.csv", "GBP/USD": "mk_gbpusd.csv", "USD/JPY": "mk_usdjpy.csv", "AUD/USD": "mk_audusd.csv", "BTC": "d_btc.csv", "ETH": "d_eth.csv"}
rows = []
for n, f in F.items():
    df = pd.read_csv(f, index_col=0, parse_dates=True)[["Open", "High", "Low", "Close"]].dropna()
    for flat, pat in ((10, "STRICT"), (1, "RELAXED")):
        for t in signals(df, 10, flat): rows.append(dict(market=n, pattern=pat, signal=t["d0"].date(), touched=t["res"] == "TOUCHED", days=t["days"], cal_days=(t["d1"] - t["d0"]).days))
R = pd.DataFrame(rows); R.to_csv("days_to_touch.csv", index=False); B = [1, 3, 5, 10, 20, 60]
for pat in ("STRICT", "RELAXED"):
    print(f"\n===== {pat}: days (trading bars) from entry until the price touches the cloud top =====")
    print(f"{'market':16s} {'trades':>6s} {'touched':>8s} {'median':>6s} {'avg':>5s} {'fastest':>7s} {'slowest':>7s} | % of ALL trades already touched within: " + "  ".join(f"{b:>3d}d" for b in B))
    for n in list(F) + ["ALL"]:
        X = R[(R.pattern == pat)] if n == "ALL" else R[(R.pattern == pat) & (R.market == n)]
        if not len(X): continue
        T = X[X.touched]
        print(f"{n:16s} {len(X):6d} {len(T):4d}({100*len(T)/len(X):3.0f}%) {T.days.median() if len(T) else float('nan'):6.0f} {T.days.mean() if len(T) else float('nan'):5.1f} {T.days.min() if len(T) else 0:7d} {T.days.max() if len(T) else 0:7d} | " + "  ".join(f"{100*(X.touched & (X.days <= b)).mean():3.0f}%" for b in B))
S = R[(R.pattern == "STRICT") & R.touched].sort_values(["market", "signal"]); print("\nSTRICT touched trades, days taken (trading bars / calendar days):")
for n, g in S.groupby("market"): print(f"  {n:16s}", ", ".join(f"{s}: {d}d/{c}c" for s, d, c in zip(g.signal, g.days, g.cal_days)))
