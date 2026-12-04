"""WIDE BULL CALL SPREAD (buy ATM call, sell call ~400 points above = 1.9%), NIFTY 50, last 10 years, no stop. For each breakout (daily candle closes inside a RED cloud after being below it): did the price TOUCH the cloud top (target), WHEN relative to the spread's expiry, and did the spread MAKE A PROFIT.
Both pattern versions: RELAXED (target = cloud top) and STRICT (cloud top is FLAT for >= 10 days). Expiry choices: nearest weekly (#1) and the next weekly (#2). Prices MODELLED (Black-Scholes, r 6.5%, India VIX); cost 2% of the legs' premium; Rs per Nifty lot of 65."""
import numpy as np, pandas as pd
src = open("spreads_nifty_10y.py").read().split("END = DF")[0]; exec(src)
def wide(t, k):
    d0, d1, S0, S1 = t["d0"], t["d1"], t["S0"], t["S1"]; n = "Nifty 50"; es = [x for x in WEEKLY if (x - d0).days >= 1]; e = es[k - 1]; st = STEP[n]; K0 = round(S0 / st) * st; K1 = round(S0 * (1 + 2 * OFF) / st) * st
    iv0, iv1 = iv_of(n, d0), iv_of(n, d1)
    if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: return None
    T0 = (e - d0).days / 365 + .1 / 365; a0, b0 = call(S0, K0, T0, iv0), call(S0, K1, T0, iv0)
    if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; a1, b1 = call(S1, K0, T1, iv1), call(S1, K1, T1, iv1)
    else: Ec = DF[n].Close.loc[:e].iloc[-1]; a1, b1 = max(Ec - K0, 0.0), max(Ec - K1, 0.0)
    pl = ((a1 - b1) - (a0 - b0) - 0.02 * (a0 + b0)) * LOT[n]; touched = t["res"] == "TOUCHED"
    return dict(signal=d0.date(), touched=touched, touch_before_expiry=bool(touched and d1 <= e), expired_before_touch=bool(d1 > e), pl=pl, profit=pl > 0, days=t["days"], expiry=e.date())
def report(sig, name):
    print(f"\n######## {name}: {len(sig)} Nifty breakouts in 10 years ########")
    for k, lab in ((1, "NEAREST weekly expiry (#1)"), (2, "NEXT weekly expiry (#2)")):
        R = pd.DataFrame([r for r in (wide(t, k) for t in sig) if r]); n = len(R)
        a = R[R.touch_before_expiry]; b = R[R.touched & R.expired_before_touch]; c = R[~R.touched]
        print(f"  {lab}: {n} trades")
        print(f"     price TOUCHED the cloud top at all                      : {int(R.touched.sum()):2d} of {n} ({100*R.touched.mean():.0f}%)")
        print(f"       - touched while the spread was still alive             : {len(a):2d} -> made a PROFIT {int(a.profit.sum())} times ({100*a.profit.mean() if len(a) else 0:.0f}%), avg Rs{a.pl.mean() if len(a) else 0:,.0f}, total Rs{a.pl.sum():,.0f}")
        print(f"       - touched AFTER the spread had already expired         : {len(b):2d} -> profit {int(b.profit.sum())} times, total Rs{b.pl.sum():,.0f}")
        print(f"     never touched in 60 days                                 : {len(c):2d} -> profit {int(c.profit.sum())} times, total Rs{c.pl.sum():,.0f}")
        print(f"     OVERALL: spread made a profit {int(R.profit.sum())} of {n} times ({100*R.profit.mean():.0f}%) | total Rs{R.pl.sum():,.0f} per lot | avg per trade Rs{R.pl.mean():,.0f} | best Rs{R.pl.max():,.0f} worst Rs{R.pl.min():,.0f}")
    return R
sig_relaxed = signals(DF["Nifty 50"], 10, 1); sig_strict = signals(DF["Nifty 50"], 10, 10)
report(sig_relaxed, "RELAXED pattern (red cloud, target = cloud top)"); R = report(sig_strict, "STRICT pattern (FLAT cloud top, >= 10 days flat)")
print("\nSTRICT flat-top trades, nearest expiry:"); S = pd.DataFrame([r for r in (wide(t, 1) for t in sig_strict) if r]); print(S[["signal", "expiry", "days", "touched", "touch_before_expiry", "pl"]].round(0).to_string(index=False))
