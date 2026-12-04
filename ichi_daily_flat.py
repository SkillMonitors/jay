"""DAILY chart, last 10 years. SETUP: a daily candle closes INSIDE a RED Ichimoku cloud (Senkou A < Senkou B) after the previous candle closed BELOW the cloud.
ENTRY: that close.  TARGET: the FLAT top edge of the cloud (top edge level for >=10 plotted days ahead) - first touch (High >= level).
STOP: the LOW of the previous candle (the one before the entry candle); if price merely TOUCHES it (Low <= stop) the stop is hit. If both could happen on one day, the stop counts first.
Gap rules: open beyond the stop -> exit at the open; open beyond the target -> exit at the open. Timeout after 60 days (exit at the close). No costs/slippage unless stated."""
import numpy as np, pandas as pd
def rd(p): d = pd.read_csv(p, index_col=0); d.index = pd.to_datetime(d.index.astype(str).str[:10]); return d[~d.index.duplicated()]
def events(df, years=10, maxb=60, flat=10, red=True, cost=0.0):
    m = lambda n: (df.High.rolling(n).max() + df.Low.rolling(n).min()) / 2
    N = len(df); a = ((m(9) + m(26)) / 2).values; b = m(52).values
    Ap = np.full(N + 26, np.nan); Bp = Ap.copy(); Ap[26:] = a; Bp[26:] = b
    top = np.where(np.isnan(Ap) | np.isnan(Bp), np.nan, np.fmax(Ap, Bp)); bot = np.where(np.isnan(Ap) | np.isnan(Bp), np.nan, np.fmin(Ap, Bp))
    O, H, L, C = (df[c].values for c in ("Open", "High", "Low", "Close"))
    i = np.searchsorted(df.index.values, (df.index.max() - pd.DateOffset(years=years)).to_datetime64()); out = []
    while i < N - 2:
        i += 1
        if np.isnan(bot[i]) or np.isnan(bot[i-1]) or not (C[i-1] < bot[i-1] and bot[i] <= C[i] <= top[i]): continue
        if red and not (Ap[i] < Bp[i]): continue
        win = top[i:i + flat]
        if np.isnan(win).any() or not np.all(win == win[0]): continue
        lvl = top[i]; e = C[i]; stop = L[i-1]
        if not (stop < e < lvl): continue
        res, k_end, px = "timeout", min(N - 1, i + maxb), C[min(N - 1, i + maxb)]
        for k in range(i + 1, min(N, i + maxb + 1)):
            if O[k] <= stop: res, k_end, px = "stop", k, O[k]; break
            if L[k] <= stop: res, k_end, px = "stop", k, stop; break
            if O[k] >= lvl: res, k_end, px = "target", k, O[k]; break
            if H[k] >= lvl: res, k_end, px = "target", k, lvl; break
        out.append(dict(date=df.index[i].date(), entry=e, stop=stop, target=lvl, res=res, days=k_end - i, ret=(px / e - 1) * 100 - cost, reward=(lvl / e - 1) * 100, risk=(e / stop - 1) * 100)); i = k_end
    return pd.DataFrame(out)
def summarize(ev, name):
    if ev.empty: print(f"  {name:12s}: no setups"); return
    t = ev[ev.res == "target"]; s = ev[ev.res == "stop"]; o = ev[ev.res == "timeout"]; x = ev.ret; w = x > 0; eq = np.cumprod(1 + x.values / 100)
    pf = x[w].sum() / max(-x[~w].sum(), 1e-9)
    print(f"  {name:12s}: {len(ev):3d} setups | TARGET {len(t):3d} ({100*len(t)/len(ev):.0f}%) | STOP {len(s):3d} ({100*len(s)/len(ev):.0f}%) | timeout {len(o):2d} | avg days to target {t.days.mean() if len(t) else float('nan'):4.1f}, to stop {s.days.mean() if len(s) else float('nan'):4.1f} | "
          f"avg reward {ev.reward.mean():.2f}% vs risk {ev.risk.mean():.2f}% (R:R {ev.reward.mean()/ev.risk.mean():.2f}) | avg/trade {x.mean():+.2f}% | profit factor {pf:.2f} | compounded {100*(eq[-1]-1):+.0f}% | best {x.max():+.1f}% worst {x.min():+.1f}%")
DATA = {"Nifty 50": "mk_nifty_50.csv", "Sensex": "mk_sensex.csv", "Bank Nifty": "mk_bank_nifty.csv", "Bitcoin": "d_btc.csv", "Ethereum": "d_eth.csv"}
if __name__ == "__main__":
    for title, kw in (("STRICT: red cloud + FLAT top edge (>=10 days flat) - your chart's setup", dict(flat=10, red=True)), ("RELAXED: red cloud, target = the cloud top at the time (no flat requirement) - more samples", dict(flat=1, red=True))):
        print(f"\n=== {title} | daily, last 10 years, stop = previous candle's low (touch = stopped) ===")
        allv = []
        for n, f in DATA.items():
            ev = events(rd(f), **kw); ev["market"] = n; allv.append(ev); summarize(ev, n)
        A = pd.concat(allv); A.to_csv(f"ichi_daily_flat_{'strict' if kw['flat']>1 else 'relaxed'}.csv", index=False); summarize(A[A.market.isin(["Nifty 50", "Sensex", "Bank Nifty"])], "3 INDIAN idx"); summarize(A, "ALL 5")
    ev = events(rd("mk_nifty_50.csv"), flat=10, red=True); print("\nNifty 50 strict trades:"); print(ev.round(2).to_string(index=False))
