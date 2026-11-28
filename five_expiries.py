"""Same red-cloud signal study (relaxed: target = cloud top, stop = previous candle's low), but the ATM CALL is bought on each of the NEXT 5 EXPIRIES (1st = nearest ... 5th) instead of just the nearest.
All markets use MONTHLY expiries (last Thu, Tue from Sep-2025); Nifty 50 is also shown with WEEKLY expiries. Option modelled (Black-Scholes, r 6.5%, IV = India VIX for Nifty else 1.1 x 20-day realised vol, flat across expiries). Sold when the trade ends, or settles at expiry if that comes first. No costs."""
import numpy as np, pandas as pd, math
src = open("all_markets_signals.py").read().split('if __name__')[0].replace("signal=d0.date(),", "signal=d0.date(), exit=d1.date(),"); exec(src)
from intraday_straddle import exs as WEEKLY
WEEKLY = sorted(WEEKLY)
def kth(lst, d, k):
    out = [e for e in lst if (e - d).days >= 1]; return out[k - 1] if len(out) >= k else None
vixf = vix
def run5():
    rows = []
    for (grp, name), df in M.items():
        df = df.dropna(); df = df[~df.index.duplicated()]
        if len(df) < 400: continue
        ev = events(df, years=10, flat=1, red=True)
        if ev.empty: continue
        rv = np.log(df.Close).diff().rolling(20).std().shift(1) * math.sqrt(252); vx = vixf.reindex(df.index).ffill().shift(1)
        for _, t in ev.iterrows():
            d0 = pd.Timestamp(t["date"]); i0 = df.index.get_loc(d0); d1 = df.index[i0 + int(t.days)]; S0 = t.entry; S1 = S0 * (1 + t.ret / 100)
            iv0 = vx.loc[d0] if name == "Nifty 50" else rv.loc[d0] * 1.1; iv1 = vx.loc[d1] if name == "Nifty 50" else rv.loc[d1] * 1.1
            if not np.isfinite(iv0) or not np.isfinite(iv1) or iv0 <= 0: continue
            r = dict(group=grp, market=name, signal=d0, exit=d1, result=t.res, move=t.ret)
            for sched, lst in (("m", EXP),) + ((("w", WEEKLY),) if name == "Nifty 50" else ()):
                for k in range(1, 6):
                    e = kth(lst, d0, k)
                    if e is None: continue
                    p0 = call(S0, S0, (e - d0).days / 365 + .1 / 365, iv0)
                    p1 = call(S1, S0, max((e - d1).days, 0) / 365 + .5 / 365, iv1) if d1 <= e else call(df.Close.loc[:e].iloc[-1], S0, 0.0, iv1)
                    r[f"{sched}{k}"] = (p1 / p0 - 1) * 100; r[f"{sched}{k}_dte"] = (e - d0).days
            rows.append(r)
    return pd.DataFrame(rows)
T = run5(); T.to_csv("five_expiries_signals.csv", index=False)
def tab(S, pre, title):
    print(f"\n{title}: {len(S)} signals")
    print(f"{'expiry':>10s} {'avg DTE':>8s} {'wins':>6s} {'avg return':>11s} {'median':>8s} {'worst':>8s} {'best':>8s} {'Rs per Rs10k/trade, summed':>27s}")
    for k in range(1, 6):
        c = f"{pre}{k}"; x = S[c].dropna(); print(f"{'#'+str(k):>10s} {S[c+'_dte'].mean():8.0f} {100*(x>0).mean():5.0f}% {x.mean():10.1f}% {x.median():7.0f}% {x.min():7.0f}% {x.max():7.0f}% {x.sum()*100:27,.0f}")
tab(T[T.market == "Nifty 50"], "w", "NIFTY 50 - 5 next WEEKLY expiries"); tab(T[T.market == "Nifty 50"], "m", "NIFTY 50 - 5 next MONTHLY expiries")
for grp in ("Indian index", "Nifty stock", "Crypto", "Forex", "Commodity"): tab(T[T.group == grp], "m", f"{grp.upper()} - 5 next MONTHLY expiries")
tab(T, "m", "ALL MARKETS - 5 next MONTHLY expiries")
# Rs5 lakh option-style portfolio, last 5 years, by expiry choice
P = T[T.signal >= pd.Timestamp("2021-11-28")].sort_values("signal").reset_index(drop=True)
def sim(df, col, frac=.05, maxpos=10, cost=3.0, cap=5e5):
    cash = cap; op = []; peak = cap; dd = 0.0
    for _, r in df.iterrows():
        if pd.isna(r[col]): continue
        for p in sorted([p for p in op if p["exit"] <= r.signal], key=lambda p: p["exit"]):
            cash += p["amt"] * (1 + p["ret"] / 100); op.remove(p); eq = cash + sum(q["amt"] for q in op); peak = max(peak, eq); dd = min(dd, eq / peak - 1)
        if len(op) >= maxpos: continue
        eq = cash + sum(q["amt"] for q in op); amt = min(frac * eq, cash)
        if amt <= 0: continue
        cash -= amt; op.append(dict(amt=amt, ret=max(r[col] - cost, -100), exit=r.exit))
    for p in op: cash += p["amt"] * (1 + p["ret"] / 100)
    return cash, dd * 100
print("\nRs5,00,000 five years ago, ATM CALLS (5% of capital as premium per signal, max 10 open, 3% spread cost), by expiry chosen:")
print(f"{'scope':26s} " + " ".join(f"{'#'+str(k)+' expiry':>22s}" for k in range(1, 6)))
for nm, S in (("Indian stocks + indices", P[P.group.isin(["Indian index", "Nifty stock"])]), ("ALL 69 markets", P)):
    print(f"{nm:26s} " + " ".join(f"Rs{sim(S, f'm{k}')[0]:>9,.0f} dd{sim(S, f'm{k}')[1]:>4.0f}%".rjust(22) for k in range(1, 6)))
