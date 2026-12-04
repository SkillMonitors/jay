"""MIRROR SETUP, daily, last 5 years: a candle closes INSIDE a GREEN cloud (Senkou A above B) after the previous candle closed ABOVE it (price enters from the top). Target = the BOTTOM edge of the green cloud. Counted: how many times the price touches the bottom edge (within 60 trading days / 10 / 5), and how long it takes.
STRICT = the cloud BOTTOM is perfectly flat for the next >= 10 days; RELAXED = any green cloud. Markets: Nifty 50, Bank Nifty, Sensex, Midcap 50, the 48 stocks, USD/INR, EUR/USD, GBP/USD, USD/JPY, BTC, ETH. A touch = the daily low reaches the level (or the open gaps through it). One trade at a time per market (after a signal the scan resumes after its exit)."""
import numpy as np, pandas as pd
def green_signals(df, years, flat, maxb=60):
    m = lambda n: (df.High.rolling(n).max() + df.Low.rolling(n).min()) / 2; N = len(df); a = ((m(9) + m(26)) / 2).values; b = m(52).values
    Ap = np.full(N + 26, np.nan); Bp = Ap.copy(); Ap[26:] = a; Bp[26:] = b; ok = ~(np.isnan(Ap) | np.isnan(Bp)); top = np.where(ok, np.fmax(Ap, Bp), np.nan); bot = np.where(ok, np.fmin(Ap, Bp), np.nan)
    O, H, L, C = (df[c].values for c in ("Open", "High", "Low", "Close")); i = np.searchsorted(df.index.values, (df.index.max() - pd.DateOffset(years=years)).to_datetime64()); out = []
    while i < N - 2:
        i += 1
        if np.isnan(bot[i]) or np.isnan(top[i - 1]) or not (C[i - 1] > top[i - 1] and bot[i] <= C[i] <= top[i] and Ap[i] > Bp[i]): continue
        win = bot[i:i + flat]
        if np.isnan(win).any() or not np.all(win == win[0]): continue
        lvl = bot[i]; e = C[i]
        if not e > lvl: continue
        res, k_end = "no touch", min(N - 1, i + maxb)
        for k in range(i + 1, min(N, i + maxb + 1)):
            if O[k] <= lvl or L[k] <= lvl: res, k_end = "TOUCHED", k; break
        out.append(dict(d0=df.index[i], res=res, days=k_end - i, drop_pct=100 * (lvl / e - 1), worst_up=100 * (H[i + 1:k_end + 1].max() / e - 1) if k_end > i else 0)); i = k_end
    return out
F = {"Nifty 50": "mk_nifty_50.csv", "Bank Nifty": "mk_bank_nifty.csv", "Sensex": "mk_sensex.csv", "Nifty Midcap 50": "mk_midcap50.csv", "USD/INR": "mk_usdinr.csv", "EUR/USD": "mk_eurusd.csv", "GBP/USD": "mk_gbpusd.csv", "USD/JPY": "mk_usdjpy.csv", "BTC": "d_btc.csv", "ETH": "d_eth.csv"}
rows = []
def add(n, df):
    for flat, pat in ((10, "STRICT"), (1, "RELAXED")):
        for t in green_signals(df, 5, flat): rows.append(dict(market=n, pattern=pat, **t))
for n, f in F.items(): add(n, pd.read_csv(f, index_col=0, parse_dates=True)[["Open", "High", "Low", "Close"]].dropna())
S = pd.read_csv("stocks_daily.csv.gz", parse_dates=["Date"])
for tk, g in S.groupby("Ticker"):
    d = g.set_index("Date")[["Open", "High", "Low", "Close"]].dropna().sort_index()
    if len(d) > 400:
        for flat, pat in ((10, "STRICT"), (1, "RELAXED")):
            for t in green_signals(d, 5, flat): rows.append(dict(market="48 STOCKS", pattern=pat, ticker=tk, **t))
R = pd.DataFrame(rows); R["touched"] = R.res == "TOUCHED"; R.to_csv("green_cloud_touch_trades.csv", index=False); pd.set_option("display.width", 250)
for pat in ("STRICT", "RELAXED"):
    print(f"\n===== {pat} green-cloud entry from the TOP -> touch the cloud BOTTOM (last 5 years) =====")
    print(f"{'market':16s} | entries | touched (60d) | within 5d | within 10d | median days | avg days | avg fall to target | avg max rally first | never touched")
    for m in list(F) + ["48 STOCKS"]:
        Y = R[(R.pattern == pat) & (R.market == m)]
        if not len(Y): print(f"{m:16s} | none"); continue
        T = Y[Y.touched]; print(f"{m:16s} | {len(Y):6d}  | {len(T):4d} ({100*Y.touched.mean():3.0f}%)  | {int((Y.touched & (Y.days <= 5)).sum()):3d} ({100*(Y.touched & (Y.days <= 5)).mean():3.0f}%) | {int((Y.touched & (Y.days <= 10)).sum()):3d} ({100*(Y.touched & (Y.days <= 10)).mean():3.0f}%) | {T.days.median() if len(T) else float('nan'):6.0f}      | {T.days.mean() if len(T) else float('nan'):6.1f}   | {Y.drop_pct.mean():6.2f}%            | {Y.worst_up.mean():6.2f}%             | {int((~Y.touched).sum())}")
    Z = R[R.pattern == pat]; print(f"{'ALL MARKETS':16s} | {len(Z):6d}  | {int(Z.touched.sum()):4d} ({100*Z.touched.mean():3.0f}%)  | {int((Z.touched & (Z.days <= 5)).sum()):3d} ({100*(Z.touched & (Z.days <= 5)).mean():3.0f}%) | {int((Z.touched & (Z.days <= 10)).sum()):3d} ({100*(Z.touched & (Z.days <= 10)).mean():3.0f}%) | {Z[Z.touched].days.median():6.0f}      | {Z[Z.touched].days.mean():6.1f}   | {Z.drop_pct.mean():6.2f}%            | {Z.worst_up.mean():6.2f}%             | {int((~Z.touched).sum())}")
I = R[(R.pattern == "STRICT") & R.market.isin(["Nifty 50", "Bank Nifty", "Sensex", "Nifty Midcap 50"])].sort_values("d0"); I["date"] = I.d0.dt.strftime("%d-%b-%Y"); print("\nSTRICT entries on the 4 indices:"); print(I[["market", "date", "res", "days", "drop_pct"]].round(2).to_string(index=False))
