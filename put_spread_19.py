"""STRICT FLAT-CLOUD setup, PUT SPREADS with a 1.9% gap between the strikes, last 10 years, Nifty 50, Bank Nifty, Sensex, Midcap 50 (+ 48 stocks).
 A) AS YOU WROTE: SELL the put 1.9% out of the money (1.9% BELOW) + BUY the at-the-money put  -> a BEAR put spread (debit; wins if price FALLS).
 B) BULL put spread, same strikes the other way: SELL the at-the-money put + BUY the put 1.9% below -> credit; wins if price stays up / rises.
Expiry: >= 10 days away (Nifty weekly, others monthly). Exit when the price touches the flat cloud top, else after 10 bars (short plan); also a PATIENT plan: monthly expiry >= 90 days, wait up to 60 bars.
Modelled (Black-Scholes, r 6.5%, Nifty vol = India VIX, others 1.1 x 20d realised vol); cost 2% of premiums. Win = P&L > 0. Rs per lot (assumed lots)."""
import numpy as np, pandas as pd, math
src = open("all_indices_wide_spread.py").read().split("for n in DF:\n    for flat, nm")[0]; exec(src)
put = lambda S, K, T, v: call(S, K, T, v) - S + K * math.exp(-0.065 * T) if T > 1e-9 else max(K - S, 0.0)
PLANS = [("SHORT plan (expiry>=10d, exit cloud top else day 10)", 10, 10, True), ("PATIENT plan (monthly expiry>=90d, wait 60 bars)", 90, 60, False)]
def trade(df, t, e, ivf, Ka, Ko, X):
    i = df.index.get_loc(t["d0"]); u = dict(t)
    if t["days"] > X: k = i + X; u.update(d1=df.index[k], S1=df.Close.iloc[k], res="TIME EXIT", days=X)
    d0, d1, S0, S1 = u["d0"], u["d1"], u["S0"], u["S1"]; iv0, iv1 = ivf(d0), ivf(d1)
    if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: return None
    T0 = (e - d0).days / 365 + .1 / 365; a0, o0 = put(S0, Ka, T0, iv0), put(S0, Ko, T0, iv0)
    if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; a1, o1 = put(S1, Ka, T1, iv1), put(S1, Ko, T1, iv1)
    else: Ec = df.Close.loc[:e].iloc[-1]; a1, o1 = max(Ka - Ec, 0.0), max(Ko - Ec, 0.0)
    cost = 0.02 * (a0 + o0); net0 = a0 - o0; net1 = a1 - o1; width = Ka - Ko
    if net0 <= 0 or width - net0 <= 0: return None
    plA = net1 - net0 - cost; plB = net0 - net1 - cost       # A: long ATM put / short OTM put (bear)   B: short ATM put / long OTM put (bull)
    return dict(touched=u["res"] == "TOUCHED", days=u["days"], plA=plA, plB=plB, riskA=net0, riskB=width - net0, move=100 * (S1 / S0 - 1))
rows = []
for n in DF:
    for t in signals(DF[n], 10, 10):
        if t["d0"] < START: continue
        st = STEP[n]; S0 = t["S0"]; Ka = round(S0 / st) * st; Ko = min(round(S0 * (1 - 0.019) / st) * st, Ka - st)
        for lab, md, X, wk in PLANS:
            lst = WEEKLY if (wk and n == "Nifty 50") else EXP; e = [x for x in lst if (x - t["d0"]).days >= md][0]; r = trade(DF[n], t, e, lambda d, n=n: iv_of(n, d), Ka, Ko, X)
            if r: rows.append(dict(plan=lab, index=n, signal=t["d0"].date(), atm_put=Ka, otm_put=Ko, expiry=e.date(), touched=r["touched"], days=r["days"], move=r["move"], A_Rs=r["plA"] * LOT[n], B_Rs=r["plB"] * LOT[n], A_ret=100 * r["plA"] / r["riskA"], B_ret=100 * r["plB"] / r["riskB"]))
R = pd.DataFrame(rows); R.to_csv("put_spread_19_trades.csv", index=False); pd.set_option("display.width", 250)
print("STRICT flat-cloud setup, 10 years, 4 indices (22 trades each plan)\n")
for lab, *_ in PLANS:
    Y = R[R.plan == lab]; print(f"== {lab} ==  (price touched the cloud top {int(Y.touched.sum())} of {len(Y)}; avg price move {Y.move.mean():+.2f}%)")
    for k, nm in (("A", "A) SELL 1.9% OTM put + BUY ATM put (BEAR put spread, as you wrote it)"), ("B", "B) SELL ATM put + BUY 1.9% OTM put (BULL put spread)")):
        w = Y[f"{k}_Rs"] > 0; print(f"  {nm}\n     WINS {int(w.sum())} | LOSSES {int((~w).sum())} | win rate {100*w.mean():.0f}% | avg return on risk {Y[f'{k}_ret'].mean():+.1f}% | total Rs{Y[f'{k}_Rs'].sum():,.0f} per lot | avg win Rs{Y[f'{k}_Rs'][w].mean() if w.any() else 0:,.0f} / avg loss Rs{Y[f'{k}_Rs'][~w].mean() if (~w).any() else 0:,.0f} | worst Rs{Y[f'{k}_Rs'].min():,.0f}")
        print("     by index: " + " | ".join(f"{n[:10]} {int((Y[Y['index']==n][f'{k}_Rs']>0).sum())}W/{int((Y[Y['index']==n][f'{k}_Rs']<=0).sum())}L Rs{Y[Y['index']==n][f'{k}_Rs'].sum():,.0f}" for n in DF))
Y = R[R.plan == PLANS[0][0]].sort_values("signal"); print("\nSHORT plan, trade sheet (B = bull put spread):"); print(Y[["index", "signal", "atm_put", "otm_put", "expiry", "touched", "days", "move", "A_Rs", "B_Rs"]].round(1).to_string(index=False))
S = pd.read_csv("stocks_daily.csv.gz", parse_dates=["Date"]); srows = []
for tk, g in S.groupby("Ticker"):
    df = g.set_index("Date")[["Open", "High", "Low", "Close"]].dropna().sort_index()
    if len(df) < 400: continue
    rv = np.log(df.Close).diff().rolling(20).std().shift(1) * math.sqrt(252)
    for t in signals(df, 10, 10):
        for lab, md, X, wk in PLANS:
            e = [x for x in EXP if (x - t["d0"]).days >= md][0]; S0 = t["S0"]; r = trade(df, t, e, lambda d: 1.1 * rv.loc[:d].iloc[-1], S0, S0 * 0.981, X)
            if r: srows.append(dict(plan=lab, A=100 * r["plA"] / r["riskA"], B=100 * r["plB"] / r["riskB"]))
Q = pd.DataFrame(srows); print("\nSTOCKS (48 stocks, 263 strict setups):")
for lab, *_ in PLANS:
    Y = Q[Q.plan == lab]; print(f"  {lab}: A bear: wins {int((Y.A>0).sum())} / losses {int((Y.A<=0).sum())} ({100*(Y.A>0).mean():.0f}%, avg {Y.A.mean():+.1f}%) | B bull: wins {int((Y.B>0).sum())} / losses {int((Y.B<=0).sum())} ({100*(Y.B>0).mean():.0f}%, avg {Y.B.mean():+.1f}%)")
