"""Nearest-expiry ATM calls (all-three-indices rule: buy all three at the first daily red-cloud breakout, exit all when the first touches its cloud top) with a STOP = LOW OF THE PREVIOUS 5-MINUTE CANDLE of the call, set at entry (the last 5-minute candle of the signal day).
Real 5-minute history for the past does not exist, so each REAL hourly Nifty/Bank Nifty/Sensex candle (Dec-2023 -> Nov-2026) is filled with a random 1-minute Brownian-bridge path anchored at the real open/close and clipped to the real high/low, aggregated to 5-minute candles.
20 random draws; results are averaged (and the spread shown). The stop is checked on every simulated 5-minute candle (gap below -> exit at the open). Options MODELLED (Black-Scholes, India VIX / 1.1 x realised vol), nearest MONTHLY expiry, 2-point spread cost."""
import numpy as np, pandas as pd, math
src = open("calls_prev_candle_stop.py").read().split("since = pd.Timestamp")[0]; exec(src)
rng = np.random.default_rng(5)
def make5(df):
    rows = []; idx = []
    O, Hh, L, C = df.Open.values, df.High.values, df.Low.values, df.Close.values; t0 = df.index
    for k in range(len(df)):
        m = 60 if (k + 1 < len(df) and (t0[k + 1] - t0[k]) >= pd.Timedelta(minutes=59)) or t0[k].hour < 15 else 15
        if t0[k].hour == 15 and t0[k].minute == 15: m = 15
        lo, lc = math.log(O[k]), math.log(C[k]); rng_ = max(math.log(Hh[k] / L[k]), 1e-9); sig = rng_ / math.sqrt(4 * math.log(2))
        z = rng.standard_normal(m); W = np.cumsum(z) * sig / math.sqrt(m); t = np.arange(1, m + 1) / m; path = lo + (lc - lo) * t + (W - t * W[-1]); path = np.r_[lo, path]
        path = np.clip(np.exp(path), L[k], Hh[k]); path[0] = O[k]; path[-1] = C[k]
        for j in range(0, m, 5):
            seg = path[j: j + 6]; rows.append((seg[0], seg.max(), seg.min(), seg[-1])); idx.append(t0[k] + pd.Timedelta(minutes=j))
    return pd.DataFrame(rows, index=pd.DatetimeIndex(idx), columns=["Open", "High", "Low", "Close"])
since = pd.Timestamp("2023-12-20"); C = [c for c in run(end - pd.DateOffset(years=5)) if c["d0"] >= since and c["d0"] <= end - pd.Timedelta(days=2)]
res = []; allcalls = []
for d in range(20):
    B = {n: make5(HR[n]) for n in DF}; rows = [r for r in (stopped_call(n, c, B[n], 5) for c in C for n in DF) if r]; R = pd.DataFrame(rows); R["draw"] = d; allcalls.append(R)
    st = R.res.str.startswith("STOP"); w = R.ret > 0; cl = R.groupby("date").ret.sum() * 0.05; eq = 1.0; pk = 1.0; dd = 0.0
    for x in cl.values: eq *= (1 + x / 100); pk = max(pk, eq); dd = min(dd, eq / pk - 1)
    res.append(dict(calls=len(R), stopped=st.sum(), wins=w.sum(), losses=(~w).sum(), avg_win=R.ret[w].mean(), avg_loss=R.ret[~w].mean(), avg=R.ret.mean(), stop_pct=R.stop_pct.mean(), eq=500000 * eq, dd=dd * 100, gap=R.res.eq("STOP (gap)").sum()))
S = pd.DataFrame(res); A = pd.concat(allcalls); A.to_csv("calls_5min_stop_sim_calls.csv", index=False)
print(f"SIMULATED 5-MINUTE STOP ({S.calls.iloc[0]} nearest-expiry calls = 8 breakout trades x 3 indices, {len(S)} random draws) - average [min - max across draws]\n")
f = lambda c, fmt="{:.1f}": f"{fmt.format(S[c].mean())}  [{fmt.format(S[c].min())} - {fmt.format(S[c].max())}]"
print(f"  calls STOPPED OUT          : {f('stopped')} of {S.calls.iloc[0]}  ({100*S.stopped.mean()/S.calls.iloc[0]:.0f}%)   | of which at a gap-down open: {f('gap')}")
print(f"  WINS vs LOSSES             : {f('wins')} wins vs {f('losses')} losses  -> win rate {100*S.wins.mean()/S.calls.iloc[0]:.0f}%")
print(f"  average win / average loss : {f('avg_win', '{:+.1f}')}% / {f('avg_loss', '{:+.1f}')}%")
print(f"  average per call           : {f('avg', '{:+.1f}')}%   | avg stop distance {S.stop_pct.mean():.1f}% of the premium")
print(f"  Rs5 lakh, 5% of capital in premium per index per trade (15% total): Rs{S["eq"].mean():,.0f} (+{(S["eq"].mean()/5e5-1)*100:.1f}%)  [Rs{S["eq"].min():,.0f} - Rs{S["eq"].max():,.0f}] | worst fall {S.dd.mean():.1f}% [{S.dd.min():.1f}% - {S.dd.max():.1f}%]")
G = A.groupby(["date", "index"]).agg(res=("res", lambda x: x.value_counts().index[0]), stop_rate=("res", lambda x: 100 * x.str.startswith("STOP").mean()), avg_ret=("ret", "mean"), noStop=("noStop", "first")).round(1)
print("\nPer call (across the 20 draws): share of draws stopped, average return, and the no-stop return"); print(G.to_string())
