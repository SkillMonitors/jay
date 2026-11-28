"""SAME PATTERN (daily red-cloud entry from below; ENTER at that close; NO STOP; EXIT when price TOUCHES the cloud top, else after 60 days), indices Nifty 50 / Bank Nifty / Sensex, last 10 and 5 years.
Offset = 200 points when Nifty is 21,000 = 0.95% of the price (same % on every index/year), strikes rounded to the index step. STRATEGIES (per one lot):
 1  Long CALL 200 above (OTM)                         [nearest expiry; also monthly]
 2a BULL CALL SPREAD: buy ATM call, sell call 200 above   [nearest; also monthly]
 2b BULL PUT SPREAD (as you described): SELL put 200 above, BUY the ATM put (credit)   [nearest; also monthly]
 3  MONTHLY expiry (nearest monthly >= 7 days): bull call spread, bull put spread, WIDE bull call spread (ATM / 400 above), CALL BUTTERFLY (buy ATM, sell 2 x +200, buy +400).
Nearest expiry = weekly for Nifty, monthly for Bank Nifty/Sensex. Return = P&L / capital at risk (debit, or width - credit for the put spread). Cost = 2% of the gross premium of the legs. Prices MODELLED (Black-Scholes r 6.5%, India VIX for Nifty else 1.1 x 20d realised vol). Lots: Nifty 65, Bank Nifty 30, Sensex 20 (check)."""
import numpy as np, pandas as pd, math
src = open("nostop_otm_trades.py").read().split("rows = []\nfor n, df in DF.items():")[0]; exec(src)
def put(S, K, T, v, r=0.065): c = call(S, K, T, v, r); return (c - S + K * math.exp(-r * T)) if T > 1e-9 else max(K - S, 0.0)
OFF = 200 / 21000
def val(n, kind, S, K, T, iv, e_close):
    if kind == "c": return call(S, K, T, iv) if T is not None else max(e_close - K, 0.0)
    return put(S, K, T, iv) if T is not None else max(K - e_close, 0.0)
def build(n, t, expiry):                                                      # returns dict(structure -> (legs list [(sign, kind, K)], risk_fn))
    S0 = t["S0"]; st = STEP[n]; K0 = round(S0 / st) * st; Ku = round(S0 * (1 + OFF) / st) * st; Kw = round(S0 * (1 + 2 * OFF) / st) * st
    return {"1 long call +200": [(+1, "c", Ku)], "2a bull call spread": [(+1, "c", K0), (-1, "c", Ku)], "2b bull put spread (sell put +200 / buy ATM put)": [(-1, "p", Ku), (+1, "p", K0)],
            "wide bull call spread (ATM / +400)": [(+1, "c", K0), (-1, "c", Kw)], "call butterfly (ATM, 2x +200, +400)": [(+1, "c", K0), (-2, "c", Ku), (+1, "c", Kw)]}, (K0, Ku, Kw)
def run_trade(n, t, structure, expiry_kind):
    d0, d1, S0, S1 = t["d0"], t["d1"], t["S0"], t["S1"]
    if expiry_kind == "nearest": lst = WEEKLY if n == "Nifty 50" else EXP; e = [x for x in lst if (x - d0).days >= 1][0]
    else: e = [x for x in EXP if (x - d0).days >= 7][0]
    iv0, iv1 = iv_of(n, d0), iv_of(n, d1)
    if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: return None
    legs = build(n, t, e)[0][structure]; Te0 = (e - d0).days / 365 + .1 / 365; Ecl = DF[n].Close.loc[:e].iloc[-1]
    T1 = (max((e - d1).days, 0) / 365 + .5 / 365) if d1 <= e else None
    v0 = sum(sg * (val(n, k, S0, K, Te0, iv0, None)) for sg, k, K in legs); gross = sum(abs(sg) * val(n, k, S0, K, Te0, iv0, None) for sg, k, K in legs)
    v1 = sum(sg * val(n, k, S1, K, T1, iv1, Ecl) for sg, k, K in legs); cost = 0.02 * gross
    Ks = sorted({K for _, _, K in legs}); width = (Ks[-1] - Ks[0]) if len(Ks) > 1 else None
    if structure.startswith("2b"): pl = (-v0) - (-v1) - cost; risk = max((Ks[1] - Ks[0]) - (-v0), 1e-6) if False else max(width - (-v0), 1e-6); pl = (-v0 + v1) - cost                  # credit received now minus cost to close (value signs: shorts negative)
    else: pl = v1 - v0 - cost; risk = max(v0, 1e-6)
    return dict(pl=pl * LOT[n], ret=pl / risk * 100, risk_rs=risk * LOT[n], v0=v0)
STRUCT = ["1 long call +200", "2a bull call spread", "2b bull put spread (sell put +200 / buy ATM put)", "wide bull call spread (ATM / +400)", "call butterfly (ATM, 2x +200, +400)"]
rows = []
for n, df in DF.items():
    for t in signals(df, 10, 1):
        for stn in STRUCT:
            for ek in ("nearest", "monthly"):
                r = run_trade(n, t, stn, ek)
                if r: rows.append(dict(index=n, d0=t["d0"], res=t["res"], structure=stn, expiry=ek, **r))
R = pd.DataFrame(rows); R.to_csv("strategies_compare_trades.csv", index=False); END = DF["Nifty 50"].index[-1]
def table(X, title):
    print(f"\n{title}")
    print(f"{'structure':50s} {'expiry':>8s} {'trades':>6s} {'win%':>5s} {'avg return on risk':>19s} {'median':>7s} {'best':>7s} {'worst':>7s} {'total Rs/lot':>13s} {'avg Rs/trade':>13s} {'avg risk Rs':>11s}")
    for stn in STRUCT:
        for ek in ("nearest", "monthly"):
            S = X[(X.structure == stn) & (X.expiry == ek)]
            if S.empty: continue
            print(f"{stn:50s} {ek:>8s} {len(S):6d} {100*(S.pl>0).mean():4.0f}% {S.ret.mean():+18.1f}% {S.ret.median():+6.0f}% {S.ret.max():+6.0f}% {S.ret.min():+6.0f}% {S.pl.sum():13,.0f} {S.pl.mean():13,.0f} {S.risk_rs.mean():11,.0f}")
for yrs in (10, 5):
    X = R[R.d0 >= END - pd.DateOffset(years=yrs)]
    table(X[X["index"] == "Nifty 50"], f"NIFTY 50 ONLY - last {yrs} years ({X[X['index']=='Nifty 50'].d0.nunique()} breakout trades; Rs per Nifty lot of 65)"); table(X, f"ALL 3 INDICES - last {yrs} years ({len(X[(X.structure==STRUCT[0])&(X.expiry=='nearest')])} trades; Rs per lot summed over each index's own lot)")
