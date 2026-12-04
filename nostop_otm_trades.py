"""NO STOP-LOSS trade list + 10-year result, buying an OUT-OF-THE-MONEY CALL: strike = signal price + 1.43% (= 300 points when Nifty is 21,000, i.e. 21,000 -> 21,300), rounded to the strike step (Nifty 50, Bank Nifty & Sensex 100).
Each index: DAILY red-cloud entry from below (relaxed signal); ENTER at that close; EXIT when the price TOUCHES the cloud top (else after 60 days). Expiry = the NEAREST one after entry: weekly for Nifty (monthly before 2019), monthly for Bank Nifty & Sensex.
Premiums MODELLED (Black-Scholes, r 6.5%, India VIX for Nifty else 1.1 x 20d realised vol). Cost = 2% of the premium. Rs per ONE LOT using today's lot sizes (Nifty 65, Bank Nifty 30, Sensex 20 - please check; old years had different lots). Fixed-300-point Nifty version shown as a check."""
import numpy as np, pandas as pd, math
src = open("nostop_option_tenure.py").read().split("rows = []\nfor flat in (1, 10):")[0]; exec(src)             # signals(), iv_of, DF, call, EXP
from intraday_straddle import exs as WEEKLY
WEEKLY = sorted(WEEKLY); STEP = {"Nifty 50": 50, "Bank Nifty": 100, "Sensex": 100}; LOT = {"Nifty 50": 65, "Bank Nifty": 30, "Sensex": 20}
def option(n, t, offset_pct=None, offset_pts=None, expiry_no=1):
    d0, d1, S0, S1 = t["d0"], t["d1"], t["S0"], t["S1"]; lst = WEEKLY if n == "Nifty 50" else EXP; e = [x for x in lst if (x - d0).days >= 1][expiry_no - 1]
    K = round((S0 + (offset_pts if offset_pts is not None else S0 * offset_pct)) / STEP[n]) * STEP[n]; iv0 = iv_of(n, d0); iv1 = iv_of(n, d1)
    if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: return None
    p0 = call(S0, K, (e - d0).days / 365 + .1 / 365, iv0); p1 = call(S1, K, max((e - d1).days, 0) / 365 + .5 / 365, iv1) if d1 <= e else max(DF[n].Close.loc[:e].iloc[-1] - K, 0.0)
    return dict(strike=K, expiry=e.date(), p0=p0, p1=p1, expired_first=bool(d1 > e), pl=((p1 - p0) - 0.02 * p0) * LOT[n], pct=((p1 / p0) - 1) * 100 - 2.0)
rows = []
for n, df in DF.items():
    for t in signals(df, 10, 1):
        o = option(n, t, offset_pct=300 / 21000); a = option(n, t, offset_pct=0.0)
        if o is None or a is None: continue
        r = dict(index=n, signal=t["d0"].date(), spot=round(t["S0"]), days=t["days"], result=t["res"], nifty_move=t["move"], **{k: v for k, v in o.items()}, atm_pct=a["pct"], atm_pl=a["pl"])
        if n == "Nifty 50":
            f = option(n, t, offset_pts=300); r["fixed300_pct"] = f["pct"] if f else np.nan
        rows.append(r)
R = pd.DataFrame(rows); R["signal"] = pd.to_datetime(R.signal); R.to_csv("nostop_otm_trades.csv", index=False); END = DF["Nifty 50"].index[-1]
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
def summary(X, title):
    T = X[X.result == "TOUCHED"]; print(f"\n{title}: {len(X)} trades | touched {len(T)} ({100*len(T)/len(X):.0f}%) | avg days to touch {T.days.mean():.1f}")
    for lab, S in (("touched trades", T), ("ALL trades", X)):
        print(f"  OTM call (+1.43%), {lab:14s}: avg {S.pct.mean():+6.1f}% | median {S.pct.median():+5.0f}% | wins {100*(S.pct>0).mean():3.0f}% | best {S.pct.max():+6.0f}% worst {S.pct.min():+5.0f}% | Rs per lot: total {S.pl.sum():>9,.0f} avg {S.pl.mean():>7,.0f} | (ATM call for comparison: avg {S.atm_pct.mean():+6.1f}%, Rs total {S.atm_pl.sum():>9,.0f})")
last5 = R[R.signal >= END - pd.DateOffset(years=5)].copy()
print("TRADE LIST - last 5 years (OTM call +1.43%, per ONE lot)"); L = last5.assign(date=last5.signal.dt.strftime("%d-%b-%Y"), entry_Rs=(last5.p0 * last5.index.map(LOT)).round(0) if False else 0)
L = last5.copy(); L["lot"] = L["index"].map(LOT); L["entry_Rs_lot"] = (L.p0 * L.lot).round(0); L["exit_Rs_lot"] = (L.p1 * L.lot).round(0); L["date"] = L.signal.dt.strftime("%d-%b-%y")
print(L[["date", "index", "spot", "strike", "expiry", "days", "result", "p0", "p1", "entry_Rs_lot", "exit_Rs_lot", "pl", "pct"]].rename(columns={"p0": "buy_pts", "p1": "sell_pts", "pl": "P&L_Rs_lot", "pct": "return_%"}).round(1).to_string(index=False))
summary(last5, "LAST 5 YEARS"); summary(R, "LAST 10 YEARS")
for n in DF: summary(R[R["index"] == n], f"   {n} (10y)")
N = R[R["index"] == "Nifty 50"]; print(f"\nNifty 50, 10y, touched trades: +1.43% OTM avg {N[N.result=='TOUCHED'].pct.mean():+.1f}% | FIXED +300 points avg {N[N.result=='TOUCHED'].fixed300_pct.mean():+.1f}% | ATM avg {N[N.result=='TOUCHED'].atm_pct.mean():+.1f}%")
by = R.assign(yr=R.signal.dt.year).groupby("yr").agg(trades=("pct", "size"), touched=("result", lambda x: int((x == "TOUCHED").sum())), avg_return=("pct", "mean"), total_Rs_lot=("pl", "sum")).round(0); print("\nBy year (all 3 indices, OTM call):"); print(by.to_string())
