"""Rs5 lakh, last 5 years (28-Nov-2021 -> today): trade EVERY red-cloud signal (target = cloud top, stop = previous candle's low) from the all-markets study.
Two ways: (A) FUTURES-STYLE long, unlevered: each trade uses a fixed % of current capital, return = the underlying's move (target/stop) less 0.1% round-trip cost. (B) BUY the ATM monthly call (modelled): premium = a fixed % of capital, return = modelled option return less 3 pts spread cost.
Max concurrent positions limited. Compounded. Signals are taken from the studied universe (today's Nifty stocks -> survivorship bias). Cash earns nothing. Option prices modelled."""
import numpy as np, pandas as pd
src = open("all_markets_signals.py").read().split('if __name__')[0].replace("signal=d0.date(),", "signal=d0.date(), exit=d1.date(),"); exec(src)
T = run(dict(flat=1, red=True)); T["signal"] = pd.to_datetime(T.signal); T["exit"] = pd.to_datetime(T.exit)
START = pd.Timestamp("2021-11-28"); T = T[T.signal >= START].sort_values("signal").reset_index(drop=True)
print(f"{len(T)} signals in {START.date()} -> now across {T.market.nunique()} markets | by group:", T.group.value_counts().to_dict())
def sim(df, ret_col, frac, maxpos, cost, cap=500000.0):
    cash = cap; open_ = []; log = []; peak = cap; dd = 0.0; wins = 0; n = 0
    for _, r in df.iterrows():
        for p in sorted([p for p in open_ if p["exit"] <= r.signal], key=lambda p: p["exit"]):               # close finished trades first
            cash += p["amt"] * (1 + p["ret"] / 100); open_.remove(p); n += 1; wins += p["ret"] > 0; eq = cash + sum(q["amt"] for q in open_); peak = max(peak, eq); dd = min(dd, eq / peak - 1)
        if len(open_) >= maxpos: continue
        eq = cash + sum(q["amt"] for q in open_); amt = min(frac * eq, cash)
        if amt <= 0: continue
        cash -= amt; open_.append(dict(amt=amt, ret=r[ret_col] - cost, exit=r.exit))
    for p in open_: cash += p["amt"] * (1 + p["ret"] / 100); n += 1; wins += p["ret"] > 0
    return cash, dd * 100, n, 100 * wins / max(n, 1)
scopes = {"Nifty 50 only": T[T.market == "Nifty 50"], "3 Indian indices": T[T.group == "Indian index"], "Indian stocks + indices": T[T.group.isin(["Indian index", "Nifty stock"])], "ALL 69 markets": T}
print(f"\n{'scope':26s} {'signals':>7s} | {'FUTURES-STYLE 10%/trade, max10':>40s} | {'FUTURES-STYLE 20%/trade, max5':>38s} | {'ATM CALLS 5% premium/trade, max10':>40s}")
for nm, S in scopes.items():
    a = sim(S, "move", .10, 10, 0.1); b = sim(S, "move", .20, 5, 0.1); c = sim(S, "opt_pct", .05, 10, 3.0)
    f = lambda x: f"Rs{x[0]:>10,.0f} ({(x[0]/5e5-1)*100:+4.0f}%) dd {x[1]:4.0f}% win {x[3]:2.0f}%"
    print(f"{nm:26s} {len(S):7d} | {f(a):>40s} | {f(b):>38s} | {f(c):>40s}")
# benchmarks
n50 = rd("mk_nifty_50.csv"); s0 = n50.Close[n50.index >= START].iloc[0]; s1 = n50.Close.iloc[-1]
st = pd.read_csv("stocks_daily.csv.gz", index_col=0, parse_dates=True); ew = np.mean([g.Close[g.index >= START].iloc[-1] / g.Close[g.index >= START].iloc[0] for _, g in st.groupby("Ticker")])
print(f"\nBenchmarks over the same 5 years: Rs5L in Nifty 50 index = Rs{5e5*s1/s0:,.0f} ({(s1/s0-1)*100:+.0f}%) | equal-weight 48 Nifty stocks (survivor list) = Rs{5e5*ew:,.0f} ({(ew-1)*100:+.0f}%)")
a = T[T.group.isin(["Indian index", "Nifty stock"])]; yr = a.assign(yr=a.signal.dt.year).groupby("yr").agg(signals=("move", "size"), target_pct=("result", lambda x: round(100 * (x == "target").mean())), avg_move=("move", "mean"), opt_avg=("opt_pct", "mean")).round(2); print("\nIndian signals by year:"); print(yr.to_string())
