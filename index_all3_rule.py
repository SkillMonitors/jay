"""RULE (daily): when ANY of Nifty 50 / Bank Nifty / Sensex gives a breakout (a daily candle closes inside a RED cloud after closing below it), BUY ALL THREE indices at that day's close.
EXIT ALL THREE when the FIRST index touches its cloud top (the target level of the signal; only indices that actually signalled in the cluster have a target). The leader is sold at its target, the others at that day's close.
Each position also has its own STOP = low of the candle before the entry candle (touch = stopped, exit at the stop/open). Max 60 days. A cluster = signals within 14 days of each other (the first signal triggers the trade).
Equal weight in the three indices; the cluster result is the average of the 3 positions. No costs, spot indices (futures-style)."""
import numpy as np, pandas as pd
src = open("index_leader_study.py").read().split("def analyze")[0]; exec(src)
E = cluster(collect(1)); end = DF["Nifty 50"].index[-1]
def run(since, maxd=60):
    out = []; details = []
    for c, g in E[E.entry_ts >= since].groupby("cluster"):
        d0 = g.entry_ts.min(); sig = {r.idx: r for _, r in g.iterrows()}; pos = {}
        for n, df in DF.items():
            i0 = df.index.get_loc(d0); pos[n] = dict(entry=df.Close.iloc[i0], stop=df.Low.iloc[i0 - 1], i0=i0, done=False, exit=None, why=None, target=sig[n].target if n in sig else None, sig_i=(df.index.get_loc(sig[n].entry_ts) if n in sig else None))
        touch_day = None
        for k in range(1, maxd + 1):
            day = None
            for n, df in DF.items():
                p = pos[n]; i = p["i0"] + k
                if p["done"] or i >= len(df): continue
                O, H, L, C = df.Open.iloc[i], df.High.iloc[i], df.Low.iloc[i], df.Close.iloc[i]; day = df.index[i]
                if O <= p["stop"]: p.update(done=True, exit=O, why="stop")
                elif L <= p["stop"]: p.update(done=True, exit=p["stop"], why="stop")
            # target touches today (only for indices that signalled, from their own signal date on)
            touchers = []
            for n, df in DF.items():
                p = pos[n]; i = p["i0"] + k
                if p["done"] and p["why"] == "stop" and p["exit"] is not None and df.index[min(i, len(df) - 1)] == day: pass
                if p["target"] is None or p["done"] or i >= len(df) or i <= p["sig_i"]: continue
                if df.Open.iloc[i] >= p["target"]: touchers.append((n, df.Open.iloc[i]))
                elif df.High.iloc[i] >= p["target"]: touchers.append((n, p["target"]))
            if touchers:
                touch_day = (k, [t[0] for t in touchers]); 
                for n, px in touchers: pos[n].update(done=True, exit=px, why="TOUCH (leader)")
                for n, df in DF.items():
                    p = pos[n]
                    if not p["done"]: i = p["i0"] + k; p.update(done=True, exit=df.Close.iloc[i], why="closed at leader touch")
                break
        for n, df in DF.items():
            p = pos[n]
            if not p["done"]: i = min(p["i0"] + maxd, len(df) - 1); p.update(done=True, exit=df.Close.iloc[i], why="timeout" if touch_day is None else "other")
        rets = {n: (p["exit"] / p["entry"] - 1) * 100 for n, p in pos.items()}
        out.append(dict(date=d0.date(), signalled=",".join(sig), leader=",".join(touch_day[1]) if touch_day else "none", days=touch_day[0] if touch_day else maxd, avg_ret=np.mean(list(rets.values())), **{f"ret_{n}": v for n, v in rets.items()}, **{f"why_{n}": pos[n]["why"] for n in DF}))
    return pd.DataFrame(out)
for yrs in (5, 10):
    R = run(end - pd.DateOffset(years=yrs)); x = R.avg_ret; pos = np.concatenate([R[f"ret_{n}"].values for n in DF]); w = x > 0
    print(f"\n=========== LAST {yrs} YEARS: {len(R)} breakout clusters -> trades on all three indices ===========")
    print(f"  CLUSTER result (average of the 3 positions): {len(R)} trades | win {100*w.mean():.0f}% ({int(w.sum())}W/{int((~w).sum())}L) | avg {x.mean():+.2f}% | best {x.max():+.1f}% worst {x.min():+.1f}% | sum {x.sum():+.1f}% | COMPOUNDED {100*(np.prod(1+x/100)-1):+.1f}% | avg days held {R.days.mean():.1f}")
    print(f"  all {len(pos)} individual positions: avg {pos.mean():+.2f}% | win {100*(pos>0).mean():.0f}%")
    print(f"  a leader touched its top in {int((R.leader!='none').sum())} of {len(R)} clusters; first to touch:", R[R.leader != 'none'].leader.value_counts().to_dict())
    for n in DF: print(f"    {n:11s}: avg {R['ret_'+n].mean():+.2f}% | win {100*(R['ret_'+n]>0).mean():.0f}% | stopped {int((R['why_'+n]=='stop').sum())} times")
    if yrs == 5:
        print("\n  Cluster-by-cluster (last 5 years):"); print(R[["date", "signalled", "leader", "days", "avg_ret"] + [f"ret_{n}" for n in DF]].round(2).to_string(index=False))
        print(f"\n  Rs5 lakh split equally across the 3 indices, reinvesting: Rs{500000*np.prod(1+x/100):,.0f}")
    R.to_csv(f"index_all3_rule_{yrs}y.csv", index=False)
