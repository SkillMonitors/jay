"""STRADDLE at the red-cloud / flat-cloud signal. At each signal close, make an ATM straddle (call+put at the signal price) on each of the NEXT 5 EXPIRIES (#1 nearest ... #5), BOTH directions:
  LONG straddle (buy)  and  SHORT straddle (sell). Results as % of the premium (long: gain on premium paid; short: premium kept, can be below -100%).
EXIT A = when the signal trade ends (target touched or previous-candle-low stop hit) - straddle valued then (or settled at expiry if that comes first).   EXIT B = hold to expiry.
Signals: STRICT = red cloud + FLAT top edge (>=10 days flat); RELAXED = red cloud, target = cloud top. Last 10 years, daily. Markets: indices, 48 Nifty stocks, FX, crypto, commodities.
MODELLED prices (Black-Scholes, r 6.5%, IV = India VIX for Nifty else 1.1 x 20-day realised vol, flat across expiries). Monthly expiries for all markets; Nifty 50 also WEEKLY. No costs, no margin."""
import numpy as np, pandas as pd, math
src = open("all_markets_signals.py").read().split('if __name__')[0]; exec(src)
from intraday_straddle import exs as WEEKLY
WEEKLY = sorted(WEEKLY)
def strad(S, K, T, v, r=0.065):
    c = call(S, K, T, v, r); return c + (c - S + K * math.exp(-r * T)) if T > 1e-9 else abs(S - K)
def kth(lst, d, k):
    out = [e for e in lst if (e - d).days >= 1]; return out[k - 1] if len(out) >= k else None
def run(flat):
    rows = []; vxall = vix
    for (grp, name), df in M.items():
        df = df.dropna(); df = df[~df.index.duplicated()]
        if len(df) < 400: continue
        ev = events(df, years=10, flat=flat, red=True)
        if ev.empty: continue
        rv = np.log(df.Close).diff().rolling(20).std().shift(1) * math.sqrt(252); vx = vxall.reindex(df.index).ffill().shift(1)
        for _, t in ev.iterrows():
            d0 = pd.Timestamp(t["date"]); i0 = df.index.get_loc(d0); d1 = df.index[i0 + int(t.days)]; S0 = t.entry; S1 = S0 * (1 + t.ret / 100)
            iv0 = vx.loc[d0] if name == "Nifty 50" else rv.loc[d0] * 1.1; iv1 = vx.loc[d1] if name == "Nifty 50" else rv.loc[d1] * 1.1
            if not np.isfinite(iv0) or not np.isfinite(iv1) or iv0 <= 0: continue
            for sched, lst in (("m", EXP),) + ((("w", WEEKLY),) if name == "Nifty 50" else ()):
                for k in range(1, 6):
                    e = kth(lst, d0, k)
                    if e is None or e > df.index[-1]: continue
                    p0 = strad(S0, S0, (e - d0).days / 365 + .1 / 365, iv0); Se = df.Close.loc[:e].iloc[-1]; xB = abs(Se - S0)
                    xA = strad(S1, S0, max((e - d1).days, 0) / 365 + .5 / 365, iv1) if d1 <= e else xB
                    rows.append(dict(group=grp, market=name, sched=sched, k=k, signal=d0, dte=(e - d0).days, premium_pct=p0 / S0 * 100, longA=(xA / p0 - 1) * 100, shortA=(1 - xA / p0) * 100, longB=(xB / p0 - 1) * 100, shortB=(1 - xB / p0) * 100, move=t.ret, result=t.res))
    return pd.DataFrame(rows)
def tab(D, title, pick):
    print(f"\n{title}")
    print(f"{'expiry':>7s} {'signals':>7s} {'DTE':>5s} {'prem%':>6s} | {'LONG exit-A (trade end)':>34s} | {'SHORT exit-A':>34s} | {'LONG hold-to-expiry':>20s} | {'SHORT hold-to-expiry':>21s}")
    for k in range(1, 6):
        s = D[(D.k == k) & pick(D)]
        if s.empty: continue
        f = lambda c: f"avg {s[c].mean():+6.1f}% med {s[c].median():+5.0f}% win {100*(s[c]>0).mean():3.0f}%"
        print(f"{'#'+str(k):>7s} {len(s):7d} {s.dte.mean():5.0f} {s.premium_pct.mean():5.1f}% | {f('longA'):>34s} | {f('shortA'):>34s} | {f('longB'):>20s} | {f('shortB'):>21s}".replace("avg ", "").replace("med ", "m").replace("win ", "w"))
if __name__ == "__main__":
    for nm, flat in (("STRICT (flat cloud top >= 10 days)", 10), ("RELAXED (red cloud, target = cloud top)", 1)):
        D = run(flat); D.to_csv(f"cloud_flat_straddle_{'strict' if flat > 1 else 'relaxed'}.csv", index=False)
        print(f"\n################ {nm}: {D.groupby(['market']).signal.nunique().sum()} signal-markets ################")
        tab(D, "NIFTY 50 - WEEKLY expiries", lambda d: (d.market == "Nifty 50") & (d.sched == "w")); tab(D, "NIFTY 50 - MONTHLY expiries", lambda d: (d.market == "Nifty 50") & (d.sched == "m"))
        for grp in ("Indian index", "Nifty stock", "Crypto", "Forex", "Commodity"): tab(D, grp.upper() + " - monthly expiries", lambda d, g=grp: (d.group == g) & (d.sched == "m"))
        tab(D, "ALL MARKETS - monthly expiries", lambda d: d.sched == "m")
        if flat == 1:
            S = D[(D.sched == "m") & (D.k == 2)]; print("\nWorst single trades, SHORT straddle exit-A, expiry #2 (all markets):"); print(S.nsmallest(5, "shortA")[["market", "signal", "move", "shortA"]].round(1).to_string(index=False))
