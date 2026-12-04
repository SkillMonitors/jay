"""WIDE BULL CALL SPREAD (buy ATM call, sell call 1.9% above) on NIFTY 50, BANK NIFTY, SENSEX and NIFTY MIDCAP 50 (proxy for Midcap Select; its options only exist since 2022). Last 10 years, no stop.
Pattern: DAILY candle closes inside a RED cloud after closing below it; exit when price TOUCHES the cloud top (else 60 days). RELAXED = any red cloud; STRICT = cloud top flat >= 10 days.
Nearest expiry (#1) and next (#2): weekly for Nifty (monthly before 2019), monthly for the others. Prices MODELLED (Black-Scholes r 6.5%; Nifty IV = India VIX, others 1.1 x 20d realised vol); cost 2% of premium.
Lots (ASSUMED, please check): Nifty 65, Bank Nifty 30, Sensex 20, Midcap 120."""
import numpy as np, pandas as pd, math
src = open("spreads_nifty_10y.py").read().split("END = DF")[0]; exec(src)
DF["Nifty Midcap 50"] = rd("mk_midcap50.csv"); RV["Nifty Midcap 50"] = np.log(DF["Nifty Midcap 50"].Close).diff().rolling(20).std().shift(1) * math.sqrt(252)
STEP["Nifty Midcap 50"] = 25; LOT["Nifty Midcap 50"] = 120
END = DF["Nifty 50"].index[-1]; START = END - pd.DateOffset(years=10); rows = []
def wide(n, t, k):
    d0, d1, S0, S1 = t["d0"], t["d1"], t["S0"], t["S1"]; lst = WEEKLY if n == "Nifty 50" else EXP; es = [x for x in lst if (x - d0).days >= 1]; e = es[k - 1]; st = STEP[n]
    K0 = round(S0 / st) * st; K1 = round(S0 * (1 + 2 * OFF) / st) * st; iv0, iv1 = iv_of(n, d0), iv_of(n, d1)
    if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: return None
    T0 = (e - d0).days / 365 + .1 / 365; a0, b0 = call(S0, K0, T0, iv0), call(S0, K1, T0, iv0)
    if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; a1, b1 = call(S1, K0, T1, iv1), call(S1, K1, T1, iv1)
    else: Ec = DF[n].Close.loc[:e].iloc[-1]; a1, b1 = max(Ec - K0, 0.0), max(Ec - K1, 0.0)
    deb = a0 - b0; pl = ((a1 - b1) - deb - 0.02 * (a0 + b0)) * LOT[n]; tc = t["res"] == "TOUCHED"
    return dict(index=n, signal=d0.date(), spot=round(S0), buy=K0, sell=K1, expiry=e.date(), days=t["days"], touched=tc, touch_alive=bool(tc and d1 <= e), expired_first=bool(d1 > e), pay_Rs=round(deb * LOT[n]), P_L_Rs=round(pl), profit=pl > 0)
for n in DF:
    for flat, nm in ((1, "RELAXED"), (10, "STRICT")):
        for t in signals(DF[n], 10, flat):
            if t["d0"] < START: continue
            for k in (1, 2):
                r = wide(n, t, k)
                if r: rows.append(dict(pattern=nm, expiry_no=k, **r))
R = pd.DataFrame(rows); R.to_csv("all_indices_wide_spread_trades.csv", index=False); pd.set_option("display.width", 250)
print("index, pattern, expiry -> breakouts | price touched cloud top | touched while spread alive (profit) | touched after expiry (profit) | never touched | profit overall | total Rs/lot")
for pat in ("RELAXED", "STRICT"):
    for k in (1, 2):
        print(f"\n=== {pat} | expiry #{k} ===")
        for n in DF:
            X = R[(R.pattern == pat) & (R.expiry_no == k) & (R["index"] == n)]
            if not len(X): print(f"  {n:16s}: no trades"); continue
            a = X[X.touch_alive]; b = X[X.touched & X.expired_first]; c = X[~X.touched]
            print(f"  {n:16s}: {len(X):2d} | touched {int(X.touched.sum()):2d} ({100*X.touched.mean():3.0f}%) | alive {len(a):2d} (profit {int(a.profit.sum())}, Rs{a.P_L_Rs.sum():>8,.0f}) | after expiry {len(b):2d} (profit {int(b.profit.sum())}, Rs{b.P_L_Rs.sum():>8,.0f}) | never {len(c):2d} (Rs{c.P_L_Rs.sum():>8,.0f}) | profit {int(X.profit.sum()):2d}/{len(X)} ({100*X.profit.mean():3.0f}%) | total Rs{X.P_L_Rs.sum():>8,.0f}")
print("\n\n##### STRICT flat-top trade sheets, nearest expiry #####")
for n in DF:
    X = R[(R.pattern == "STRICT") & (R.expiry_no == 1) & (R["index"] == n)]; print(f"\n--- {n}: {len(X)} trades ---")
    if len(X): print(X[["signal", "spot", "buy", "sell", "expiry", "days", "touched", "touch_alive", "pay_Rs", "P_L_Rs"]].to_string(index=False))
