"""TIME EXIT test: wide bull call spread (ATM / +1.9%), rule 'roll to first expiry with >= 5 days left', 4 indices, last 10 years. Exit at the cloud top as before, BUT if not touched within X trading days, sell the spread at that day's close (X = 5, 10, 15, 20, or none = original 60-day wait).
Note: a shorter hold can free up the index for a later signal that the original run skipped; those extra signals are not added (conservative, same trade dates as before). Modelled prices; assumed lots."""
import numpy as np, pandas as pd
src = open("expiry_filter_test.py").read().split("rows = []")[0]; exec(src)
def clip(n, t, X):
    if X is None or t["days"] <= X: return t
    df = DF[n]; i = df.index.get_loc(t["d0"]); k = i + X; u = dict(t); u.update(d1=df.index[k], S1=df.Close.iloc[k], res="TIME EXIT", days=X, move=(df.Close.iloc[k] / t["S0"] - 1) * 100); return u
rows = []
for n in DF:
    for flat, nm in ((1, "RELAXED"), (10, "STRICT")):
        for t in signals(DF[n], 10, flat):
            if t["d0"] < START: continue
            for X in (5, 10, 15, 20, None):
                r = wideN(n, clip(n, t, X), 5, "roll")
                if r: rows.append(dict(pattern=nm, X=X if X else 60, **r))
R = pd.DataFrame(rows); R.to_csv("time_exit_trades.csv", index=False)
for pat in ("RELAXED", "STRICT"):
    print(f"\n=== {pat} | roll N=5 | exit at cloud top OR after X trading days ===")
    for X in (5, 10, 15, 20, 60):
        Y = R[(R.pattern == pat) & (R.X == X)]; eq = Y.sort_values("signal").P_L_Rs.cumsum()
        per = " | ".join(f"{n[:9]} {len(g):2d}t Rs{g.P_L_Rs.sum():>7,.0f}" for n, g in Y.groupby("index"))
        print(f"  X={X:>2}: {len(Y)} trades | win {100*Y.profit.mean():3.0f}% | total Rs{Y.P_L_Rs.sum():>8,.0f} | worst Rs{Y.P_L_Rs.min():>8,.0f} | maxDD Rs{(eq-eq.cummax()).min():>8,.0f} | {per}")
S = R[(R.pattern == "STRICT") & (R.X == 10)].sort_values("signal"); print("\nSTRICT, 10-day time exit, trade sheet:"); print(S[["signal", "index", "buy", "sell", "expiry", "days", "touched", "pay_Rs", "P_L_Rs"]].to_string(index=False))
