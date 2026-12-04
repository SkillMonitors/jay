"""Nearest-expiry ATM CALLS on all three indices (Nifty 50 / Bank Nifty / Sensex) from the all-three-indices rule (buy all three at the first daily red-cloud breakout, exit all when the first touches its cloud top).
NEW: STOP = LOW of the PREVIOUS (last) short candle of the CALL's own price at entry. 5-minute history for the past does not exist (Yahoo: 60 days), so the main test uses the finest candles available, 1-HOUR (the last candle of the entry day, 15:15-15:30),
over ~2 years of hourly data; a real 5-minute check is added for the most recent trade. Stop touched (call low <= stop) -> exit at the stop (or at the open if it gaps below). Otherwise exit when the rule exits.
Option prices MODELLED (Black-Scholes, r 6.5%, India VIX for Nifty else 1.1 x 20d realised vol); nearest MONTHLY expiry >= 1 day; 2-point spread cost. Premium sizing shown per trade."""
import numpy as np, pandas as pd, math
src = open("index_all3_leverage.py").read().split("for yrs in (5, 10):")[0]; exec(src)
STEP = {"Nifty 50": 50, "Bank Nifty": 100, "Sensex": 100}
def load(f): d = pd.read_csv(f, index_col=0); d.index = pd.to_datetime(d.index.astype(str).str[:19]); return d[~d.index.duplicated()]
HR = {"Nifty 50": load("ix1h_nifty_50.csv"), "Bank Nifty": load("ix1h_bank_nifty.csv"), "Sensex": load("ix1h_sensex.csv")}
M5 = {"Nifty 50": load("m5_nifty.csv"), "Bank Nifty": load("m5_banknifty.csv"), "Sensex": load("m5_sensex.csv")}
def bar_end(idx, minutes): return pd.DatetimeIndex(np.minimum((idx + pd.Timedelta(minutes=minutes)).values, (idx.normalize() + pd.Timedelta(hours=15, minutes=30)).values))
def stopped_call(n, c, bars, minutes, k=1):
    p = c["pos"][n]; d0 = c["d0"]; S0 = p["entry"]; K = round(S0 / STEP[n]) * STEP[n]; e = [x for x in EXP if (x - d0).days >= 1][k - 1]; exp_dt = e + pd.Timedelta(hours=15, minutes=30)
    iv0 = iv_of(n, d0); iv1 = iv_of(n, p["xts"])
    if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: return None
    t_close = d0 + pd.Timedelta(hours=15, minutes=30); p0 = call(S0, K, (exp_dt - t_close).total_seconds() / (365 * 86400), iv0)
    day = bars[bars.index.normalize() == d0]
    if day.empty: return None
    last = day.iloc[-1]; lend = bar_end(day.index[[-1]], minutes)[0]; stop = call(last.Low, K, max((exp_dt - lend).total_seconds(), 0) / (365 * 86400), iv0)           # LOW of the previous (last) candle, as an option price
    if not (stop < p0): stop = p0 * 0.97                                                                                                                                  # guard: stop must sit below the entry
    after = bars[(bars.index > t_close) & (bars.index.normalize() <= p["xts"])]; ends = bar_end(after.index, minutes); res = "rule exit"; px = None
    for ts, e_, row in zip(after.index, ends, after.itertuples()):
        T = max((exp_dt - e_).total_seconds(), 0) / (365 * 86400); o = call(row.Open, K, T, iv0); l = call(row.Low, K, T, iv0)
        if o <= stop: res, px = "STOP (gap)", o; break
        if l <= stop: res, px = "STOP", stop; break
    if px is None:                                                                                      # rule exit at the end of the exit day
        px = call(p["exit"], K, max((e - p["xts"]).days, 0) / 365 + .5 / 365, iv1) if p["xts"] <= e else call(DF[n].Close.loc[:e].iloc[-1], K, 0.0, iv1)
    return dict(date=d0.date(), index=n, expiry=e.date(), p0=p0, stop=stop, stop_pct=(1 - stop / p0) * 100, res=res, ret=(px / p0 - 1) * 100 - 2.0, noStop=opt_ret(n, c, k))
def report(rows, title, size=0.05):
    R = pd.DataFrame([r for r in rows if r]); 
    if R.empty: print(f"\n{title}: no trades"); return R
    w = R.ret > 0; st = R.res.str.startswith("STOP")
    print(f"\n{title}: {len(R)} calls ({R.date.nunique()} breakout trades x 3 indices)")
    print(f"  STOPPED OUT {int(st.sum())} ({100*st.mean():.0f}%) | ran to the rule exit {int((~st).sum())} | WINS {int(w.sum())} ({100*w.mean():.0f}%) vs LOSSES {int((~w).sum())} -> win:loss = {w.sum()}:{(~w).sum()}")
    print(f"  avg win {R.ret[w].mean():+.1f}% | avg loss {R.ret[~w].mean():+.1f}% | avg per call {R.ret.mean():+.1f}% | median {R.ret.median():+.0f}% | best {R.ret.max():+.0f}% worst {R.ret.min():+.0f}% | avg stop distance {R.stop_pct.mean():.1f}% of the premium")
    ns = R.noStop.dropna(); print(f"  SAME calls with NO stop (rule exit only): avg {ns.mean():+.1f}% | wins {100*(ns>0).mean():.0f}% | worst {ns.min():+.0f}%")
    cl = R.groupby("date").ret.sum() * size; eq = 1.0; pk = 1.0; dd = 0.0
    for x in cl.values: eq *= (1 + x / 100); pk = max(pk, eq); dd = min(dd, eq / pk - 1)
    print(f"  Rs5 lakh, {int(size*100)}% of capital in premium per index per trade (15% total), reinvested: Rs{500000*eq:,.0f} ({(eq-1)*100:+.1f}%) | worst fall {dd*100:.1f}%"); return R
since = pd.Timestamp("2023-12-20"); C = [c for c in run(end - pd.DateOffset(years=5)) if c["d0"] >= since and c["d0"] <= end - pd.Timedelta(days=2)]
R1 = report([stopped_call(n, c, HR[n], 60) for c in C for n in DF], f"A) HOURLY candles ({since.date()} -> {end.date()}): nearest-expiry ATM calls, stop = low of the LAST hourly candle before entry")
if not R1.empty: R1.to_csv("calls_prev_candle_stop_hourly.csv", index=False); print(R1[["date", "index", "res", "stop_pct", "ret", "noStop"]].round(1).to_string(index=False))
C5 = [c for c in C if c["d0"] >= M5["Nifty 50"].index[0].normalize()]
print(f"\nB) REAL 5-MINUTE candles (last ~60 days): breakout trades inside the window: {len(C5)}")
if C5: report([stopped_call(n, c, M5[n], 5) for c in C5 for n in DF], "   5-minute stop")
