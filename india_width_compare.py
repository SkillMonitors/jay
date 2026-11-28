"""BULL CALL SPREAD on the Indian indices (Nifty 50, Bank Nifty, Sensex, Nifty Midcap 50 proxy), last 10 years. Entry: daily candle closes inside a RED cloud after closing below it (STRICT = flat top >= 10 days; RELAXED = any). BUY the ATM call, SELL the call 0.5% or 1% above. Expiry >= 10 calendar days away (Nifty weekly, others monthly). Exit at the cloud top, else after 10 bars (60-bar version also).
Prices MODELLED (Black-Scholes, r 6.5%, Nifty IV = India VIX, others 1.1 x 20d realised vol); cost 2% of premiums. Rs per lot with ASSUMED lots (Nifty 65, Bank Nifty 30, Sensex 20, Midcap 120). Returns = % of amount paid (max loss)."""
import numpy as np, pandas as pd, math
src = open("all_indices_wide_spread.py").read().split("for n in DF:\n    for flat, nm")[0]; exec(src)
rows = []
for n in DF:
    lst = WEEKLY if n == "Nifty 50" else EXP; st = STEP[n]
    for flat, pat in ((10, "STRICT"), (1, "RELAXED")):
        for t in signals(DF[n], 10, flat):
            if t["d0"] < START: continue
            e = [x for x in lst if (x - t["d0"]).days >= 10][0]; i = DF[n].index.get_loc(t["d0"])
            for X in (10,):
                u = dict(t)
                if t["days"] > X: k = i + X; u.update(d1=DF[n].index[k], S1=DF[n].Close.iloc[k], res="TIME EXIT", days=X)
                S0, S1, d0, d1 = u["S0"], u["S1"], u["d0"], u["d1"]; iv0, iv1 = iv_of(n, d0), iv_of(n, d1)
                if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: continue
                for w in (0.5, 1.0, 1.5, 1.9, 2.5):
                    K0 = round(S0 / st) * st; K1 = max(round(S0 * (1 + w / 100) / st) * st, K0 + st); T0 = (e - d0).days / 365 + .1 / 365; a0, b0 = call(S0, K0, T0, iv0), call(S0, K1, T0, iv0)
                    if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; a1, b1 = call(S1, K0, T1, iv1), call(S1, K1, T1, iv1)
                    else: Ec = DF[n].Close.loc[:e].iloc[-1]; a1, b1 = max(Ec - K0, 0.0), max(Ec - K1, 0.0)
                    deb = a0 - b0; pl = (a1 - b1) - deb - 0.02 * (a0 + b0)
                    if deb <= 0: continue
                    rows.append(dict(index=n, pattern=pat, X=X, width=w, signal=d0.date(), spot=round(S0), buy=K0, sell=K1, expiry=e.date(), days=u["days"], touched=u["res"] == "TOUCHED", touch_alive=bool(u["res"] == "TOUCHED" and d1 <= e), pay_Rs=round(deb * LOT[n]), P_L_Rs=round(pl * LOT[n]), ret=100 * pl / deb, win=pl > 0))
R = pd.DataFrame(rows); R.to_csv("india_width_compare_trades.csv", index=False); pd.set_option("display.width", 250)
print("WIDTH COMPARISON, buy ATM call / sell call w% above, expiry >= 10 days, exit at cloud top else day 10, 10 years")
for pat in ("STRICT", "RELAXED"):
    print(f"\n===== {pat} =====")
    print(f"{'width':>6} | {'trades':>6} {'win%':>5} {'avg ret%':>9} {'median%':>8} {'total Rs':>9} {'avg Rs':>7} {'avg paid':>8} {'worst Rs':>9} {'maxDD Rs':>9} | per index total Rs (Nifty / BankNifty / Sensex / Midcap)")
    for w in (0.5, 1.0, 1.5, 1.9, 2.5):
        Y = R[(R.pattern == pat) & (R.width == w)].sort_values("signal"); eq = Y.P_L_Rs.cumsum(); per = " / ".join(f"{Y[Y['index']==n].P_L_Rs.sum():>7,.0f}" for n in DF)
        print(f"{w:>5}% | {len(Y):6d} {100*Y.win.mean():4.0f}% {Y.ret.mean():+8.1f}% {Y.ret.median():+7.1f}% {Y.P_L_Rs.sum():>9,.0f} {Y.P_L_Rs.mean():>7,.0f} {Y.pay_Rs.mean():>8,.0f} {Y.P_L_Rs.min():>9,.0f} {(eq-eq.cummax()).min():>9,.0f} | {per}")
print("\nSplit in halves (STRICT):")
Z = R[R.pattern == "STRICT"]; mid = Z.signal.astype(str).sort_values().iloc[len(Z) // 10 // 2 * 5] if False else pd.Timestamp("2022-06-01").date()
for w in (1.0, 1.9):
    Y = Z[Z.width == w]; a = Y[Y.signal < mid]; b = Y[Y.signal >= mid]
    print(f"  {w}%: before Jun-2022: {len(a)} trades win {100*a.win.mean():.0f}% Rs{a.P_L_Rs.sum():,.0f} | after: {len(b)} trades win {100*b.win.mean():.0f}% Rs{b.P_L_Rs.sum():,.0f}")
