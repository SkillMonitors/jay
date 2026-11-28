"""SELL the AT-THE-MONEY PUT at the strict flat-cloud setup (entry = the signal day's close), with
 STOP = the HIGH of the previous 5-minute candle of the put (set at entry = last 5-min candle of the signal day; if the put trades above it, buy back), and
 PROFIT BOOKING = buy the put back when its price falls to 10%, 5% or 2.5% of the premium sold  (e.g. sold at 200 -> buy back at 20, 10 or 5).
Otherwise hold to expiry (put settles at intrinsic). Expiry: first with >= 10 calendar days left (Nifty weekly, others monthly). Nifty 50, Bank Nifty, Sensex, Midcap 50, last 10 years, STRICT flat-cloud setups (22) [RELAXED (58) also shown].
Real 5-minute history does not exist for 10 years, so each real DAILY candle is filled with a random 1-minute Brownian-bridge path anchored at its real open/close and clipped to the real high/low, aggregated to 5-minute candles (75 per day); 20 random draws, averaged. Put prices MODELLED (Black-Scholes, r 6.5%, vol held at the entry value: Nifty India VIX, others 1.1 x 20d realised vol; real puts also rise when volatility jumps in a fall, which this ignores). Cost 2% of premium. A stop that is gapped through fills at the bar's OPEN price (worse than the stop). Rs per lot (assumed lots Nifty 65, Bank Nifty 30, Sensex 20, Midcap 120)."""
import numpy as np, pandas as pd, math
src = open("all_indices_wide_spread.py").read().split("for n in DF:\n    for flat, nm")[0]; exec(src)
rng = np.random.default_rng(11); M = 375
put = lambda S, K, T, v: call(S, K, max(T, 0), v) - S + K * math.exp(-0.065 * max(T, 0)) if T > 1e-9 else max(K - S, 0.0)
def day_path(o, h, l, c):
    lo, lc = math.log(o), math.log(c); sig = max(math.log(h / l), 1e-9) / math.sqrt(4 * math.log(2)); z = rng.standard_normal(M); W = np.cumsum(z) * sig / math.sqrt(M); t = np.arange(1, M + 1) / M
    p = np.exp(np.r_[lo, lo + (lc - lo) * t + (W - t * W[-1])]); p = np.clip(p, l, h); p[0] = o; p[-1] = c; return p       # 376 points, minute 0..375
def bars5(p):
    out = []
    for j in range(0, M, 5): seg = p[j: j + 6]; out.append((seg[0], seg.max(), seg.min(), seg[-1], (j + 5) / M))
    return out                                                                                                          # open, high, low, close, fraction of day elapsed at bar END
def simulate(n, t, e, iv, K, S0, d0, stops, targets):
    df = DF[n]; i = df.index.get_loc(t["d0"]); days = df.loc[d0:e].iloc[0:]; lot = LOT[n]
    # last 5-min candle of the signal day: put high there = put at the candle's spot LOW
    p0 = day_path(*df.iloc[i][["Open", "High", "Low", "Close"]]); lastbar = bars5(p0)[-1]; T0 = ((e - d0).days) / 365 + .1 / 365; prem = put(S0, K, T0, iv); stop_fixed = put(lastbar[2], K, T0, iv)
    stop_fixed = max(stop_fixed, prem)
    paths = []
    for k in range(i + 1, len(df)):
        d = df.index[k]
        if d > e: break
        paths.append((d, bars5(day_path(*df.iloc[k][["Open", "High", "Low", "Close"]]))))
    PH, PL, PO = [], [], []
    for d, bars in paths:
        for (o, h, l, c, fr) in bars:
            Tb = ((e - d).days + (1 - fr)) / 365 + (0.1 / 365 if d < e else 0); PH.append(put(l, K, Tb, iv)); PL.append(put(h, K, Tb, iv)); PO.append(put(o, K, Tb, iv))
    PH, PL, PO = np.array(PH), np.array(PL), np.array(PO); res = {}; Ee = df.Close.loc[:e].iloc[-1]
    for sname, sval in stops.items():
        stop = stop_fixed if sval == "fixed" else (prem * sval if sval else None)
        for tn, tf in targets.items():
            tgt = prem * tf if tf else None; ist = np.where(PH >= stop)[0][0] if stop is not None and (PH >= stop).any() else 10**9; itg = np.where(PL <= tgt)[0][0] if tgt is not None and (PL <= tgt).any() else 10**9
            if ist == itg == 10**9: out = ("EXPIRY", max(K - Ee, 0.0))
            elif ist <= itg: out = ("STOP", max(stop, PO[ist]))
            else: out = ("TARGET", tgt)
            pl = prem - out[1] - 0.02 * prem; res[(sname, tn)] = (out[0], pl * lot, 100 * pl / prem, prem * lot)
    return res
stops = {"stop = prev 5-min candle high (fixed at entry)": "fixed", "stop = premium x1.5": 1.5, "stop = premium x2": 2.0, "no stop": None}; targets = {"book at 10% (200->20)": 0.10, "book at 5% (200->10)": 0.05, "book at 2.5% (200->5)": 0.025, "hold to expiry": None}
for flat, label in ((10, "STRICT"), (1, "RELAXED")):
    rows = []
    for n in DF:
        lst = WEEKLY if n == "Nifty 50" else EXP
        for t in signals(DF[n], 10, flat):
            if t["d0"] < START: continue
            e = [x for x in lst if (x - t["d0"]).days >= 10][0]; iv = iv_of(n, t["d0"]); st = STEP[n]; K = round(t["S0"] / st) * st
            if not np.isfinite(iv) or iv <= 0 or e > DF[n].index[-1]: continue
            for dr in range(20 if flat == 10 else 6):
                for key, v in simulate(n, t, e, iv, K, t["S0"], t["d0"], stops, targets).items(): rows.append(dict(index=n, signal=t["d0"].date(), draw=dr, stop=key[0], target=key[1], outcome=v[0], pl_Rs=v[1], ret_pct=v[2], premium_Rs=v[3]))
    R = pd.DataFrame(rows); R.to_csv(f"sell_atm_put_{label.lower()}.csv", index=False); ntr = R.groupby(["index", "signal"]).ngroups; print(f"\n################ {label}: {ntr} setups x {R.draw.nunique()} random draws (averages) ################")
    print(f"{'stop rule':48s} {'target':24s} | stopped | target | expiry | win% | avg ret % of premium | total Rs/lot (all setups) | worst trade Rs")
    for s in stops:
        for tg in targets:
            Y = R[(R.stop == s) & (R.target == tg)]; k = len(Y) / Y.draw.nunique(); oc = Y.outcome.value_counts() / Y.draw.nunique(); tot = Y.pl_Rs.sum() / Y.draw.nunique()
            print(f"{s:48s} {tg:24s} | {oc.get('STOP',0):5.1f}/{k:.0f} | {oc.get('TARGET',0):5.1f} | {oc.get('EXPIRY',0):5.1f} | {100*(Y.pl_Rs>0).mean():3.0f}% | {Y.ret_pct.mean():+7.1f}% | {tot:>9,.0f} | {Y.pl_Rs.min():>8,.0f}")
