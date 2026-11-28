"""DAILY, Nifty 50 / Bank Nifty / Sensex. Signal = a daily candle closes inside a RED cloud after closing below it (target = cloud top, stop = previous candle's low; 'touch' = target hit).
CLUSTER = signals from different indices whose entry dates fall within 14 calendar days of each other. LEADER = the index that TOUCHES its cloud top FIRST in the cluster (same day = tie).
Then: (a) how often each index leads and by how many days; (b) returns of each index's own trade as leader vs follower; (c) 'FOLLOWER AFTER LEADER': buy the lagging index at the close of the day the leader touched (only if the follower's own trade is still open then),
exit at the follower's original target/stop. Last 5 and 10 years. No costs, spot index (futures-style)."""
import numpy as np, pandas as pd
from ichi_daily_flat import rd, events
FILES = {"Nifty 50": "mk_nifty_50.csv", "Bank Nifty": "mk_bank_nifty.csv", "Sensex": "mk_sensex.csv"}
DF = {n: rd(f) for n, f in FILES.items()}
def collect(flat):
    rows = []
    for n, df in DF.items():
        ev = events(df, years=10, flat=flat, red=True)
        for _, t in ev.iterrows():
            i0 = df.index.get_loc(pd.Timestamp(t["date"])); rows.append(dict(idx=n, entry_ts=df.index[i0], exit_ts=df.index[i0 + int(t.days)], res=t.res, entry=t.entry, target=t.target, ret=t.ret, exit_px=t.entry * (1 + t.ret / 100)))
    return pd.DataFrame(rows).sort_values("entry_ts").reset_index(drop=True)
def cluster(E):
    cl = []; last = None; c = -1
    for ts in E.entry_ts:
        if last is None or (ts - last).days > 14: c += 1
        cl.append(c); last = ts
    E["cluster"] = cl; return E
def analyze(E, since, label):
    E = E[E.entry_ts >= since]; print(f"\n=========== {label}: {len(E)} signals ({E.groupby('idx').size().to_dict()}) ===========")
    multi = [g for _, g in E.groupby("cluster") if g.idx.nunique() >= 2]; lead = {n: 0 for n in FILES}; tie = 0; nolead = 0; gaps = []; fa = []; own_leader = []; own_follower = []
    for g in multi:
        T = g[g.res == "target"].sort_values("exit_ts")
        if T.empty: nolead += 1; continue
        first = T.exit_ts.iloc[0]; leaders = T[T.exit_ts == first]
        if leaders.idx.nunique() > 1: tie += 1; continue
        L = leaders.iloc[0]; lead[L.idx] += 1; own_leader.append(L.ret)
        for _, f in g[g.idx != L.idx].iterrows():
            own_follower.append(f.ret)
            if f.res == "target" and f.exit_ts > first: gaps.append((f.exit_ts - first).days)
            if f.entry_ts <= first < f.exit_ts:                                          # follower still open when the leader touched
                px = DF[f.idx].Close.loc[:first].iloc[-1]; fa.append(dict(idx=f.idx, ret=(f.exit_px / px - 1) * 100, res=f.res, leader=L.idx))
    print(f"  clusters with 2+ indices: {len(multi)} | a clear LEADER (first to touch the top) in {sum(lead.values())} | tie on the same day {tie} | nobody touched {nolead}")
    print("  first to touch the cloud top:", {k: f"{v} ({100*v/max(sum(lead.values()),1):.0f}%)" for k, v in lead.items()})
    if gaps: print(f"  followers that touched later: {len(gaps)} | average lag after the leader {np.mean(gaps):.1f} days, median {np.median(gaps):.0f}, longest {max(gaps)}")
    f = lambda x, nm: print(f"  {nm:48s}: {len(x):3d} trades | avg {np.mean(x):+.2f}% | win {100*np.mean(np.array(x)>0):.0f}% | compounded {100*(np.prod(1+np.array(x)/100)-1):+.1f}%") if len(x) else print(f"  {nm:48s}: none")
    f(own_leader, "the LEADER's own trade (entry -> its touch)"); f(own_follower, "FOLLOWERS' own trades (their original entry)"); f([a["ret"] for a in fa], "FOLLOWER AFTER LEADER (buy when leader touches)")
    if fa:
        D = pd.DataFrame(fa); print("    by follower:", {k: f"{len(v)} trades, avg {v.ret.mean():+.2f}%, win {100*(v.ret>0).mean():.0f}%" for k, v in D.groupby("idx")}); print("    outcomes:", D.res.value_counts().to_dict())
    allr = E.groupby("idx").ret.agg(["size", "mean", lambda x: 100 * (x > 0).mean()]); allr.columns = ["signals", "avg_ret_%", "win_%"]; print("  every signal's own trade, by index:"); print(allr.round(2).to_string())
for nm, flat in (("RELAXED signals (red cloud, target = cloud top)", 1), ("STRICT signals (flat top >= 10 days)", 10)):
    E = cluster(collect(flat)); E.to_csv(f"index_leader_signals_{'relaxed' if flat==1 else 'strict'}.csv", index=False); end = DF["Nifty 50"].index[-1]
    analyze(E, end - pd.DateOffset(years=10), f"{nm} - LAST 10 YEARS"); analyze(E, end - pd.DateOffset(years=5), f"{nm} - LAST 5 YEARS")
