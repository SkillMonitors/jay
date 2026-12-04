"""WHICH IDEA IS BEST ON DELTA EXCHANGE (BTC and ETH)? I read 'delta extent' as Delta Exchange. I could not connect to Delta (the network request was declined earlier), so this uses daily BTC/USD and ETH/USD history (Yahoo), 10 years where available, and models options with Black-Scholes. Fees 0.1% round trip on spot/perp trades; no funding costs; 1x (no leverage).
Strategies:  A) buy & hold;  B) TREND: long when the daily close breaks above the cloud top, exit when Tenkan crosses below Kijun;  C) STRICT flat-cloud setup -> long, exit at the cloud top else day 10;  D) same setup -> bull call spread ATM/+1.9% (weekly Friday expiry >= 10 days);  E) RELAXED red-cloud setup -> long, exit at cloud top else day 10."""
import numpy as np, pandas as pd, math
src = open("nostop_option_tenure.py").read().split("rows = []\nfor flat in (1, 10):")[0]; exec(src)
def yrs(eq): return (eq.index[-1] - eq.index[0]).days / 365
def stats(eq):
    r = eq.iloc[-1] / eq.iloc[0]; y = yrs(eq); return f"end x{r:5.2f} | CAGR {100*(r**(1/y)-1):6.1f}% | max drawdown {100*(eq/eq.cummax()-1).min():6.1f}%"
def trend(df):
    m = lambda k: (df.High.rolling(k).max() + df.Low.rolling(k).min()) / 2; tenk, kij = m(9).values, m(26).values; a = ((m(9) + m(26)) / 2).values; b = m(52).values; N = len(df); Ap = np.full(N + 26, np.nan); Bp = Ap.copy(); Ap[26:] = a; Bp[26:] = b; top = np.fmax(Ap, Bp)[:N]; C = df.Close.values
    eq = np.ones(N); pos = None; trades = []; cur = 1.0
    for i in range(1, N):
        if pos is not None: eq[i] = cur * C[i] / C[pos]
        else: eq[i] = cur
        if pos is None:
            if not np.isnan(top[i]) and not np.isnan(top[i - 1]) and C[i] > top[i] and C[i - 1] <= top[i - 1]: pos = i; cur = eq[i] * 0.9995; base = C[i]; eq[i] = cur; pos_val = cur
        elif tenk[i] < kij[i] and tenk[i - 1] >= kij[i - 1]:
            ret = C[i] / C[pos] - 1 - 0.001; trades.append(ret); cur = cur * C[i] / C[pos] * 0.9995; eq[i] = cur; pos = None
    return pd.Series(eq, index=df.index), trades
def setup_long(df, years, flat, X=10):
    eq = pd.Series(1.0, index=df.index); cur = 1.0; tr = []
    for t in signals(df, years, flat):
        i = df.index.get_loc(t["d0"]); u = dict(t)
        if t["days"] > X: k = i + X; u.update(d1=df.index[k], S1=df.Close.iloc[k], days=X)
        ret = u["S1"] / u["S0"] - 1 - 0.001; tr.append(dict(d0=t["d0"], d1=u["d1"], ret=ret, touched=t["res"] == "TOUCHED" and t["days"] <= X)); eq.loc[u["d1"]:] = cur * (1 + ret) if False else eq.loc[u["d1"]:]
    cur = 1.0; vals = {}
    for t in tr: cur *= (1 + t["ret"]); vals[t["d1"]] = cur
    s = pd.Series(vals).reindex(df.index).ffill().fillna(1.0); return s, tr
def spread(df, name, years, flat):
    ann = 365; rv = np.log(df.Close).diff().rolling(20).std().shift(1) * math.sqrt(ann); EXs = list(pd.date_range("2014-01-01", "2027-12-31", freq="W-FRI")); out = []
    for t in signals(df, years, flat):
        i = df.index.get_loc(t["d0"]); u = dict(t)
        if t["days"] > 10: k = i + 10; u.update(d1=df.index[k], S1=df.Close.iloc[k], days=10)
        d0, d1, S0, S1 = u["d0"], u["d1"], u["S0"], u["S1"]; iv0, iv1 = 1.1 * rv.loc[:d0].iloc[-1], 1.1 * rv.loc[:d1].iloc[-1]; e = [x for x in EXs if (x - d0).days >= 10][0]
        if not (np.isfinite(iv0) and np.isfinite(iv1)): continue
        K0, K1 = S0, S0 * 1.019; T0 = (e - d0).days / 365 + .1 / 365; a0, b0 = call(S0, K0, T0, iv0), call(S0, K1, T0, iv0)
        if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; v1 = call(S1, K0, T1, iv1) - call(S1, K1, T1, iv1)
        else: Ec = df.Close.loc[:e].iloc[-1]; v1 = max(Ec - K0, 0) - max(Ec - K1, 0)
        deb = a0 - b0 + 0.02 * (a0 + b0); out.append(dict(ret=(v1 - (a0 - b0) - 0.02 * (a0 + b0)) / deb, paid_pct=100 * deb / S0))
    return out
for name, f in (("BTC/USD", "d_btc.csv"), ("ETH/USD", "d_eth.csv")):
    df = pd.read_csv(f, index_col=0, parse_dates=True)[["Open", "High", "Low", "Close"]].dropna(); full_start = df.index[df.index >= df.index[-1] - pd.DateOffset(years=10)][0]
    print(f"\n################ {name} (daily, {full_start.date()} -> {df.index[-1].date()}) ################")
    d10 = df.loc[full_start:]; bh = d10.Close / d10.Close.iloc[0]; print(f"A) Buy & hold                                    : {stats(bh)}")
    eq, tr = trend(d10); w = [x for x in tr if x > 0]; print(f"B) TREND (breakout above cloud, exit Tenkan<Kijun): {stats(eq)} | {len(tr)} trades, {len(w)} wins, avg {100*np.mean(tr):+.1f}%, worst {100*min(tr):+.1f}%")
    for flat, lab in ((10, "C) STRICT flat-cloud setup, long, exit touch/day 10   "), (1, "E) RELAXED red-cloud setup, long, exit touch/day 10   ")):
        s, t = setup_long(df, 10, flat); R = pd.DataFrame(t); w = (R.ret > 0).sum(); print(f"{lab}: {len(R)} trades, {w} wins ({100*w/len(R):.0f}%), avg {100*R.ret.mean():+.2f}%, total compounded x{(1+R.ret).prod():.2f}, worst {100*R.ret.min():+.1f}%, touched cloud top within 10 days {int(R.touched.sum())}")
    sp = pd.DataFrame(spread(df, name, 10, 10)); w = (sp.ret > 0).sum(); print(f"D) STRICT setup, bull call spread ATM/+1.9% (weekly)  : {len(sp)} trades, {w} wins ({100*w/len(sp):.0f}%), avg {100*sp.ret.mean():+.1f}% of premium, worst {100*sp.ret.min():+.0f}%, best {100*sp.ret.max():+.0f}%")
    # last 5 years of the trend vs hold
    d5 = df.loc[df.index[-1] - pd.DateOffset(years=5):]; e5, t5 = trend(d5); b5 = d5.Close / d5.Close.iloc[0]; print(f"   last 5 years: buy&hold {stats(b5)}  ||  trend {stats(e5)}")
