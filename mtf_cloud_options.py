"""MULTI-TIMEFRAME: (1) DAILY pattern - a daily candle closes inside a RED cloud after closing below it (relaxed signal).  (2) Within the next 10 trading days look at the 4-HOUR chart: the FIRST time a 4H candle
closes inside a RED 4H cloud after closing below it, BUY an ATM CALL on each of the next 3 expiries.  (3) EXIT when price TOUCHES the top of the 4H cloud (level fixed at entry).
Two exit variants: NO STOP (hold until the cloud top is touched, 40 bars max, or the option expires) and STOP = low of the previous 4H candle (touch = stopped).
Data: Indian indices ~2 yrs (4H built from 1h; Yahoo limit), Bitcoin/Ethereum ~5 yrs (Binance 1h -> 4H). Options MODELLED: Black-Scholes r=6.5%, IV = India VIX (Nifty) else 1.1 x 20-day realised vol, ATM at the 4H entry close; Nifty uses WEEKLY expiries, others MONTHLY. No costs."""
import numpy as np, pandas as pd, math
src = open("all_markets_signals.py").read().split("\nif __name__")[0]; exec(src)       # call(), EXP, vix, rd, events (daily)
from intraday_straddle import exs as WEEKLY
WEEKLY = sorted(WEEKLY)
def cloud(df):
    m = lambda n: (df.High.rolling(n).max() + df.Low.rolling(n).min()) / 2; N = len(df); a = ((m(9) + m(26)) / 2).values; b = m(52).values
    Ap = np.full(N + 26, np.nan); Bp = Ap.copy(); Ap[26:] = a; Bp[26:] = b; ok = ~(np.isnan(Ap) | np.isnan(Bp))
    return np.where(ok, np.fmax(Ap, Bp), np.nan), np.where(ok, np.fmin(Ap, Bp), np.nan), Ap, Bp
def first4h(df, cl, lo, hi):
    top, bot, Ap, Bp = cl; C, L = df.Close.values, df.Low.values
    for i in range(max(lo, 1), min(hi, len(df) - 2)):
        if np.isnan(bot[i]) or np.isnan(bot[i-1]): continue
        if C[i-1] < bot[i-1] and bot[i] <= C[i] <= top[i] and Ap[i] < Bp[i] and L[i-1] < C[i] < top[i]: return i
def sim(df, cl, i, use_stop, maxb=40):
    top = cl[0]; O, H, L, C = (df[c].values for c in ("Open", "High", "Low", "Close")); lvl = top[i]; stop = L[i-1] if use_stop else -1; N = len(df)
    for k in range(i + 1, min(N, i + maxb + 1)):
        if use_stop and O[k] <= stop: return k, O[k], "stop"
        if use_stop and L[k] <= stop: return k, stop, "stop"
        if O[k] >= lvl: return k, O[k], "target"
        if H[k] >= lvl: return k, lvl, "target"
    k = min(N - 1, i + maxb); return k, C[k], "timeout"
def run(name, daily, df4, kind, years):
    vx = vix.reindex(daily.index).ffill().shift(1); rv = np.log(daily.Close).diff().rolling(20).std().shift(1) * math.sqrt(252); lst = WEEKLY if name == "Nifty 50" else EXP
    cl = cloud(df4); idx = df4.index; evd = events(daily, years=years, flat=1, red=True); rows = []; ndaily = len(evd)
    for _, t in evd.iterrows():
        D = pd.Timestamp(t["date"]); lo = idx.searchsorted(D + pd.Timedelta(days=1)); hi = idx.searchsorted(D + pd.Timedelta(days=15))
        if lo >= len(idx) or idx[lo] < D + pd.Timedelta(days=1) - pd.Timedelta(hours=1): continue
        if idx[0] > D: continue
        i = first4h(df4, cl, lo, hi)
        if i is None: continue
        for use_stop in (False, True):
            k, px, res = sim(df4, cl, i, use_stop); d0 = idx[i].normalize(); d1 = idx[k].normalize(); S0 = df4.Close.iloc[i]; dref0 = daily.index[daily.index <= d0][-1]; dref1 = daily.index[daily.index <= d1][-1]
            iv0 = vx.loc[dref0] if name == "Nifty 50" else rv.loc[dref0] * 1.1; iv1 = vx.loc[dref1] if name == "Nifty 50" else rv.loc[dref1] * 1.1
            if not np.isfinite(iv0) or not np.isfinite(iv1) or iv0 <= 0: continue
            r = dict(market=name, kind=kind, daily_signal=D, entry4h=idx[i], use_stop=use_stop, res=res, bars=k - i, move=(px / S0 - 1) * 100)
            for n in (1, 2, 3):
                es = [e for e in lst if (e - d0).days >= 1]
                if len(es) < n: continue
                e = es[n - 1]
                if e > daily.index[-1] + pd.Timedelta(days=1): continue
                p0 = call(S0, S0, (e - d0).days / 365 + .1 / 365, iv0)
                p1 = call(px, S0, max((e - d1).days, 0) / 365 + .3 / 365, iv1) if d1 <= e else call(daily.Close.loc[:e].iloc[-1], S0, 0.0, iv1)
                r[f"opt{n}"] = (p1 / p0 - 1) * 100; r[f"dte{n}"] = (e - d0).days
            rows.append(r)
    return pd.DataFrame(rows, columns=rows[0].keys() if rows else ["market", "kind", "daily_signal", "entry4h", "use_stop", "res", "bars", "move"]), ndaily
def h4(path, offset=None, tz=False):
    d = pd.read_csv(path, index_col=0); d.index = pd.to_datetime(d.index.astype(str).str[:19]); d = d[~d.index.duplicated()]
    return d.resample("4h", **({"offset": offset} if offset else {})).agg({"Open": "first", "High": "max", "Low": "min", "Close": "last"}).dropna()
if __name__ == "__main__":
    jobs = [("Nifty 50", rd("mk_nifty_50.csv"), h4("ix1h_nifty_50.csv", "9h15min"), "Indian index", 3), ("Sensex", rd("mk_sensex.csv"), h4("ix1h_sensex.csv", "9h15min"), "Indian index", 3), ("Bank Nifty", rd("mk_bank_nifty.csv"), h4("ix1h_bank_nifty.csv", "9h15min"), "Indian index", 3),
            ("Bitcoin", rd("d_btc.csv"), h4("cx_btc_1h_5y.csv.gz"), "Crypto", 5), ("Ethereum", rd("d_eth.csv"), h4("cx_eth_1h_5y.csv.gz"), "Crypto", 5)]
    R = []; summ = []
    for name, daily, df4, kind, yrs in jobs:
        r, nd = run(name, daily, df4, kind, yrs); R.append(r); summ.append((name, nd, r[r.use_stop == False].shape[0], df4.index[0].date(), df4.index[-1].date()))
    A = pd.concat(R); A.to_csv("mtf_cloud_options_trades.csv", index=False)
    print("DAILY signals -> 4H confirmations found (within 10 trading days):"); [print(f"  {n:11s}: {nd:3d} daily signals in the 4H-data window -> {c:3d} with a 4H red-cloud entry | 4H data {a} -> {b}") for n, nd, c, a, b in summ]
    def show(S, title):
        print(f"\n{title}")
        for us, lab in ((False, "NO STOP (exit at 4H cloud-top touch)"), (True, "STOP = previous 4H candle's low")):
            X = S[S.use_stop == us]
            if X.empty: continue
            t = X[X.res == "target"]; s = X[X.res == "stop"]; o = X[X.res == "timeout"]
            print(f"  {lab}: {len(X)} trades | cloud top touched {len(t)} ({100*len(t)/len(X):.0f}%), stopped {len(s)}, timeout {len(o)} | avg bars {X.bars.mean():.1f} (4H bars) | avg underlying move {X.move.mean():+.2f}% (win {100*(X.move>0).mean():.0f}%)")
            for n in (1, 2, 3):
                v = X[f"opt{n}"].dropna()
                if len(v): print(f"      call on expiry #{n}: avg DTE {X[f'dte{n}'].mean():4.0f} | wins {100*(v>0).mean():3.0f}% | avg return on premium {v.mean():+6.1f}% | median {v.median():+5.0f}% | worst {v.min():+5.0f}% | best {v.max():+6.0f}%")
    show(A[A.kind == "Indian index"], "INDIAN INDICES combined (Nifty weekly expiries; Sensex & Bank Nifty monthly)")
    for n in ("Nifty 50", "Sensex", "Bank Nifty", "Bitcoin", "Ethereum"): show(A[A.market == n], n.upper())
    show(A[A.kind == "Crypto"], "CRYPTO combined")
