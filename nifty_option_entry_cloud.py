"""STEP 1 (Nifty 50 DAILY, 10 yrs): a daily candle closes inside a RED cloud after closing below it. For each of the NEXT 5 WEEKLY EXPIRIES: did Nifty touch the cloud TOP (the target level) before that expiry?
STEP 2 (2 yrs, option chart): at the daily signal take the ATM CALL (strike fixed at the signal price) of each of the 5 expiries and draw ICHIMOKU ON THE CALL'S OWN PRICE CHART (1-HOUR candles = the finest data available; 4-hour also shown).
  ENTRY = the call's price closes INSIDE its own red cloud after closing below it (time from the daily signal to this entry is measured).  STOP = LOW OF THE PREVIOUS candle of the call (touch = stopped).  TARGET = top of the call's cloud (fixed at entry).
  After 40 bars the trade is closed; at expiry it settles at intrinsic. OPTION PRICES MODELLED (Black-Scholes, r 6.5%, India VIX), built from real Nifty hourly bars. No costs."""
import numpy as np, pandas as pd
src = open("nifty_option_cloud.py").read().split("for tf, spot, yrs in")[0]; exec(src)         # cloud(), premium_bars(), daily, vx, H4, WEEKLY, call, events
_old_end = bars_end
def bars_end(idx, tf):
    if tf == "1h": return pd.DatetimeIndex(np.minimum((idx + pd.Timedelta(hours=1)).values, (idx.normalize() + pd.Timedelta(hours=15, minutes=30)).values))
    return _old_end(idx, tf)
H1 = h.copy()
# ---------------- STEP 1
ev = events(daily, years=10, flat=1, red=True); evs = events(daily, years=10, flat=10, red=True)
def step1(E, name):
    print(f"\nSTEP 1 - {name}: {len(E)} daily signals (last 10 yrs, Nifty 50)")
    print(f"{'expiry':>7s} {'avg days to expiry':>19s} {'Nifty touched cloud top before it (stop ignored)':>50s} {'touched top BEFORE the stop was hit':>38s}")
    rows = []
    for _, t in E.iterrows():
        D = pd.Timestamp(t["date"]); es = [e for e in WEEKLY if (e - D).days >= 1][:5]; px = daily.loc[D:]; tgt = t.target; d1 = daily.index[daily.index.get_loc(D) + int(t.days)]
        for n, e in enumerate(es, 1):
            win = px[(px.index > D) & (px.index <= e)]; any_touch = (win.High >= tgt).any()
            rows.append((n, (e - D).days, any_touch, (t.res == "target") and (d1 <= e)))
    R = pd.DataFrame(rows, columns=["n", "dte", "any", "clean"])
    for n in range(1, 6):
        X = R[R.n == n]; print(f"{'#'+str(n):>7s} {X.dte.mean():19.0f} {int(X['any'].sum()):6d} of {len(X)} ({100*X['any'].mean():3.0f}%)".ljust(80) + f"{int(X.clean.sum()):6d} of {len(X)} ({100*X.clean.mean():3.0f}%)")
step1(ev, "RELAXED (red cloud, target = cloud top)"); step1(evs, "STRICT (flat top >= 10 days)")
# ---------------- STEP 2
def opt_trade(spot, tf, D, n, maxb=40, hist=80, wait=80):
    S0 = daily.Close.loc[D]; K = round(S0 / 50) * 50; es = [e for e in WEEKLY if (e - D).days >= 1]
    if len(es) < n: return None
    e = es[n - 1]; P, end = premium_bars(spot, tf, K, e); P = P.dropna()
    if P.empty: return None
    t_sig = D + pd.Timedelta(hours=15, minutes=30); i0 = P.index.searchsorted(t_sig, side="right")
    if i0 < hist or i0 >= len(P) - 2: return None
    top, bot, Ap, Bp = cloud(P); O, Hh, L, C = P.Open.values, P.High.values, P.Low.values, P.Close.values; N = len(P)
    for j in range(max(i0, 1), min(N - 1, i0 + wait)):
        if np.isnan(bot[j]) or np.isnan(bot[j-1]): continue
        if C[j-1] < bot[j-1] and bot[j] <= C[j] <= top[j] and Ap[j] < Bp[j] and L[j-1] < C[j] < top[j]:
            lvl = top[j]; stop = L[j-1]; ent = C[j]; res, px, kx = "timeout", C[min(N - 1, j + maxb)], min(N - 1, j + maxb)
            for k in range(j + 1, min(N, j + maxb + 1)):
                if O[k] <= stop: res, px, kx = "stop", O[k], k; break
                if L[k] <= stop: res, px, kx = "stop", stop, k; break
                if O[k] >= lvl: res, px, kx = "target", O[k], k; break
                if Hh[k] >= lvl: res, px, kx = "target", lvl, k; break
            if kx == N - 1 and res == "timeout": res = "expiry"
            return dict(signal=D.date(), expiry_no=n, expiry=e.date(), strike=K, wait_days=(P.index[j] - t_sig).total_seconds() / 86400, entry_prem=ent, risk_pct=(ent / stop - 1) * 100, reward_pct=(lvl / ent - 1) * 100, res=res, hold_days=(P.index[kx] - P.index[j]).total_seconds() / 86400, ret=(px / ent - 1) * 100)
    return dict(signal=D.date(), expiry_no=n, res="no_cloud_entry")
def step2(spot, tf, label):
    first = spot.index[0] + pd.Timedelta(days=45); out = []
    for _, t in ev.iterrows():
        D = pd.Timestamp(t["date"])
        if D < first or D > spot.index[-1] - pd.Timedelta(days=3): continue
        for n in range(1, 6):
            r = opt_trade(spot, tf, D, n)
            if r: r["daily_res"] = t.res; out.append(r)
    R = pd.DataFrame(out); R.to_csv(f"nifty_option_entry_cloud_{tf}.csv", index=False)
    print(f"\nSTEP 2 - call option's own {label} cloud: {R.signal.nunique()} daily signals x 5 expiries")
    print(f"{'expiry':>7s} {'signals':>7s} {'call entered its cloud':>23s} {'avg wait':>9s} | {'target':>6s} {'stop':>5s} {'timeout/expiry':>15s} | {'avg risk/reward':>16s} | {'avg return':>10s} {'wins':>5s} {'median':>7s} {'best':>6s} {'worst':>6s} {'avg hold':>9s}")
    for n in range(1, 6):
        X = R[R.expiry_no == n]
        if X.empty: continue
        T = X[X.res != "no_cloud_entry"]
        if T.empty: print(f"{'#'+str(n):>7s} {len(X):7d} {0:23d}"); continue
        print(f"{'#'+str(n):>7s} {len(X):7d} {len(T):10d} ({100*len(T)/len(X):3.0f}%)    {T.wait_days.mean():6.1f}d | {int((T.res=='target').sum()):6d} {int((T.res=='stop').sum()):5d} {int(T.res.isin(['timeout','expiry']).sum()):15d} | {T.risk_pct.mean():5.0f}% /{T.reward_pct.mean():5.0f}%   | {T.ret.mean():+9.1f}% {100*(T.ret>0).mean():4.0f}% {T.ret.median():+6.0f}% {T.ret.max():+5.0f}% {T.ret.min():+5.0f}% {T.hold_days.mean():7.1f}d")
    T = R[R.res != "no_cloud_entry"]
    if len(T): print(f"  ALL 5 expiries: {len(T)} trades | target {int((T.res=='target').sum())}, stop {int((T.res=='stop').sum())}, other {int(T.res.isin(['timeout','expiry']).sum())} | avg return {T.ret.mean():+.1f}% | win {100*(T.ret>0).mean():.0f}% | median wait for the call to enter its cloud {T.wait_days.median():.1f} days")
step2(H1, "1h", "1-HOUR"); step2(H4, "4h", "4-HOUR")
