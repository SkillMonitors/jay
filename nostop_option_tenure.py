"""NO STOP-LOSS. Each of Nifty 50 / Bank Nifty / Sensex, DAILY: a candle closes inside a RED cloud after closing below it (relaxed) [strict = flat top >= 10 days]. ENTER at that close; hold until the price TOUCHES the cloud top (target) - or 60 days if it never does.
What did a CALL OPTION (ATM at entry, MONTHLY expiries) make over that tenure? Variants: buy the NEAREST expiry (#1) and hold (settles at expiry if that comes first), #2, #3, and ROLL-NEAREST (roll to the next expiry when < 3 days remain, 2% cost per roll).
Options MODELLED (Black-Scholes, r 6.5%, India VIX for Nifty else 1.1 x 20d realised vol), 2-point spread cost on buy/sell. Spot index for the underlying move. Last 10 and 5 years."""
import numpy as np, pandas as pd, math
from ichi_daily_flat import rd
from all_markets_signals import call, EXP, vix
FILES = {"Nifty 50": "mk_nifty_50.csv", "Bank Nifty": "mk_bank_nifty.csv", "Sensex": "mk_sensex.csv"}; DF = {n: rd(f) for n, f in FILES.items()}
VX = vix.reindex(DF["Nifty 50"].index).ffill().shift(1); RV = {n: np.log(DF[n].Close).diff().rolling(20).std().shift(1) * math.sqrt(252) for n in DF}
iv_of = lambda n, ts: VX.loc[:ts].iloc[-1] if n == "Nifty 50" else RV[n].loc[:ts].iloc[-1] * 1.1
def signals(df, years, flat, maxb=60):
    m = lambda n: (df.High.rolling(n).max() + df.Low.rolling(n).min()) / 2; N = len(df); a = ((m(9) + m(26)) / 2).values; b = m(52).values
    Ap = np.full(N + 26, np.nan); Bp = Ap.copy(); Ap[26:] = a; Bp[26:] = b; ok = ~(np.isnan(Ap) | np.isnan(Bp)); top = np.where(ok, np.fmax(Ap, Bp), np.nan); bot = np.where(ok, np.fmin(Ap, Bp), np.nan)
    O, H, L, C = (df[c].values for c in ("Open", "High", "Low", "Close")); i = np.searchsorted(df.index.values, (df.index.max() - pd.DateOffset(years=years)).to_datetime64()); out = []
    while i < N - 2:
        i += 1
        if np.isnan(bot[i]) or np.isnan(bot[i-1]) or not (C[i-1] < bot[i-1] and bot[i] <= C[i] <= top[i] and Ap[i] < Bp[i]): continue
        win = top[i:i + flat]
        if np.isnan(win).any() or not np.all(win == win[0]): continue
        lvl = top[i]; e = C[i]
        if not e < lvl: continue
        res, k_end, px = "no touch (60d)", min(N - 1, i + maxb), C[min(N - 1, i + maxb)]
        for k in range(i + 1, min(N, i + maxb + 1)):
            if O[k] >= lvl: res, k_end, px = "TOUCHED", k, O[k]; break
            if H[k] >= lvl: res, k_end, px = "TOUCHED", k, lvl; break
        out.append(dict(d0=df.index[i], d1=df.index[k_end], S0=e, S1=px, level=lvl, res=res, days=k_end - i, move=(px / e - 1) * 100)); i = k_end
    return out
def leg(n, S0, K, e, d0, S1, d1, spread=2.0):
    iv0 = iv_of(n, d0); iv1 = iv_of(n, d1)
    if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: return None
    p0 = call(S0, K, (e - d0).days / 365 + .1 / 365, iv0); p1 = call(S1, K, max((e - d1).days, 0) / 365 + .5 / 365, iv1) if d1 <= e else call(DF[n].Close.loc[:e].iloc[-1], K, 0.0, iv1)
    return p0, p1
def opt(n, t, mode):
    S0, S1, d0, d1 = t["S0"], t["S1"], t["d0"], t["d1"]; es = [x for x in EXP if (x - d0).days >= 1]
    if mode in (1, 2, 3):
        r = leg(n, S0, S0, es[mode - 1], d0, S1, d1); return None if r is None else (r[1] / r[0] - 1) * 100 - 2.0
    mult = 1.0; cur_S = S0; cur_d = d0; e = es[0]; K = S0; first = True
    while True:
        roll_d = e - pd.Timedelta(days=3)
        if d1 <= roll_d or d1 <= cur_d:
            r = leg(n, cur_S, K, e, cur_d, S1, d1); 
            if r is None: return None
            mult *= (r[1] / r[0]) * (0.98 if first else 0.98) * (0.98); break
        rd_ = DF[n].index[DF[n].index <= roll_d][-1]; Sr = DF[n].Close.loc[rd_]
        if rd_ <= cur_d: rd_ = cur_d; Sr = cur_S
        r = leg(n, cur_S, K, e, cur_d, Sr, rd_)
        if r is None: return None
        mult *= (r[1] / r[0]) * 0.98 * 0.98; cur_S = Sr; K = Sr; cur_d = rd_; e = [x for x in EXP if (x - rd_).days >= 10][0]; first = False
        if len(DF[n].index[DF[n].index <= d1]) == 0: break
    return (mult - 1) * 100
rows = []
for flat in (1, 10):
    for n, df in DF.items():
        for t in signals(df, 10, flat):
            r = dict(flat="relaxed" if flat == 1 else "strict", index=n, d0=t["d0"].date(), days=t["days"], res=t["res"], move=t["move"])
            for mode in (1, 2, 3, "roll"): r[f"opt_{mode}"] = opt(n, t, mode)
            rows.append(r)
R = pd.DataFrame(rows); R["d0"] = pd.to_datetime(R.d0); R.to_csv("nostop_option_tenure.csv", index=False); END = DF["Nifty 50"].index[-1]
def tab(X, title):
    print(f"\n{title}: {len(X)} signals | touched the top {int((X.res=='TOUCHED').sum())} ({100*(X.res=='TOUCHED').mean():.0f}%) | no touch in 60 days {int((X.res!='TOUCHED').sum())}")
    T = X[X.res == "TOUCHED"]
    if len(T): print(f"  touched trades: avg {T.days.mean():.1f} trading days to touch (median {T.days.median():.0f}, longest {T.days.max()}) | avg underlying move {T.move.mean():+.2f}%")
    print(f"  {'call option':22s} | {'TOUCHED trades: avg / median / wins / worst / best':54s} | {'ALL signals (incl. no-touch)':36s} | Rs per Rs10,000 premium (touched, avg)")
    for k, lab in ((1, "#1 nearest, hold"), (2, "#2 next expiry"), (3, "#3 expiry"), ("roll", "roll the nearest")):
        c = f"opt_{k}"; t = T[c].dropna(); a = X[c].dropna()
        if len(t): print(f"  {lab:22s} | {t.mean():+7.1f}% /{t.median():+6.0f}% / {100*(t>0).mean():3.0f}% / {t.min():+5.0f}% / {t.max():+6.0f}%        | avg {a.mean():+6.1f}% wins {100*(a>0).mean():3.0f}% worst {a.min():+5.0f}% | Rs{t.mean()*100:,.0f}")
for flat in ("relaxed", "strict"):
    for yrs in (10, 5):
        X = R[(R.flat == flat) & (R.d0 >= END - pd.DateOffset(years=yrs))]; tab(X, f"{flat.upper()} signals, last {yrs} years, all 3 indices")
        if yrs == 10 and flat == "relaxed":
            for n in DF: tab(X[X["index"] == n], f"   {n}")
