"""EXPIRY FILTER test on the wide bull call spread (ATM / +1.9%), Nifty 50, Bank Nifty, Sensex, Midcap 50, last 10 years, no stop, exit at cloud top (else 60 days).
Rule N: only use an expiry with at least N calendar days left at entry. SKIP = if the nearest expiry has fewer than N days, do not trade. ROLL = use the first expiry that has at least N days.
Prices MODELLED; lots assumed (Nifty 65, Bank Nifty 30, Sensex 20, Midcap 120)."""
import numpy as np, pandas as pd
src = open("all_indices_wide_spread.py").read().split("for n in DF:\n    for flat, nm")[0]; exec(src)
def wideN(n, t, N, mode):
    lst = WEEKLY if n == "Nifty 50" else EXP; es = [x for x in lst if (x - t["d0"]).days >= 1]
    if mode == "skip":
        if (es[0] - t["d0"]).days < N: return None
        k = 1
    else: k = 1 + next(i for i, x in enumerate(es) if (x - t["d0"]).days >= N)
    return wide(n, t, k)
rows = []
for n in DF:
    for flat, nm in ((1, "RELAXED"), (10, "STRICT")):
        for t in signals(DF[n], 10, flat):
            if t["d0"] < START: continue
            for mode in ("skip", "roll"):
                for N in (1, 3, 5, 7, 10):
                    r = wideN(n, t, N, mode)
                    if r: rows.append(dict(pattern=nm, mode=mode, N=N, **r))
R = pd.DataFrame(rows); R.to_csv("expiry_filter_trades.csv", index=False)
for pat in ("RELAXED", "STRICT"):
    for mode in ("skip", "roll"):
        print(f"\n=== {pat} | {mode.upper()} if fewer than N days to expiry ===")
        print(f"{'N':>3} | " + " | ".join(f"{n[:11]:^34s}" for n in DF) + " | ALL 4 INDICES")
        for N in (1, 3, 5, 7, 10):
            cells = []; tot = []
            for n in DF:
                X = R[(R.pattern == pat) & (R["mode"] == mode) & (R.N == N) & (R["index"] == n)]; tot.append(X)
                cells.append(f"{len(X):2d} trades, win {100*X.profit.mean() if len(X) else 0:3.0f}%, Rs{X.P_L_Rs.sum():>8,.0f}")
            A = pd.concat(tot); print(f"{N:>3} | " + " | ".join(f"{c:^34s}" for c in cells) + f" | {len(A)} trades, win {100*A.profit.mean():.0f}%, Rs{A.P_L_Rs.sum():,.0f}, expired-before-touch {int(A.expired_first.sum())}")
