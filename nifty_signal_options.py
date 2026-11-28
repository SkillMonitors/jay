"""For every Nifty 50 daily signal (red cloud entered from below; target = cloud top / flat top; stop = previous candle's low) - what would FUTURES and the NEAREST-EXPIRY OPTIONS have made?
Futures: long 1 lot (65 qty) at the signal close, exit when the underlying hits target/stop (points x 65). Options: BUY the nearest-expiry (>= next day) ATM call, and a call 100 pts OTM, at the signal close; sell when the trade ends, or at expiry if it expires first.
OPTION PRICES ARE MODELLED (Black-Scholes, r=6.5%, India VIX prior close as IV) - no historical Nifty option quotes available. Cost = Rs0 unless stated. Spot-based futures (no basis/carry)."""
import numpy as np, pandas as pd, math
from ichi_daily_flat import rd, events
from intraday_straddle import exs
ncdf = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
def call(S, K, T, v, r=0.065):
    if T <= 1e-9: return max(S - K, 0.0)
    d1 = (math.log(S / K) + (r + v * v / 2) * T) / (v * math.sqrt(T)); return S * ncdf(d1) - K * math.exp(-r * T) * ncdf(d1 - v * math.sqrt(T))
df = rd("mk_nifty_50.csv"); vx = pd.read_csv("indiavix.csv", index_col=0); vx.index = pd.to_datetime(vx.index.astype(str).str[:10]); vx = vx.Close[~vx.index.duplicated()].reindex(df.index).ffill().shift(1) / 100
EX = sorted(exs); QTY = 65
def nxt_exp(d):
    for e in EX:
        if e > d: return e
def trades(kw):
    ev = events(df, **kw); rows = []
    for _, t in ev.iterrows():
        d0 = pd.Timestamp(t["date"]); i0 = df.index.get_loc(d0); d1 = df.index[i0 + int(t.days)]; S0 = t.entry; S1 = S0 * (1 + t.ret / 100); e = nxt_exp(d0); iv0, iv1 = vx.loc[d0], vx.loc[min(d1, e)]
        if np.isnan(iv0) or np.isnan(iv1): continue
        r = dict(signal=d0.date(), result=t.res, exit=d1.date(), days=int(t.days), nifty_move=t.ret, fut_pts=S1 - S0, fut_Rs=(S1 - S0) * QTY, expiry=e.date(), dte=(e - d0).days)
        for nm, off in (("ATM", 0), ("OTM100", 100)):
            K = round(S0 / 50) * 50 + off; p0 = call(S0, K, (e - d0).days / 365 + 0.1 / 365, iv0)
            p1 = call(S1, K, max((e - d1).days, 0) / 365 + 0.5 / 365, iv1) if d1 <= e else call(df.Close.loc[e], K, 0.0, iv1)
            r[f"{nm}_buy"], r[f"{nm}_sell"], r[f"{nm}_Rs"], r[f"{nm}_pct"] = p0, p1, (p1 - p0) * QTY, (p1 / p0 - 1) * 100
        rows.append(r)
    return pd.DataFrame(rows)
def summ(T, name):
    print(f"\n{name}: {len(T)} signals | targets {int((T.result=='target').sum())} / stops {int((T.result=='stop').sum())} / timeout {int((T.result=='timeout').sum())}")
    for lab, col, pc in (("Nifty move (underlying)", "nifty_move", None), ("FUTURES 1 lot", "fut_Rs", None), ("ATM CALL 1 lot", "ATM_Rs", "ATM_pct"), ("100-OTM CALL 1 lot", "OTM100_Rs", "OTM100_pct")):
        x = T[col]; w = x > 0; extra = f" | avg return on premium {T[pc].mean():+.0f}% (median {T[pc].median():+.0f}%)" if pc else ""
        unit = "%" if col == "nifty_move" else ""; tot = f"Rs{x.sum():>9,.0f}" if col != "nifty_move" else f"{x.sum():+.1f}%"
        print(f"  {lab:24s} wins {int(w.sum()):2d}/{len(T)} ({100*w.mean():3.0f}%) | total {tot} | avg per trade {x.mean():+8.1f}{unit if unit else ''} | best {x.max():+9.1f} worst {x.min():+9.1f}{extra}")
S = trades(dict(flat=10, red=True)); R = trades(dict(flat=1, red=True))
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print("=== NIFTY 50, last 10 years. Trade list - RELAXED signals (red cloud, target = cloud top). Rs per 1 lot (65 qty) ===")
print(R[["signal", "result", "days", "nifty_move", "fut_Rs", "expiry", "dte", "ATM_buy", "ATM_sell", "ATM_Rs", "ATM_pct", "OTM100_buy", "OTM100_sell", "OTM100_Rs"]].round(1).to_string(index=False))
summ(S, "STRICT (flat top) signals"); summ(R, "RELAXED signals")
for nm, T in (("strict", S), ("relaxed", R)): T.to_csv(f"nifty_signal_options_{nm}.csv", index=False)
print("\nBy outcome (relaxed): average ATM-call result"); print(R.groupby("result")[["nifty_move", "fut_Rs", "ATM_Rs", "ATM_pct", "OTM100_Rs"]].mean().round(1).to_string())
