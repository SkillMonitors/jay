"""10-YEAR RESULT of the two best structures on the breakout pattern, NIFTY 50 (and the other two indices in brief). Pattern: DAILY candle closes inside a RED cloud after closing below it (relaxed signal); ENTER at that close; NO STOP; EXIT when the price TOUCHES the cloud top (else after 60 days).
 A) WIDE BULL CALL SPREAD: buy the ATM call, sell the call ~400 points above (1.9% of the price).   B) BULL CALL SPREAD: buy the ATM call, sell the call ~200 points above (0.95%).   Nearest WEEKLY expiry (monthly before 2019); Rs per Nifty lot of 65.
Prices MODELLED (Black-Scholes, r 6.5%, India VIX). Cost = 2% of the gross premium of the two legs. If the expiry passes before the touch, the spread settles at expiry."""
import numpy as np, pandas as pd, math
src = open("strategies_compare.py").read().split("STRUCT = [")[0]; exec(src)
OFFS = {"A wide (ATM / +400)": 2 * OFF, "B bull call spread (ATM / +200)": OFF}
def spread(n, t, off, lst):
    d0, d1, S0, S1 = t["d0"], t["d1"], t["S0"], t["S1"]; st = STEP[n]; K0 = round(S0 / st) * st; K1 = round(S0 * (1 + off) / st) * st; e = [x for x in lst if (x - d0).days >= 1][0]
    iv0, iv1 = iv_of(n, d0), iv_of(n, d1)
    if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: return None
    T0 = (e - d0).days / 365 + .1 / 365; a0, b0 = call(S0, K0, T0, iv0), call(S0, K1, T0, iv0)
    if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; a1, b1 = call(S1, K0, T1, iv1), call(S1, K1, T1, iv1)
    else: Ec = DF[n].Close.loc[:e].iloc[-1]; a1, b1 = max(Ec - K0, 0.0), max(Ec - K1, 0.0)
    debit = a0 - b0; exitv = a1 - b1; cost = 0.02 * (a0 + b0); pl = exitv - debit - cost
    return dict(K0=K0, K1=K1, expiry=e.date(), debit=debit, exitv=exitv, pl_pts=pl, pl=pl * LOT[n], ret=pl / debit * 100, entry_Rs=debit * LOT[n], exit_Rs=exitv * LOT[n], max_profit_Rs=((K1 - K0) - debit) * LOT[n], expired_first=bool(d1 > e))
END = DF["Nifty 50"].index[-1]; allrows = []
for n, df in DF.items():
    lst = WEEKLY if n == "Nifty 50" else EXP
    for t in signals(df, 10, 1):
        for nm, off in OFFS.items():
            r = spread(n, t, off, lst)
            if r: allrows.append(dict(index=n, strategy=nm, signal=t["d0"], days=t["days"], result=t["res"], spot=round(t["S0"]), nifty_move=t["move"], **r))
R = pd.DataFrame(allrows); R.to_csv("spreads_nifty_10y_trades.csv", index=False)
pd.set_option("display.width", 250)
for nm in OFFS:
    N = R[(R["index"] == "Nifty 50") & (R.strategy == nm)].copy(); N["date"] = N.signal.dt.strftime("%d-%b-%y"); eq = N.pl.cumsum(); dd = (eq - eq.cummax()).min()
    print(f"\n================ {nm} - NIFTY 50, last 10 years: {len(N)} trades (1 lot of 65 each) ================")
    print(N[["date", "spot", "K0", "K1", "expiry", "days", "result", "entry_Rs", "exit_Rs", "pl", "ret"]].rename(columns={"K0": "buy", "K1": "sell", "entry_Rs": "pay_Rs", "exit_Rs": "get_Rs", "pl": "P&L_Rs", "ret": "ret_%"}).round(0).to_string(index=False))
    w = N.pl > 0
    print(f"  WINS {int(w.sum())} / LOSSES {int((~w).sum())} ({100*w.mean():.0f}% wins) | touched the cloud top {int((N.result=='TOUCHED').sum())} of {len(N)} | expiry came before the touch {int(N.expired_first.sum())} times")
    print(f"  total P&L Rs{N.pl.sum():,.0f} per lot | avg per trade Rs{N.pl.mean():,.0f} | avg win Rs{N.pl[w].mean():,.0f} / avg loss Rs{N.pl[~w].mean():,.0f} | best Rs{N.pl.max():,.0f} worst Rs{N.pl.min():,.0f} | avg money at risk Rs{N.entry_Rs.mean():,.0f} (max possible profit avg Rs{N.max_profit_Rs.mean():,.0f}) | avg return on risk {N.ret.mean():+.1f}% (median {N.ret.median():+.0f}%) | worst fall from a peak Rs{dd:,.0f}")
    by = N.assign(yr=N.signal.dt.year).groupby("yr").agg(trades=("pl", "size"), wins=("pl", lambda x: int((x > 0).sum())), P_L_Rs=("pl", "sum")).round(0); print("  by year:", by.P_L_Rs.astype(int).to_dict())
    last5 = N[N.signal >= END - pd.DateOffset(years=5)]; print(f"  last 5 years only: {len(last5)} trades | wins {int((last5.pl>0).sum())} | total Rs{last5.pl.sum():,.0f}")
print("\n=========== SAME TWO STRATEGIES ON THE OTHER INDICES (10 years, nearest expiry, Rs per each index's lot) ===========")
for nm in OFFS:
    for n in ("Bank Nifty", "Sensex"):
        X = R[(R["index"] == n) & (R.strategy == nm)]; print(f"  {nm:34s} {n:10s}: {len(X):2d} trades | wins {100*(X.pl>0).mean():3.0f}% | avg return {X.ret.mean():+6.1f}% | total Rs{X.pl.sum():>9,.0f}")
