"""STRICT FLAT-CLOUD setup on STOCKS (stocks_daily.csv.gz), last 10 years: daily candle closes inside a RED cloud after closing below it AND the cloud top is flat for >= 10 days. Target = the flat cloud top.
 PRICE VIEW: did the stock touch the cloud top (within 60 days / within 10 days), and was the stock higher after 10 bars.
 SPREAD VIEW (modelled): buy ATM call / sell call 1.9% above (and 1.0%), monthly expiry with >= 10 days left, exit at cloud top else day 10. Black-Scholes r 6.5%, vol = 1.1 x 20d realised vol, cost 2% of premiums. Returns = % of amount paid.
Stock prices are split/dividend adjusted; real stock-option strikes and lots differ, so read the spread numbers as approximate."""
import numpy as np, pandas as pd, math
src = open("nostop_option_tenure.py").read().split("rows = []\nfor flat in (1, 10):")[0]; exec(src)
S = pd.read_csv("stocks_daily.csv.gz", parse_dates=["Date"]); rows = []
for tk, g in S.groupby("Ticker"):
    df = g.set_index("Date")[["Open", "High", "Low", "Close"]].dropna().sort_index()
    if len(df) < 400: continue
    rv = np.log(df.Close).diff().rolling(20).std().shift(1) * math.sqrt(252)
    for t in signals(df, 10, 10):
        i = df.index.get_loc(t["d0"]); e = [x for x in EXP if (x - t["d0"]).days >= 10][0]; u = dict(t)
        if t["days"] > 10: k = i + 10; u.update(d1=df.index[k], S1=df.Close.iloc[k], res="TIME EXIT", days=10)
        S0, S1, d0, d1 = u["S0"], u["S1"], u["d0"], u["d1"]; iv0 = 1.1 * rv.loc[:d0].iloc[-1]; iv1 = 1.1 * rv.loc[:d1].iloc[-1]; row = dict(ticker=tk, signal=d0.date(), touch60=t["res"] == "TOUCHED", days60=t["days"], touch10=bool(t["res"] == "TOUCHED" and t["days"] <= 10), higher10=S1 > S0, move10=100 * (S1 / S0 - 1), target_pct=100 * (t["level"] / S0 - 1))
        if np.isfinite(iv0) and np.isfinite(iv1) and iv0 > 0:
            for w in (1.0, 1.9):
                K0, K1 = S0, S0 * (1 + w / 100); T0 = (e - d0).days / 365 + .1 / 365; a0, b0 = call(S0, K0, T0, iv0), call(S0, K1, T0, iv0)
                if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; a1, b1 = call(S1, K0, T1, iv1), call(S1, K1, T1, iv1)
                else: Ec = df.Close.loc[:e].iloc[-1]; a1, b1 = max(Ec - K0, 0.0), max(Ec - K1, 0.0)
                deb = a0 - b0
                if deb > 0: pl = (a1 - b1) - deb - 0.02 * (a0 + b0); row[f"ret{w}"] = 100 * pl / deb
        rows.append(row)
R = pd.DataFrame(rows); R.to_csv("stocks_strict_flat_trades.csv", index=False); END = S.Date.max(); print(f"{S.Ticker.nunique()} stocks | {len(R)} strict flat-cloud setups in 10 years ({R.ticker.nunique()} stocks had at least one)")
print(f"\nPRICE VIEW: touched the flat cloud top within 60 days: {int(R.touch60.sum())} of {len(R)} ({100*R.touch60.mean():.0f}%) | within 10 days: {int(R.touch10.sum())} ({100*R.touch10.mean():.0f}%) | higher after 10 bars: {int(R.higher10.sum())} ({100*R.higher10.mean():.0f}%) | avg 10-bar move {R.move10.mean():+.2f}% | median days to touch {R[R.touch60].days60.median():.0f} | avg target distance {R.target_pct.mean():.1f}%")
for w in (1.0, 1.9):
    Y = R[f"ret{w}"].dropna(); print(f"SPREAD VIEW {w}%: {len(Y)} trades | positive {int((Y>0).sum())} ({100*(Y>0).mean():.0f}%) | avg return {Y.mean():+.1f}% | median {Y.median():+.1f}% | worst {Y.min():+.0f}% best {Y.max():+.0f}%")
print("\nBY YEAR (spread 1.9%):"); R["yr"] = pd.to_datetime(R.signal).dt.year; print(R.groupby("yr").agg(setups=("ticker", "size"), touched10=("touch10", "sum"), pos=("ret1.9", lambda x: int((x > 0).sum())), avg_ret=("ret1.9", "mean")).round(1).to_string())
print("\nBEST/WORST STOCKS (spread 1.9%, stocks with >= 3 setups):"); T = R.groupby("ticker").agg(n=("ret1.9", "count"), win=("ret1.9", lambda x: 100 * (x > 0).mean()), avg=("ret1.9", "mean")).round(1); T = T[T.n >= 3].sort_values("avg"); print(T.tail(8).to_string()); print(T.head(8).to_string())
