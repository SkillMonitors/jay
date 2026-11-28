"""STRICT FLAT-CLOUD strategy, patient version: wait up to 60 trading days for the price to touch the flat cloud top. Wide BULL CALL SPREAD: buy ATM call, sell call 1.9% above, using a MONTHLY expiry far enough out to cover the 60-day wait.
Exit: price touches the flat cloud top (else close at day 60, or at expiry if that comes first). Indices (Nifty 50, Bank Nifty, Sensex, Midcap 50) last 10 years, plus the 48 stocks. Prices MODELLED (Black-Scholes r 6.5%, Nifty IV = India VIX, others 1.1 x 20d realised vol); cost 2% of premiums. Rs per lot with assumed lots.
Expiry choices: first monthly expiry with >= 30 / 60 / 90 calendar days left (60 trading days ~ 84 calendar days, so 90 covers the whole wait). Baseline = the earlier 10-day plan (>= 10 days, exit day 10)."""
import numpy as np, pandas as pd, math
src = open("all_indices_wide_spread.py").read().split("for n in DF:\n    for flat, nm")[0]; exec(src)
def spread(df, t, e, ivf, K0, K1, X):
    i = df.index.get_loc(t["d0"]); u = dict(t)
    if t["days"] > X: k = i + X; u.update(d1=df.index[k], S1=df.Close.iloc[k], res="TIME EXIT", days=X)
    d0, d1, S0, S1 = u["d0"], u["d1"], u["S0"], u["S1"]; iv0, iv1 = ivf(d0), ivf(d1)
    if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: return None
    T0 = (e - d0).days / 365 + .1 / 365; a0, b0 = call(S0, K0, T0, iv0), call(S0, K1, T0, iv0)
    if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; a1, b1 = call(S1, K0, T1, iv1), call(S1, K1, T1, iv1)
    else: Ec = df.Close.loc[:e].iloc[-1]; a1, b1 = max(Ec - K0, 0.0), max(Ec - K1, 0.0)
    deb = a0 - b0
    if deb <= 0: return None
    pl = (a1 - b1) - deb - 0.02 * (a0 + b0); return dict(touched=u["res"] == "TOUCHED", touch_alive=bool(u["res"] == "TOUCHED" and d1 <= e), expired_first=bool(d1 > e), days=u["days"], deb=deb, pl=pl, ret=100 * pl / deb, win=pl > 0)
PLANS = [("baseline: Nifty weekly / others monthly, >=10d, exit day 10", 10, 10, True), ("monthly >=30d, wait 60 bars", 30, 60, False), ("monthly >=60d, wait 60 bars", 60, 60, False), ("monthly >=90d, wait 60 bars", 90, 60, False)]
rows = []
for n in DF:
    for t in signals(DF[n], 10, 10):
        if t["d0"] < START: continue
        st = STEP[n]; S0 = t["S0"]; K0 = round(S0 / st) * st; K1 = max(round(S0 * 1.019 / st) * st, K0 + st)
        for lab, md, X, wk in PLANS:
            lst = WEEKLY if (wk and n == "Nifty 50") else EXP; e = [x for x in lst if (x - t["d0"]).days >= md][0]
            r = spread(DF[n], t, e, lambda d, n=n: iv_of(n, d), K0, K1, X)
            if r: rows.append(dict(plan=lab, index=n, signal=t["d0"].date(), buy=K0, sell=K1, expiry=e.date(), pay_Rs=r["deb"] * LOT[n], P_L_Rs=r["pl"] * LOT[n], **{k: r[k] for k in ("touched", "touch_alive", "expired_first", "days", "ret", "win")}))
R = pd.DataFrame(rows); R.to_csv("strict_60day_spread_trades.csv", index=False); pd.set_option("display.width", 250)
print("STRICT flat-cloud setup, 10 years, 4 indices: BUY ATM call / SELL call 1.9% above\n")
print(f"{'plan':58s} | trades | touched | touched before expiry | win% | avg ret | total Rs/lot | avg paid | worst Rs | maxDD Rs")
for lab, *_ in PLANS:
    Y = R[R.plan == lab].sort_values("signal"); eq = Y.P_L_Rs.cumsum()
    print(f"{lab:58s} | {len(Y):5d}  | {int(Y.touched.sum()):3d}     | {int(Y.touch_alive.sum()):3d}                   | {100*Y.win.mean():3.0f}% | {Y.ret.mean():+6.1f}% | {Y.P_L_Rs.sum():>9,.0f}   | {Y.pay_Rs.mean():>7,.0f}  | {Y.P_L_Rs.min():>8,.0f} | {(eq-eq.cummax()).min():>8,.0f}")
for lab in ("monthly >=90d, wait 60 bars",):
    print(f"\nBY INDEX ({lab}):")
    for n in DF:
        Y = R[(R.plan == lab) & (R["index"] == n)]; print(f"  {n:16s}: {len(Y)} trades | touched {int(Y.touched.sum())} ({100*Y.touched.mean():.0f}%) | win {100*Y.win.mean():.0f}% | avg days to touch {Y[Y.touched].days.mean():.1f} | total Rs{Y.P_L_Rs.sum():,.0f} | avg paid Rs{Y.pay_Rs.mean():,.0f}")
    Y = R[R.plan == lab].sort_values("signal"); Y["date"] = pd.to_datetime(Y.signal).dt.strftime("%d-%b-%y"); print("\nTRADE SHEET:"); print(Y[["index", "date", "buy", "sell", "expiry", "days", "touched", "pay_Rs", "P_L_Rs"]].round(0).to_string(index=False))
# stocks
S = pd.read_csv("stocks_daily.csv.gz", parse_dates=["Date"]); srows = []
for tk, g in S.groupby("Ticker"):
    df = g.set_index("Date")[["Open", "High", "Low", "Close"]].dropna().sort_index()
    if len(df) < 400: continue
    rv = np.log(df.Close).diff().rolling(20).std().shift(1) * math.sqrt(252)
    for t in signals(df, 10, 10):
        for lab, md, X, wk in PLANS:
            e = [x for x in EXP if (x - t["d0"]).days >= md][0]; S0 = t["S0"]; r = spread(df, t, e, lambda d: 1.1 * rv.loc[:d].iloc[-1], S0, S0 * 1.019, X)
            if r: srows.append(dict(plan=lab, ticker=tk, **{k: r[k] for k in ("touched", "touch_alive", "ret", "win")}))
Q = pd.DataFrame(srows); print("\n\nSTOCKS (48 stocks, strict setups, ATM / +1.9%, modelled) - results in % of premium paid:")
for lab, *_ in PLANS:
    Y = Q[Q.plan == lab]; print(f"  {lab:58s}: {len(Y)} trades | touched {int(Y.touched.sum())} ({100*Y.touched.mean():.0f}%) | win {100*Y.win.mean():.0f}% | avg {Y.ret.mean():+.1f}% | median {Y.ret.median():+.1f}%")
