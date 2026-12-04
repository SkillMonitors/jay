"""COMBINED Rs 10 LAKH PORTFOLIO, last 10 years (Nifty 50, Bank Nifty, Sensex, Midcap 50; modelled option prices; lots assumed).
 SETUP 1  STRICT flat-cloud entry from below  -> bull call spread (ATM / +1.9%), expiry >= 10 days, exit at the cloud top else day 10.
 SETUP 2  KIJUN-DROP rebound: a day that closes >= 1% down AND crosses from above to below the Kijun (26-day midpoint) -> same bull call spread; target = that Kijun level; exit at touch else day 10.
 SETUP 3  TREND sleeve (no options): buy Nifty (ETF) when the daily close breaks ABOVE the cloud top, sell when Tenkan crosses below Kijun; Rs 4 lakh per trade, 0.1% round-trip cost.
 All money not in a trade earns 6% a year (liquid fund); money in the trend sleeve gives up that interest. Spread size = risk budget (1%, 2% or 5% of Rs 10 lakh) / max loss per lot, at least 1 lot. P&L is booked on the exit day. Benchmarks: buy-and-hold Nifty with all Rs 10 lakh, and 100% liquid fund."""
import numpy as np, pandas as pd, math
src = open("all_indices_wide_spread.py").read().split("for n in DF:\n    for flat, nm")[0]; exec(src)
CAP = 1_000_000; dates = DF["Nifty 50"].index; D0 = START
def kijun_events(df, th=1.0, maxd=10):
    K = ((df.High.rolling(26).max() + df.Low.rolling(26).min()) / 2).values; O, H, L, C = (df[c].values for c in ("Open", "High", "Low", "Close")); N = len(df); i = np.searchsorted(df.index.values, D0.to_datetime64()); out = []
    while i < N - 1:
        i += 1
        if np.isnan(K[i - 1]): continue
        if (C[i] / C[i - 1] - 1) * 100 <= -th and C[i - 1] >= K[i - 1] and C[i] < K[i - 1]:
            lvl = K[i - 1]; res, k_end, px = "TIME EXIT", min(N - 1, i + maxd), C[min(N - 1, i + maxd)]
            for k in range(i + 1, min(N, i + maxd + 1)):
                if O[k] >= lvl: res, k_end, px = "TOUCHED", k, O[k]; break
                if H[k] >= lvl: res, k_end, px = "TOUCHED", k, lvl; break
            out.append(dict(d0=df.index[i], d1=df.index[k_end], S0=C[i], S1=px, res=res, days=k_end - i)); i = k_end
    return out
def eval_spread(n, t, X=10):
    df = DF[n]; i = df.index.get_loc(t["d0"]); u = dict(t)
    if t["days"] > X: k = i + X; u.update(d1=df.index[k], S1=df.Close.iloc[k], res="TIME EXIT", days=X)
    d0, d1, S0, S1 = u["d0"], u["d1"], u["S0"], u["S1"]; lst = WEEKLY if n == "Nifty 50" else EXP; e = [x for x in lst if (x - d0).days >= 10][0]; st = STEP[n]; iv0, iv1 = iv_of(n, d0), iv_of(n, d1)
    if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: return None
    K0 = round(S0 / st) * st; K1 = max(round(S0 * 1.019 / st) * st, K0 + st); T0 = (e - d0).days / 365 + .1 / 365; a0, b0 = call(S0, K0, T0, iv0), call(S0, K1, T0, iv0)
    if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; a1, b1 = call(S1, K0, T1, iv1), call(S1, K1, T1, iv1)
    else: Ec = df.Close.loc[:e].iloc[-1]; a1, b1 = max(Ec - K0, 0.0), max(Ec - K1, 0.0)
    deb = a0 - b0; cost = 0.02 * (a0 + b0)
    if deb <= 0: return None
    return dict(index=n, d0=d0, d1=d1, risk_lot=(deb + cost) * LOT[n], pl_lot=((a1 - b1) - deb - cost) * LOT[n], touched=u["res"] == "TOUCHED")
T = []
for n in DF:
    for t in signals(DF[n], 10, 10):
        if t["d0"] >= D0:
            r = eval_spread(n, t); T.append(dict(setup="1 strict flat-cloud", **r)) if r else None
    for t in kijun_events(DF[n]):
        r = eval_spread(n, t); T.append(dict(setup="2 kijun-drop rebound", **r)) if r else None
T = pd.DataFrame(T); T.to_csv("combined_spread_trades.csv", index=False)
# trend sleeve on Nifty
nf = DF["Nifty 50"]; m = lambda k: (nf.High.rolling(k).max() + nf.Low.rolling(k).min()) / 2; tenk, kij = m(9).values, m(26).values; a = ((m(9) + m(26)) / 2).values; b = m(52).values; N = len(nf)
Ap = np.full(N + 26, np.nan); Bp = Ap.copy(); Ap[26:] = a; Bp[26:] = b; top = np.fmax(Ap, Bp)[:N]; C = nf.Close.values; i0 = nf.index.get_loc(nf.index[nf.index >= D0][0]); pos = None; trend = []
for i in range(i0, N):
    if pos is None:
        if not np.isnan(top[i]) and not np.isnan(top[i - 1]) and C[i] > top[i] and C[i - 1] <= top[i - 1]: pos = i
    elif tenk[i] < kij[i] and tenk[i - 1] >= kij[i - 1]: trend.append((pos, i)); pos = None
if pos is not None: trend.append((pos, N - 1))
tr = pd.DataFrame([dict(d0=nf.index[a], d1=nf.index[b], ret=100 * (C[b] / C[a] - 1) - 0.1) for a, b in trend]); print(f"TREND sleeve (Nifty, buy when the close breaks above the cloud, sell on Tenkan<Kijun): {len(tr)} trades, {int((tr.ret>0).sum())} wins, avg {tr.ret.mean():+.1f}%, total {tr.ret.sum():+.0f}%, worst {tr.ret.min():+.1f}%, avg hold {((tr.d1-tr.d0).dt.days).mean():.0f} days")
for s, g in T.groupby("setup"): print(f"{s}: {len(g)} spread trades | touched {int(g.touched.sum())} | wins {int((g.pl_lot>0).sum())} / losses {int((g.pl_lot<=0).sum())} | total per 1-lot Rs{g.pl_lot.sum():,.0f} | avg risk/lot Rs{g.risk_lot.mean():,.0f} | worst Rs{g.pl_lot.min():,.0f}")
def portfolio(bp, use=("1 strict flat-cloud", "2 kijun-drop rebound"), trend_on=True, trend_amt=400_000):
    idx = nf.index[nf.index >= D0]; liquid = CAP - (trend_amt if trend_on else 0); daily_liq = (1.06) ** (1 / 365) - 1; pnl = pd.Series(0.0, index=idx); extra = []
    X = T[T.setup.isin(use)].copy()
    for _, r in X.iterrows():
        lots = max(1, int(bp * CAP // r.risk_lot)); pnl.loc[r.d1] += r.pl_lot * lots; extra.append(dict(d1=r.d1, pnl=r.pl_lot * lots, risk=r.risk_lot * lots))
    eq = pd.Series(0.0, index=idx); cum = 0.0; Cl = nf.Close
    for d in idx:
        cum += pnl.loc[d]; liqv = CAP * 1.06 ** ((d - idx[0]).days / 365); tp = 0.0
        if trend_on:
            for a_, b_ in trend:
                da, db = nf.index[a_], nf.index[b_]
                if da <= d <= db: tp += trend_amt * (Cl.loc[d] / C[a_] - 1) - (trend_amt * 0.001 if d == db else 0) - trend_amt * 0.06 * (d - da).days / 365
                elif d > db: tp += trend_amt * (C[b_] / C[a_] - 1) - trend_amt * 0.001 - trend_amt * 0.06 * (db - da).days / 365
        eq.loc[d] = liqv + cum + tp
    return eq, X, pd.DataFrame(extra)
def summ(eq, name):
    yrs = (eq.index[-1] - eq.index[0]).days / 365; cagr = 100 * ((eq.iloc[-1] / CAP) ** (1 / yrs) - 1); dd = (eq / eq.cummax() - 1).min() * 100; ann = eq.groupby(eq.index.year).last(); ann = ann.pct_change(); ann.iloc[0] = ann.iloc[0] if False else eq.groupby(eq.index.year).last().iloc[0] / CAP - 1
    return f"{name:60s} end Rs{eq.iloc[-1]:>11,.0f} | CAGR {cagr:5.1f}% | max drawdown {dd:6.1f}% | worst year {100*ann.min():+5.1f}% | best year {100*ann.max():+5.1f}%"
print("\nRs 10 LAKH, 10 YEARS - equity at the end, CAGR, max drawdown (daily marked on trend sleeve; spreads booked on exit day)")
idx = nf.index[nf.index >= D0]; bh = CAP * nf.Close.loc[idx] / nf.Close.loc[idx].iloc[0]; liq = pd.Series([CAP * 1.06 ** ((d - idx[0]).days / 365) for d in idx], index=idx)
print(summ(bh, "BENCH: buy & hold Nifty, all Rs 10 lakh")); print(summ(liq, "BENCH: 100% liquid fund (6%)"))
for bp in (0.01, 0.02, 0.05):
    print(f"\n-- spread risk per trade {int(bp*100)}% (Rs{int(bp*CAP):,}) --")
    S1 = ("1 strict flat-cloud",); S12 = ("1 strict flat-cloud", "2 kijun-drop rebound")
    e, X, E = portfolio(bp, use=S1, trend_on=False); print(summ(e, "A) setup 1 only (strict flat-cloud spreads) + liquid fund")); print(f"     spreads alone: Rs{E.pnl.sum():,.0f} over {len(E)} trades | worst trade Rs{E.pnl.min():,.0f} ({100*E.pnl.min()/CAP:+.1f}%)")
    e, X, E = portfolio(bp, use=S1); print(summ(e, "C) setup 1 spreads + setup 3 Nifty trend sleeve (Rs 4L)"))
    e, X, E = portfolio(bp, use=S12, trend_on=False); print(summ(e, "B) setups 1 + 2 (adds the Kijun-drop spreads) + liquid fund - NOT recommended"))
e, X, E = portfolio(0.02, use=(), trend_on=True); print("\n" + summ(e, "D) trend sleeve only (Rs 4L) + liquid fund"))
e1, X1, E1 = portfolio(0.02, use=("1 strict flat-cloud",), trend_on=False); print("\nSPREAD P&L BY YEAR (2% risk, setup 1 only):", E1.groupby(E1.d1.dt.year).pnl.sum().round(0).astype(int).to_dict())
tt = tr.copy(); tt["pnl"] = tt.ret / 100 * 400000; print("TREND SLEEVE P&L BY YEAR (Rs 4L per trade):", tt.groupby(tt.d1.dt.year).pnl.sum().round(0).astype(int).to_dict())
