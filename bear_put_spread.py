"""BEAR PUT SPREAD on the GREEN-cloud mirror setup: a daily candle closes INSIDE a green cloud after the previous candle closed ABOVE it (price enters from the top). BUY the ATM put, SELL the put W% below (W = 1.9% and 1%). Expiry >= 10 days away (Nifty weekly, others monthly). Exit when the price TOUCHES the cloud BOTTOM (the target), else after 10 bars (and a 60-bar version). Indices: Nifty 50, Bank Nifty, Sensex, Midcap 50. STRICT = cloud bottom flat >= 10 days; RELAXED = any green cloud. 10 years (last 5 years also shown).
Modelled (Black-Scholes r 6.5%, Nifty IV = India VIX, others 1.1 x 20d realised vol); cost 2% of premiums; Rs per lot with assumed lots. Max loss = the debit paid; max win = width - debit."""
import numpy as np, pandas as pd, math
src = open("all_indices_wide_spread.py").read().split("for n in DF:\n    for flat, nm")[0]; exec(src)
exec(open("green_cloud_touch.py").read().split("F = {")[0].split('"""', 2)[2])
put = lambda S, K, T, v: call(S, K, T, v) - S + K * math.exp(-0.065 * T) if T > 1e-9 else max(K - S, 0.0)
def run(n, t, X, W):
    df = DF[n]; i = df.index.get_loc(t["d0"]); d0 = t["d0"]; S0 = df.Close.iloc[i]; k_end = min(len(df) - 1, i + t["days"]); d1, S1 = df.index[k_end], df.Close.iloc[k_end]
    if t["res"] == "TOUCHED":
        lvl = S0 * (1 + t["drop_pct"] / 100); row = df.iloc[k_end]; S1 = min(row.Open, lvl) if row.Open <= lvl else lvl
    if t["days"] > X: k = i + X; d1, S1 = df.index[k], df.Close.iloc[k]; touched = False
    else: touched = t["res"] == "TOUCHED"
    lst = WEEKLY if n == "Nifty 50" else EXP; e = [x for x in lst if (x - d0).days >= 10][0]; st = STEP[n]; iv0, iv1 = iv_of(n, d0), iv_of(n, d1)
    if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: return None
    Ka = round(S0 / st) * st; Ko = min(round(S0 * (1 - W / 100) / st) * st, Ka - st); T0 = (e - d0).days / 365 + .1 / 365; a0, o0 = put(S0, Ka, T0, iv0), put(S0, Ko, T0, iv0)
    if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; a1, o1 = put(S1, Ka, T1, iv1), put(S1, Ko, T1, iv1)
    else: Ec = df.Close.loc[:e].iloc[-1]; a1, o1 = max(Ka - Ec, 0.0), max(Ko - Ec, 0.0)
    deb = a0 - o0; cost = 0.02 * (a0 + o0)
    if deb <= 0: return None
    pl = (a1 - o1) - deb - cost; return dict(index=n, signal=d0, buy_put=Ka, sell_put=Ko, expiry=e, touched=touched, days=min(t["days"], X), move=100 * (S1 / S0 - 1), pay_Rs=(deb + cost) * LOT[n], max_win_Rs=((Ka - Ko) - deb - cost) * LOT[n], pl=pl * LOT[n], ret=100 * pl / (deb + cost), win=pl > 0)
rows = []
for n in DF:
    for flat, pat in ((10, "STRICT"), (1, "RELAXED")):
        for t in green_signals(DF[n], 10, flat):
            for X in (10, 60):
                for W in (1.9, 1.0):
                    r = run(n, t, X, W)
                    if r: rows.append(dict(pattern=pat, X=X, width=W, **r))
R = pd.DataFrame(rows); R.to_csv("bear_put_spread_trades.csv", index=False); END = DF["Nifty 50"].index[-1]; pd.set_option("display.width", 250)
for pat in ("STRICT", "RELAXED"):
    for W in (1.9, 1.0):
        print(f"\n===== {pat} green-cloud entry | BUY ATM put / SELL put {W}% below | expiry >= 10d =====")
        for X in (10, 60):
            print(f"  --- exit at the cloud bottom, else after {X} bars ---")
            for lab, sub in (("10 YEARS", R), ("LAST 5 YEARS", R[R.signal >= END - pd.DateOffset(years=5)])):
                Y = sub[(sub.pattern == pat) & (sub.X == X) & (sub.width == W)]
                if not len(Y): print(f"    {lab:13s}: no trades"); continue
                w = Y.win; print(f"    {lab:13s}: {len(Y):3d} trades | touched {int(Y.touched.sum()):3d} | WINS {int(w.sum()):3d} / LOSSES {int((~w).sum()):3d} ({100*w.mean():3.0f}%) | avg return {Y.ret.mean():+6.1f}% of premium | total Rs{Y.pl.sum():>9,.0f} per lot | avg win Rs{Y.pl[w].mean() if w.any() else 0:>6,.0f} / avg loss Rs{Y.pl[~w].mean() if (~w).any() else 0:>7,.0f} | best Rs{Y.pl.max():>7,.0f} worst Rs{Y.pl.min():>8,.0f}")
            for n in DF:
                Y = R[(R.pattern == pat) & (R.X == X) & (R.width == W) & (R["index"] == n)]
                if len(Y): print(f"       {n:16s}: {len(Y):2d} trades | wins {int(Y.win.sum()):2d} / losses {int((~Y.win).sum()):2d} | touched {int(Y.touched.sum()):2d} | total Rs{Y.pl.sum():>8,.0f} | avg move {Y.move.mean():+.2f}%")
Y = R[(R.pattern == "STRICT") & (R.X == 10) & (R.width == 1.9)].sort_values("signal"); print("\nSTRICT trade sheet (1.9% wide, 10-bar exit):"); print(Y[["index", "signal", "buy_put", "sell_put", "expiry", "touched", "days", "move", "pay_Rs", "pl"]].round(1).to_string(index=False))
