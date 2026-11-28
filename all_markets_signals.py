"""SAME signal study on ALL markets, last 10 years, DAILY: red-cloud entry from below; target = cloud top (RELAXED) or flat top (STRICT, >=10d flat); stop = previous candle's low (touch = stopped).
For each signal: FUTURES long (% move of the underlying, per Rs1 lakh notional) and a BOUGHT ATM CALL on the nearest MONTHLY expiry at least 7 days away (modelled: Black-Scholes, r=6.5%; IV = India VIX for Nifty, else 1.1 x trailing-20-day realised vol).
Option sold when the trade ends (or settles at expiry if it expires first). No costs. Futures are spot-based (no basis). Markets: indices, 48 Nifty stocks, FX, crypto, commodities."""
import numpy as np, pandas as pd, math, os, itertools
from ichi_daily_flat import rd, events
ncdf = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
def call(S, K, T, v, r=0.065):
    if T <= 1e-9: return max(S - K, 0.0)
    d1 = (math.log(S / K) + (r + v * v / 2) * T) / (v * math.sqrt(T)); return S * ncdf(d1) - K * math.exp(-r * T) * ncdf(d1 - v * math.sqrt(T))
EXP = []
for y in range(2015, 2028):
    for m in range(1, 13):
        last = pd.Timestamp(y, m, 1) + pd.offsets.MonthEnd(0); wd = 1 if last >= pd.Timestamp("2025-09-01") else 3
        EXP.append(last - pd.Timedelta(days=(last.weekday() - wd) % 7))
EXP = sorted(EXP)
def exp_after(d, mind=7):
    for e in EXP:
        if (e - d).days >= mind: return e
vix = pd.read_csv("indiavix.csv", index_col=0); vix.index = pd.to_datetime(vix.index.astype(str).str[:10]); vix = vix.Close[~vix.index.duplicated()] / 100
M = {}
for n, f in (("Nifty 50", "mk_nifty_50.csv"), ("Sensex", "mk_sensex.csv"), ("Bank Nifty", "mk_bank_nifty.csv")): M[("Indian index", n)] = rd(f)
S = pd.read_csv("stocks_daily.csv.gz", index_col=0, parse_dates=True)
for t, g in S.groupby("Ticker"): M[("Nifty stock", t)] = g[["Open", "High", "Low", "Close"]]
for n, f in (("EUR/USD", "eurusd"), ("GBP/USD", "gbpusd"), ("USD/JPY", "usdjpy"), ("AUD/USD", "audusd"), ("USD/CAD", "usdcad"), ("USD/CHF", "usdchf"), ("NZD/USD", "nzdusd"), ("EUR/JPY", "eurjpy"), ("GBP/JPY", "gbpjpy"), ("USD/INR", "usdinr"), ("EUR/INR", "eurinr"), ("GBP/INR", "gbpinr"), ("JPY/INR", "jpyinr")): M[("Forex", n)] = rd(f"mk_{f}.csv")
for n, f in (("Bitcoin", "d_btc.csv"), ("Ethereum", "d_eth.csv")): M[("Crypto", n)] = rd(f)
for n, f in (("Gold", "d_gold.csv"), ("Silver", "d_silver.csv"), ("Crude oil", "d_crude.csv")): M[("Commodity", n)] = rd(f)
def run(kw):
    rows = []
    for (grp, name), df in M.items():
        df = df.dropna(); df = df[~df.index.duplicated()]
        if len(df) < 400: continue
        ev = events(df, years=10, **kw)
        if ev.empty: continue
        rv = np.log(df.Close).diff().rolling(20).std().shift(1) * math.sqrt(252)
        for _, t in ev.iterrows():
            d0 = pd.Timestamp(t["date"]); i0 = df.index.get_loc(d0); d1 = df.index[i0 + int(t.days)]; S0 = t.entry; S1 = S0 * (1 + t.ret / 100); e = exp_after(d0)
            iv0 = vix.reindex(df.index).ffill().shift(1).loc[d0] if name == "Nifty 50" else rv.loc[d0] * 1.1; ivx = vix.reindex(df.index).ffill().shift(1).loc[min(d1, e) if min(d1, e) in df.index else d1] if name == "Nifty 50" else rv.loc[d1] * 1.1
            if not np.isfinite(iv0) or not np.isfinite(ivx) or iv0 <= 0: continue
            p0 = call(S0, S0, (e - d0).days / 365 + .1 / 365, iv0)
            p1 = call(S1, S0, max((e - d1).days, 0) / 365 + .5 / 365, ivx) if d1 <= e else call(df.Close.loc[:e].iloc[-1], S0, 0.0, ivx)
            rows.append(dict(group=grp, market=name, signal=d0.date(), result=t.res, days=int(t.days), move=t.ret, opt_pct=(p1 / p0 - 1) * 100))
    return pd.DataFrame(rows)
def table(T, key):
    g = T.groupby(key); w = lambda x: 100 * (x > 0).mean()
    return pd.DataFrame(dict(signals=g.size(), target_pct=g.result.apply(lambda x: 100 * (x == "target").mean()).round(0), avg_days=g.days.mean().round(1), avg_move_pct=g.move.mean().round(2), fut_win_pct=g.move.apply(w).round(0),
                             fut_Rs_per_1L=(g.move.sum() * 1000).round(0), opt_win_pct=g.opt_pct.apply(w).round(0), opt_avg_ret_pct=g.opt_pct.mean().round(0), opt_median_pct=g.opt_pct.median().round(0), opt_Rs_per_10k=(g.opt_pct.sum() * 100).round(0)))
if __name__ == "__main__":
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30); pd.set_option("display.max_rows", 200)
    for nm, kw in (("RELAXED (red cloud, target = cloud top)", dict(flat=1, red=True)), ("STRICT (red cloud + flat top >= 10 days)", dict(flat=10, red=True))):
        T = run(kw); T.to_csv(f"all_markets_{'relaxed' if kw['flat']==1 else 'strict'}.csv", index=False)
        print(f"\n################ {nm}: {len(T)} signals over {T.market.nunique()} markets ################")
        print("--- BY MARKET TYPE (fut: per Rs1 lakh per trade summed | option: Rs per Rs10,000 premium per trade summed) ---"); tt = table(T, "group"); print(tt.to_string())
        allr = table(T.assign(g="ALL"), "g"); print(allr.to_string(header=False))
        if kw["flat"] == 1:
            print("\n--- INDIAN INDICES / CRYPTO / COMMODITIES / FX detail ---"); print(table(T[T.group != "Nifty stock"], ["group", "market"]).to_string())
            st = table(T[T.group == "Nifty stock"], "market").sort_values("opt_avg_ret_pct", ascending=False); print("\n--- 48 NIFTY STOCKS: best 8 and worst 8 by avg option return (min 5 signals) ---"); st = st[st.signals >= 5]; print(pd.concat([st.head(8), st.tail(8)]).to_string())
            yr = T.assign(yr=pd.to_datetime(T.signal).dt.year).groupby("yr").agg(signals=("move", "size"), target_pct=("result", lambda x: round(100 * (x == "target").mean())), avg_move=("move", "mean"), opt_avg=("opt_pct", "mean")).round(1); print("\n--- BY YEAR (all markets) ---"); print(yr.to_string())
