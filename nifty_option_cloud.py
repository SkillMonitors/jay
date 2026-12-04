"""NIFTY 50. (1) DAILY pattern: a daily candle closes inside a RED cloud after closing below it (relaxed signal; also shown: only those whose daily trade then touched the cloud top).
(2) At that daily close buy the ATM CALL (strike fixed at the signal price) on each of the NEAREST 5 WEEKLY EXPIRIES.
(3) Draw the ICHIMOKU CLOUD ON THE OPTION'S OWN PRICE CHART (modelled premium bars): Stage 1 - the option's price closes INSIDE its red cloud after closing below it; Stage 2 - EXIT when the option's price TOUCHES the top of that cloud (level fixed at stage 1).
If stage 1 never happens, or the top is never touched, the option is held to expiry (settles at intrinsic value). Max 40 bars after entry (else exit at that bar).
OPTION PRICE HISTORY IS MODELLED (Black-Scholes, r=6.5%, India VIX prior close as IV, from real Nifty bars) - no real option chart data exist here. Run on 4H bars (2 yrs, Yahoo limit) and DAILY bars (5 yrs)."""
import numpy as np, pandas as pd, math
src = open("all_markets_signals.py").read().split("\nif __name__")[0]; exec(src)            # call(), vix, rd, events
from intraday_straddle import exs as WEEKLY
WEEKLY = sorted(WEEKLY)
daily = rd("mk_nifty_50.csv"); vx = vix.reindex(daily.index).ffill().shift(1)
h = pd.read_csv("ix1h_nifty_50.csv", index_col=0); h.index = pd.to_datetime(h.index.astype(str).str[:19]); h = h[~h.index.duplicated()]
H4 = h.resample("4h", offset="9h15min").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last"}).dropna()
def cloud(df):
    m = lambda n: (df.High.rolling(n).max() + df.Low.rolling(n).min()) / 2; N = len(df); a = ((m(9) + m(26)) / 2).values; b = m(52).values
    Ap = np.full(N + 26, np.nan); Bp = Ap.copy(); Ap[26:] = a; Bp[26:] = b; ok = ~(np.isnan(Ap) | np.isnan(Bp)); return np.where(ok, np.fmax(Ap, Bp), np.nan), np.where(ok, np.fmin(Ap, Bp), np.nan), Ap, Bp
def bars_end(idx, tf):
    if tf == "4h": return idx + pd.to_timedelta(np.where(idx.hour < 12, 4.0, 2.25), unit="h")            # 09:15-13:15 and 13:15-15:30
    return idx.normalize() + pd.Timedelta(hours=15, minutes=30)
def premium_bars(spot, tf, K, e):
    end = pd.DatetimeIndex(bars_end(spot.index, tf)); exp_dt = e + pd.Timedelta(hours=15, minutes=30); keep = end <= exp_dt; spot = spot[keep]; end = end[keep]
    iv = vx.reindex(spot.index.normalize()).ffill().values
    T = np.maximum((exp_dt - end).total_seconds().values / (365 * 86400), 0.0); rows = []
    for j in range(len(spot)):
        if not np.isfinite(iv[j]): rows.append((np.nan,) * 4); continue
        s = spot.iloc[j]; rows.append(tuple(call(s[c], K, T[j], iv[j]) for c in ("Open", "High", "Low", "Close")))
    return pd.DataFrame(rows, index=spot.index, columns=["Open", "High", "Low", "Close"]), end
def trade(spot, tf, D, k_exp, maxb=40, min_hist=80):
    S0 = daily.Close.loc[D]; K = round(S0 / 50) * 50; es = [e for e in WEEKLY if (e - D).days >= 1]
    if len(es) < k_exp: return None
    e = es[k_exp - 1]; P, end = premium_bars(spot, tf, K, e); P = P.dropna()
    if P.empty: return None
    entry_time = D + pd.Timedelta(hours=15, minutes=30); i0 = P.index.searchsorted(entry_time, side="right")                       # first bar after the signal close
    if i0 < min_hist or i0 >= len(P) - 1: return None
    p0 = call(S0, K, (e + pd.Timedelta(hours=15, minutes=30) - entry_time).total_seconds() / (365 * 86400), vx.loc[D])
    top, bot, Ap, Bp = cloud(P); O, Hh, C = P.Open.values, P.High.values, P.Close.values; N = len(P); stage1 = None
    for j in range(i0, min(N - 1, i0 + maxb)):
        if np.isnan(bot[j]) or np.isnan(bot[j-1]): continue
        if C[j-1] < bot[j-1] and bot[j] <= C[j] <= top[j] and Ap[j] < Bp[j]: stage1 = j; break
    res, px = ("no_cloud_entry", C[min(N - 1, i0 + maxb)] if N - 1 > i0 + maxb else C[-1])
    if stage1 is not None:
        lvl = top[stage1]; res, px = "entered_no_touch", C[min(N - 1, stage1 + maxb)] if N - 1 > stage1 + maxb else C[-1]
        for k in range(stage1 + 1, min(N, stage1 + maxb + 1)):
            if O[k] >= lvl: res, px = "TOUCHED_top", O[k]; break
            if Hh[k] >= lvl: res, px = "TOUCHED_top", lvl; break
    return dict(signal=D.date(), expiry_no=k_exp, expiry=e.date(), strike=K, entry_prem=p0, res=res, ret=(px / p0 - 1) * 100, bars_to_exit=(stage1 or 0))
def run(spot, tf, only_target):
    ev = events(daily, years=10, flat=1, red=True); out = []
    first = spot.index[0] + pd.Timedelta(days=60) if tf == "4h" else daily.index[-1] - pd.DateOffset(years=5)
    for _, t in ev.iterrows():
        D = pd.Timestamp(t["date"])
        if D < first or D > spot.index[-1] - pd.Timedelta(days=3): continue
        if only_target and t.res != "target": continue
        for n in range(1, 6):
            r = trade(spot, tf, D, n)
            if r: r["daily_result"] = t.res; out.append(r)
    return pd.DataFrame(out)
def show(R, title):
    print(f"\n{title}: {R.signal.nunique()} daily signals")
    print(f"{'expiry':>7s} {'trades':>6s} | {'option chart entered cloud':>26s} | {'TOUCHED top':>12s} | {'avg return (all trades)':>24s} {'wins':>6s} {'median':>7s} {'worst':>7s} | {'avg return when TOP TOUCHED':>28s}")
    for n in range(1, 6):
        X = R[R.expiry_no == n]
        if X.empty: continue
        ent = X[X.res.isin(["TOUCHED_top", "entered_no_touch"])]; t = X[X.res == "TOUCHED_top"]
        print(f"{'#'+str(n):>7s} {len(X):6d} | {len(ent):5d} ({100*len(ent)/len(X):3.0f}%)            | {len(t):4d} ({100*len(t)/len(X):3.0f}%) | {X.ret.mean():+22.1f}% {100*(X.ret>0).mean():5.0f}% {X.ret.median():+6.0f}% {X.ret.min():+6.0f}% | {t.ret.mean() if len(t) else float('nan'):+26.1f}%")
for tf, spot, yrs in (("4h", H4, "2 yrs (Dec-2023 -> Nov-2026), 4-HOUR bars"), ("daily", daily, "5 yrs, DAILY bars")):
    A = run(spot, tf, False); B = run(spot, tf, True); A.to_csv(f"nifty_option_cloud_{tf}.csv", index=False)
    show(A, f"[{yrs}] ALL red-cloud daily signals"); show(B, f"[{yrs}] ONLY daily signals where Nifty then TOUCHED the cloud top")
