"""SETUP AND BREAKOUT DATES, last 5 years. STRICT flat-cloud setup = daily candle closes inside a red cloud (after closing below it) with the cloud top flat >= 10 days. The setup is confirmed at the DAILY CLOSE (NSE cash close 15:30 IST).
'Touch' = the day the price first reaches the flat cloud top (the breakout/target), within 60 days. Time of day of the touch comes from REAL hourly candles, which exist only from Dec 2023 (older touches: date only, daily data). Also lists the Nifty TREND breakouts (daily close above the cloud top)."""
import numpy as np, pandas as pd
src = open("all_indices_wide_spread.py").read().split("for n in DF:\n    for flat, nm")[0]; exec(src)
HR = {"Nifty 50": "ix1h_nifty_50.csv", "Bank Nifty": "ix1h_bank_nifty.csv", "Sensex": "ix1h_sensex.csv"}; hr = {}
for n, f in HR.items(): h = pd.read_csv(f, index_col=0); h.index = pd.to_datetime(h.index.astype(str).str[:19]); hr[n] = h
END5 = DF["Nifty 50"].index[-1] - pd.DateOffset(years=5); rows = []
for n in DF:
    for t in signals(DF[n], 5, 10):
        lvl = t["level"]; tt = ""
        if t["res"] == "TOUCHED" and n in hr and t["d1"] >= pd.Timestamp("2023-12-08"):
            h = hr[n]; seg = h[(h.index.normalize() >= t["d1"].normalize())]; hit = seg[seg.iloc[:, 1] >= lvl] if seg.shape[1] > 1 else seg
            cols = [c for c in h.columns]; hi = h.columns[1] if len(cols) > 1 else None
            if hi is not None: hit = seg[seg[hi] >= lvl]; tt = hit.index[0].strftime("%H:%M") if len(hit) else ""
        rows.append(dict(index=n, setup_date=t["d0"].strftime("%a %d-%b-%Y"), setup_time="15:30 (daily close)", close=round(t["S0"]), flat_cloud_top=round(lvl), target_pct=round(100 * (lvl / t["S0"] - 1), 2), touch_date=t["d1"].strftime("%a %d-%b-%Y") if t["res"] == "TOUCHED" else "no touch in 60 days", touch_time=tt or ("n/a (older than hourly data)" if t["res"] == "TOUCHED" else ""), days_to_touch=t["days"] if t["res"] == "TOUCHED" else "", touch_price=round(t["S1"]) if t["res"] == "TOUCHED" else ""))
R = pd.DataFrame(rows).sort_values("setup_date", key=lambda s: pd.to_datetime(s.str[4:])); R.to_csv("setup_dates_5y.csv", index=False); pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 40)
for n in DF:
    Y = R[R["index"] == n].drop(columns="index"); print(f"\n=== {n}: {len(Y)} strict flat-cloud setups in the last 5 years ==="); print(Y.to_string(index=False))
# Nifty trend breakouts
nf = DF["Nifty 50"]; m = lambda k: (nf.High.rolling(k).max() + nf.Low.rolling(k).min()) / 2; tenk, kij = m(9).values, m(26).values; a = ((m(9) + m(26)) / 2).values; b = m(52).values; N = len(nf)
Ap = np.full(N + 26, np.nan); Bp = Ap.copy(); Ap[26:] = a; Bp[26:] = b; top = np.fmax(Ap, Bp)[:N]; C = nf.Close.values; i0 = nf.index.get_loc(nf.index[nf.index >= END5][0]); pos = None; tr = []
for i in range(i0, N):
    if pos is None:
        if not np.isnan(top[i]) and not np.isnan(top[i - 1]) and C[i] > top[i] and C[i - 1] <= top[i - 1]: pos = i
    elif tenk[i] < kij[i] and tenk[i - 1] >= kij[i - 1]: tr.append((pos, i)); pos = None
if pos is not None: tr.append((pos, N - 1, "OPEN"))
print("\n=== NIFTY TREND BREAKOUTS (close above the cloud top, 15:30 daily close) -> exit when Tenkan crosses below Kijun ===")
print(f"{'breakout date':16s} {'close':>7s} {'cloud top':>9s} | {'exit date':16s} {'exit close':>10s} {'days':>5s} {'return':>7s}")
for t in tr:
    a_, b_ = t[0], t[1]; st = " (still open)" if len(t) > 2 else ""; print(f"{nf.index[a_].strftime('%a %d-%b-%Y'):16s} {C[a_]:7,.0f} {top[a_]:9,.0f} | {nf.index[b_].strftime('%a %d-%b-%Y'):16s} {C[b_]:10,.0f} {(nf.index[b_]-nf.index[a_]).days:5d} {100*(C[b_]/C[a_]-1):+6.1f}%{st}")
