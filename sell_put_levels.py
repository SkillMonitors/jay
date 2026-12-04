"""SELL a PUT 1% / 1.5% / 2% / 3% / 5% BELOW the price whenever the STRICT flat-cloud setup appears (naked short put, cash-secured/margin needed). Last 10 years: Nifty 50, Bank Nifty, Sensex, Midcap 50, and the 48 stocks. Expiry >= 10 days away (Nifty weekly, others monthly).
Counted: how many times the price TOUCHED the 5%-below strike before expiry (low <= strike), how many times it CLOSED below the strike at expiry (put expires in the money = loss), and the modelled P&L: (a) hold to expiry, (b) buy back at the usual exit (cloud top touch, else day 10).
Black-Scholes put, r 6.5%, Nifty vol = India VIX, others 1.1 x 20d realised vol; cost 2% of premium. Rs per lot with assumed lots (Nifty 65, Bank Nifty 30, Sensex 20, Midcap 120)."""
import numpy as np, pandas as pd, math
src = open("all_indices_wide_spread.py").read().split("for n in DF:\n    for flat, nm")[0]; exec(src)
put = lambda S, K, T, v: call(S, K, T, v) - S + K * math.exp(-0.065 * T)
def one(name, df, t, e, ivf, lot, st, pct):
    i = df.index.get_loc(t["d0"]); S0, d0 = t["S0"], t["d0"]; K = round(S0 * (1 - pct / 100) / st) * st if st else S0 * (1 - pct / 100); iv0 = ivf(d0)
    if not np.isfinite(iv0) or iv0 <= 0: return None
    T0 = (e - d0).days / 365 + .1 / 365; p0 = put(S0, K, T0, iv0); k10 = min(len(df) - 1, i + 10); u = dict(t)
    if t["days"] > 10: u.update(d1=df.index[k10], S1=df.Close.iloc[k10], res="TIME EXIT", days=10)
    d1, S1 = u["d1"], u["S1"]; iv1 = ivf(d1)
    if not np.isfinite(iv1): return None
    # path to expiry
    seg = df.loc[d0:e]; low = seg.Low.iloc[1:].min() if len(seg) > 1 else S0; Ee = df.Close.loc[:e].iloc[-1] if e <= df.index[-1] else np.nan
    if np.isnan(Ee): return None
    touched = low <= K; itm_exp = Ee < K
    plA = p0 - max(K - Ee, 0) - 0.02 * p0
    p1 = put(S1, K, max((e - d1).days, 0) / 365 + .5 / 365, iv1) if d1 <= e else max(K - Ee, 0); plB = p0 - p1 - 0.02 * p0
    return dict(market=name, signal=d0.date(), spot=S0, strike=K, expiry=e.date(), premium=p0, prem_pct=100 * p0 / S0, touched_strike=touched, itm_at_expiry=itm_exp, plA=plA * (lot or 1), plB=plB * (lot or 1), plA_pct=100 * plA / S0, plB_pct=100 * plB / S0, maxdrop_pct=100 * (low / S0 - 1))
rows = []
for pct in (1.0, 1.5, 2.0, 3.0, 5.0):
    for n in DF:
        lst = WEEKLY if n == "Nifty 50" else EXP
        for t in signals(DF[n], 10, 10):
            if t["d0"] < START: continue
            e = [x for x in lst if (x - t["d0"]).days >= 10][0]; r = one(n, DF[n], t, e, lambda d, n=n: iv_of(n, d), LOT[n], STEP[n], pct)
            if r: r['pct'] = pct; rows.append(r)
    S = pd.read_csv("stocks_daily.csv.gz", parse_dates=["Date"])
    for tk, g in S.groupby("Ticker"):
        df = g.set_index("Date")[["Open", "High", "Low", "Close"]].dropna().sort_index()
        if len(df) < 400: continue
        rv = np.log(df.Close).diff().rolling(20).std().shift(1) * math.sqrt(252)
        for t in signals(df, 10, 10):
            e = [x for x in EXP if (x - t["d0"]).days >= 10][0]; r = one("STOCKS", df, t, e, lambda d: 1.1 * rv.loc[:d].iloc[-1], None, None, pct)
            if r: r['ticker'] = tk; r['pct'] = pct; rows.append(r)

R = pd.DataFrame(rows); R.to_csv("sell_put_levels_trades.csv", index=False); pd.set_option("display.width", 250)
print("SELL A NAKED PUT x% BELOW at the strict flat-cloud setup, 10 years (Rs per lot; hold to expiry = (a), buy back at the usual exit = (b))\n")
for lab, mk in (("4 INDICES (22 setups)", R.market != "STOCKS"), ("STOCKS (261 setups, % of stock price)", R.market == "STOCKS")):
    print("==", lab, "==")
    for pct in (1.0, 1.5, 2.0, 3.0, 5.0):
        Y = R[mk & (R.pct == pct)]; a, b = ("plA", "plB") if lab.startswith("4") else ("plA_pct", "plB_pct"); u = "Rs" if lab.startswith("4") else "%"
        print(f"  {pct:>3}% below: premium avg {Y.prem_pct.mean():.2f}% | price TOUCHED strike {int(Y.touched_strike.sum()):3d}/{len(Y)} ({100*Y.touched_strike.mean():2.0f}%) | ENDED IN THE MONEY {int(Y.itm_at_expiry.sum()):3d} ({100*Y.itm_at_expiry.mean():2.0f}%) | (a) WINS {int((Y[a]>0).sum()):3d} LOSSES {int((Y[a]<=0).sum()):3d} total {Y[a].sum():>9,.1f}{u} avg win {Y[a][Y[a]>0].mean():>7,.1f} avg loss {Y[a][Y[a]<=0].mean() if (Y[a]<=0).any() else 0:>8,.1f} worst {Y[a].min():>8,.1f} | (b) WINS {int((Y[b]>0).sum()):3d} LOSSES {int((Y[b]<=0).sum()):3d} total {Y[b].sum():>9,.1f}{u}")
print("\nBY INDEX, hold to expiry (wins/losses, total Rs per lot):")
for pct in (1.0, 1.5, 2.0, 3.0, 5.0):
    print(f"  {pct:>3}%: " + " | ".join(f"{m[:10]} {int((R[(R.market==m)&(R.pct==pct)].plA>0).sum())}W/{int((R[(R.market==m)&(R.pct==pct)].plA<=0).sum())}L Rs{R[(R.market==m)&(R.pct==pct)].plA.sum():,.0f}" for m in DF))
print("\nWORST INDEX TRADES (hold to expiry):"); I = R[(R.market != "STOCKS")]; print(I.sort_values("plA").head(8)[["market", "signal", "pct", "strike", "expiry", "premium", "maxdrop_pct", "plA", "plB"]].round(1).to_string(index=False))
