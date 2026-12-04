"""SAME RULE as index_all3_rule.py (buy ALL THREE indices at the first daily red-cloud breakout; exit all when the first index touches its cloud top; each index has its own stop = low of the candle before entry; max 60 days)
executed with LEVERAGE: (A) FUTURES-style (spot index, 0.05% round-trip cost) at 1x / 2x / 3x of the money, and (B) ATM CALLS on the nearest 1st / 2nd / 3rd MONTHLY expiry (modelled Black-Scholes, r 6.5%, India VIX for Nifty else 1.1 x 20d realised vol, 2-point spread cost).
Rs5 lakh split equally over the 3 indices, cluster after cluster, reinvested. Last 5 and 10 years."""
import numpy as np, pandas as pd, math
src = open("index_leader_study.py").read().split("def analyze")[0]; exec(src)
from all_markets_signals import call, EXP, vix
E = cluster(collect(1)); end = DF["Nifty 50"].index[-1]
def run(since, maxd=60):
    out = []
    for c, g in E[E.entry_ts >= since].groupby("cluster"):
        d0 = g.entry_ts.min(); sig = {r.idx: r for _, r in g.iterrows()}; pos = {}
        for n, df in DF.items():
            i0 = df.index.get_loc(d0); pos[n] = dict(entry=df.Close.iloc[i0], stop=df.Low.iloc[i0 - 1], i0=i0, done=False, target=sig[n].target if n in sig else None, sig_i=df.index.get_loc(sig[n].entry_ts) if n in sig else None)
        leader = False
        for k in range(1, maxd + 1):
            for n, df in DF.items():
                p = pos[n]; i = p["i0"] + k
                if p["done"] or i >= len(df): continue
                if df.Open.iloc[i] <= p["stop"]: p.update(done=True, exit=df.Open.iloc[i], xts=df.index[i])
                elif df.Low.iloc[i] <= p["stop"]: p.update(done=True, exit=p["stop"], xts=df.index[i])
            touch = []
            for n, df in DF.items():
                p = pos[n]; i = p["i0"] + k
                if p["target"] is None or p["done"] or i >= len(df) or i <= p["sig_i"]: continue
                if df.Open.iloc[i] >= p["target"]: touch.append((n, df.Open.iloc[i]))
                elif df.High.iloc[i] >= p["target"]: touch.append((n, p["target"]))
            if touch:
                for n, px in touch: pos[n].update(done=True, exit=px, xts=DF[n].index[pos[n]["i0"] + k])
                for n, df in DF.items():
                    if not pos[n]["done"]: i = pos[n]["i0"] + k; pos[n].update(done=True, exit=df.Close.iloc[i], xts=df.index[i])
                leader = True; break
        for n, df in DF.items():
            p = pos[n]
            if not p["done"]: i = min(p["i0"] + maxd, len(df) - 1); p.update(done=True, exit=df.Close.iloc[i], xts=df.index[i])
        out.append(dict(d0=d0, pos=pos, leader=leader))
    return out
RV = {n: np.log(DF[n].Close).diff().rolling(20).std().shift(1) * math.sqrt(252) for n in DF}; VX = vix.reindex(DF["Nifty 50"].index).ffill().shift(1)
iv_of = lambda n, ts: VX.loc[:ts].iloc[-1] if n == "Nifty 50" else RV[n].loc[:ts].iloc[-1] * 1.1
def opt_ret(n, c, k):
    p = c["pos"][n]; d0 = c["d0"]; S0, S1, d1 = p["entry"], p["exit"], p["xts"]; e = [x for x in EXP if (x - d0).days >= 1][k - 1]; iv0 = iv_of(n, d0); iv1 = iv_of(n, d1)
    if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: return None
    p0 = call(S0, S0, (e - d0).days / 365 + .1 / 365, iv0); p1 = call(S1, S0, max((e - d1).days, 0) / 365 + .5 / 365, iv1) if d1 <= e else call(DF[n].Close.loc[:e].iloc[-1], S0, 0.0, iv1)
    return (p1 / p0 - 1) * 100 - 2.0
def curve(r):
    eq = 1.0; pk = 1.0; dd = 0.0
    for x in r: eq *= max(1 + x / 100, 0.0); pk = max(pk, eq); dd = min(dd, eq / pk - 1)
    return eq, dd * 100
for yrs in (5, 10):
    C = run(end - pd.DateOffset(years=yrs)); base = [np.mean([(p["exit"] / p["entry"] - 1) * 100 for p in c["pos"].values()]) for c in C]
    print(f"\n=========== LAST {yrs} YEARS: {len(C)} breakout trades (all three indices each time) ===========")
    print(f"  (A) FUTURES-style, Rs5 lakh split equally; cost 0.05% round trip per index:")
    for L in (1, 2, 3):
        r = [L * (b - 0.05) for b in base]; eq, dd = curve(r); w = np.array(r) > 0
        print(f"      {L}x leverage: Rs{CAP_ if False else 500000*eq:>10,.0f} ({(eq-1)*100:+6.1f}%) | win {100*w.mean():.0f}% | worst trade {min(r):+.1f}% | worst fall from a peak {dd:.1f}%")
    print(f"  (B) ATM CALLS on each of the 3 indices, premium = a fixed share of your money per trade (total = 3 x share), nearest 1st / 2nd / 3rd monthly expiry:")
    for k in (1, 2, 3):
        rets = [[opt_ret(n, c, k) for n in DF] for c in C]; rets = [[x for x in r if x is not None] for r in rets]; allr = np.array([x for r in rets for x in r])
        line = f"      expiry #{k}: {len(allr)} calls | avg return on premium {allr.mean():+.1f}% | median {np.median(allr):+.0f}% | wins {100*(allr>0).mean():.0f}% | worst {allr.min():+.0f}% best {allr.max():+.0f}%"
        print(line)
        for share in (0.05, 0.10):
            cr = [share * sum(r) for r in rets]; eq, dd = curve(cr); print(f"           {int(share*100*3):2d}% of capital in premium per trade ({int(share*100)}% each index): Rs{500000*eq:>9,.0f} ({(eq-1)*100:+6.1f}%) | worst fall {dd:.1f}%")
