"""RULE: signals on Nifty 50 / Bank Nifty / Sensex (daily, red-cloud entry from below; target = cloud top, stop = previous candle's low). Trade EVERY index at its own signal close.
The first index whose price TOUCHES its cloud top (the LEADER) makes its profit at its target; at that moment ALL other open positions are CLOSED at that day's close ('don't wait for the second and third'), and signals that come AFTER the leader touched are skipped.
Compared with: (1) BASELINE = each index traded independently to its own target/stop, (2) 'LEADER ONLY' = only the leader's trade (hindsight - you cannot know the leader in advance). Last 10 and 5 years. No costs, spot index (futures-style)."""
import numpy as np, pandas as pd
src = open("index_leader_study.py").read().split("def analyze")[0]; exec(src)
E = cluster(collect(1)); end = DF["Nifty 50"].index[-1]
def stats(x, nm):
    x = np.array(x)
    if len(x) == 0: print(f"  {nm:52s}: none"); return
    print(f"  {nm:52s}: {len(x):3d} trades | avg {x.mean():+.2f}% | win {100*(x>0).mean():3.0f}% | best {x.max():+5.1f}% worst {x.min():+5.1f}% | sum {x.sum():+6.1f}% | compounded {100*(np.prod(1+x/100)-1):+6.1f}%")
def evaluate(since, label):
    D = E[E.entry_ts >= since]; base = []; rule = []; lead_only = []; skipped = 0; closed_early = []; leader_rets = []
    for c, g in D.groupby("cluster"):
        T = g[g.res == "target"]; touch = T.exit_ts.min() if not T.empty else None
        for _, r in g.iterrows():
            base.append(r.ret)
            if touch is None: rule.append(r.ret); continue
            if r.entry_ts > touch: skipped += 1; continue
            if r.exit_ts <= touch: rule.append(r.ret); (leader_rets.append(r.ret) if (r.res == "target" and r.exit_ts == touch) else None)
            else:
                px = DF[r.idx].Close.loc[:touch].iloc[-1]; x = (px / r.entry - 1) * 100; rule.append(x); closed_early.append((x, r.ret))
        if touch is not None: lead_only += list(T[T.exit_ts == touch].ret)
    print(f"\n=========== {label}: {len(D)} signals in {D.cluster.nunique()} clusters (a cluster = signals within 14 days; {sum(1 for _, g in D.groupby('cluster') if g.idx.nunique() >= 2)} have 2+ indices) ===========")
    stats(base, "BASELINE: every signal traded to its own target/stop"); stats(rule, "RULE: all three, close everything when the FIRST touches"); stats(leader_rets, "   of which: the leaders' own trades (touched their top)")
    if closed_early: ce = np.array(closed_early); print(f"  {'   of which: followers closed early at the leader touch':52s}: {len(ce):3d} trades | avg {ce[:,0].mean():+.2f}% (vs {ce[:,1].mean():+.2f}% if they had run to their own target/stop) | win {100*(ce[:,0]>0).mean():.0f}%")
    print(f"  skipped (signal came after the leader had already touched): {skipped}"); stats(lead_only, "LEADER ONLY (hindsight, not tradable in advance)")
    per_cluster = []
    for c, g in D.groupby("cluster"):
        T = g[g.res == "target"]; touch = T.exit_ts.min() if not T.empty else None; xs = []
        for _, r in g.iterrows():
            if touch is None: xs.append(r.ret)
            elif r.entry_ts > touch: continue
            elif r.exit_ts <= touch: xs.append(r.ret)
            else: xs.append((DF[r.idx].Close.loc[:touch].iloc[-1] / r.entry - 1) * 100)
        if xs: per_cluster.append(np.mean(xs))
    stats(per_cluster, "per CLUSTER (average of its positions), rule")
evaluate(end - pd.DateOffset(years=10), "LAST 10 YEARS"); evaluate(end - pd.DateOffset(years=5), "LAST 5 YEARS")
