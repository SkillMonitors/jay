#!/usr/bin/env python3
"""DAILY SCANNER - STRICT FLAT-CLOUD SETUP (run after the market close, e.g. 4 pm IST).
Setup: the latest DAILY candle closes INSIDE a RED Ichimoku cloud (9/26/52) after the previous candle closed BELOW it, and the cloud TOP is perfectly FLAT for the next >= 10 days. Target = the flat cloud top.
Trade plan printed for each hit (indices: Nifty 50, Bank Nifty, Sensex, Midcap 50; plus the stock list):
  BUY the ATM call, SELL the call ~1.9% above (wide bull call spread), expiry with >= 10 days left, EXIT when the price touches the cloud top, else CLOSE after 10 trading days.
Usage:  python3 scan_strict_flat.py [--back 3] [--no-stocks] [--charts]   (--charts saves Ichimoku chart PNGs of every hit and watchlist name into charts/)     (--back N also shows setups that appeared in the last N sessions)
Option premiums are MODEL estimates (Black-Scholes, 1.1 x 20-day realised vol) - check real quotes before trading. Data: Yahoo Finance (delayed, daily). This is a research tool, not advice; paper trade first."""
import sys, math, datetime as dt, calendar
import numpy as np, pandas as pd, yfinance as yf, os
from chart_links import tv_link, make_chart
BACK = int(sys.argv[sys.argv.index("--back") + 1]) if "--back" in sys.argv else 1; STOCKS = "--no-stocks" not in sys.argv; CHARTS = "--charts" in sys.argv; WIDTH = 0.019; MINDAYS = 10; HOLD = 10
IDX = {"Nifty 50": ("^NSEI", 50, 65, True), "Bank Nifty": ("^NSEBANK", 100, 30, False), "Sensex": ("^BSESN", 100, 20, False), "Nifty Midcap 50": ("^NSEMDCP50", 25, 120, False)}
def ncdf(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
def call(S, K, T, v, r=0.065):
    if T <= 1e-9: return max(S - K, 0.0)
    d1 = (math.log(S / K) + (r + v * v / 2) * T) / (v * math.sqrt(T)); return S * ncdf(d1) - K * math.exp(-r * T) * ncdf(d1 - v * math.sqrt(T))
def expiries(start, weekly):
    """Nifty weekly / others monthly. Weekday: Thursday, Tuesday from Sep 2025 (adjust below if NSE changes it)."""
    out = []; d = start
    for k in range(0, 120):
        x = start + dt.timedelta(days=k); wd = 1 if x >= dt.date(2025, 9, 1) else 3
        if weekly and x.weekday() == wd: out.append(x)
        if not weekly:
            last = calendar.monthrange(x.year, x.month)[1]; ld = dt.date(x.year, x.month, last)
            while ld.weekday() != wd: ld -= dt.timedelta(days=1)
            if x == ld: out.append(x)
    return out
def cloud(df):
    m = lambda n: (df.High.rolling(n).max() + df.Low.rolling(n).min()) / 2; N = len(df); a = ((m(9) + m(26)) / 2).values; b = m(52).values
    Ap = np.full(N + 26, np.nan); Bp = Ap.copy(); Ap[26:] = a; Bp[26:] = b; ok = ~(np.isnan(Ap) | np.isnan(Bp))
    return Ap, Bp, np.where(ok, np.fmax(Ap, Bp), np.nan), np.where(ok, np.fmin(Ap, Bp), np.nan)
def check(df, back):
    """Return (hits, state). hits = setups on the last `back` candles. state = current red-cloud / flat-top info for the watch column."""
    if len(df) < 120: return [], None
    Ap, Bp, top, bot = cloud(df); C = df.Close.values; N = len(df); hits = []
    for i in range(N - back, N):
        if i < 1 or np.isnan(bot[i]) or np.isnan(bot[i - 1]): continue
        win = top[i:i + 10]
        if np.isnan(win).any() or not np.all(win == win[0]): continue
        if C[i - 1] < bot[i - 1] and bot[i] <= C[i] <= top[i] and Ap[i] < Bp[i] and C[i] < top[i]: hits.append(i)
    j = N - 1; win = top[j:j + 10]; state = None
    if not np.isnan(bot[j]) and Ap[j] < Bp[j] and not np.isnan(win).any() and np.all(win == win[0]) and ((C[j] < bot[j] and 100 * (bot[j] / C[j] - 1) <= 6) or bot[j] <= C[j] < top[j]):   # BELOW a flat-top red cloud within 6% of entering it, or already INSIDE it
        state = dict(where=('INSIDE the cloud (entry already passed)' if C[j] >= bot[j] else 'BELOW the cloud'), top=top[j], bot=bot[j], close=C[j], dist_bottom=100 * (bot[j] / C[j] - 1), dist_top=100 * (top[j] / C[j] - 1))
    return hits, state
def plan(name, df, i, step, lot, weekly):
    Ap, Bp, top, bot = cloud(df); S0 = df.Close.iloc[i]; d0 = df.index[i].date(); target = top[i]
    rv = np.log(df.Close).diff().rolling(20).std().shift(0).iloc[i] * math.sqrt(252); iv = 1.1 * rv if np.isfinite(rv) else np.nan
    e = [x for x in expiries(d0, weekly) if (x - d0).days >= MINDAYS][0]; K0 = round(S0 / step) * step; K1 = max(round(S0 * (1 + WIDTH) / step) * step, K0 + step)
    T = (e - d0).days / 365; deb = call(S0, K0, T, iv) - call(S0, K1, T, iv) if np.isfinite(iv) else np.nan
    # exit date = 10 trading days after the signal (approximate with business days)
    exit_d = (pd.Timestamp(d0) + pd.offsets.BDay(HOLD)).date()
    return dict(name=name, signal_date=d0, days_ago=len(df) - 1 - i, close=round(S0, 2), target=round(target, 2), target_pct=round(100 * (target / S0 - 1), 2), buy_call=K0, sell_call=K1, expiry=e, est_pay_per_unit=round(deb, 2) if np.isfinite(deb) else None, est_pay_per_lot_Rs=round(deb * lot) if lot and np.isfinite(deb) else None, max_profit_per_lot_Rs=round(((K1 - K0) - deb) * lot) if lot and np.isfinite(deb) else None, time_exit_date=exit_d)
def get(sym):
    d = yf.download(sym, period="2y", interval="1d", progress=False, auto_adjust=False)
    if d is None or len(d) == 0: return None
    d.columns = [c[0] if isinstance(c, tuple) else c for c in d.columns]; return d[["Open", "High", "Low", "Close"]].dropna()
def stock_list():
    try: return sorted(pd.read_csv("stocks_daily.csv.gz", usecols=["Ticker"]).Ticker.unique())
    except Exception: return []
if __name__ == "__main__":
    out = []; watch = []; asof = None; DFS = {}
    if CHARTS: os.makedirs('charts', exist_ok=True)
    for name, (sym, step, lot, weekly) in IDX.items():
        df = get(sym)
        if df is None: print(f"  (no data for {name})"); continue
        asof = df.index[-1].date(); DFS[name] = df; hits, st = check(df, BACK)
        for i in hits: out.append(plan(name, df, i, step, lot, weekly))
        if st and not hits: watch.append((name, st))
    if STOCKS:
        for tk in stock_list():
            df = get(tk.replace("&", "%26") + ".NS") if False else get(tk + ".NS")
            if df is None: continue
            DFS[tk] = df; hits, st = check(df, BACK)
            for i in hits: out.append(plan(tk, df, i, 1.0 if df.Close.iloc[-1] < 500 else 5.0 if df.Close.iloc[-1] < 5000 else 10.0, None, False))
            if st and not hits: watch.append((tk, st))
    print(f"\nSTRICT FLAT-CLOUD SCAN | data up to {asof} | looking back {BACK} session(s)\n" + "=" * 100)
    if out:
        R = pd.DataFrame(out); pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30); print("SETUPS FOUND:"); print(R.to_string(index=False)); R.to_csv("scan_strict_flat_latest.csv", index=False)
        for r in out:
            print(f"\n>>> {r['name']}: closed {r['close']} inside the red cloud (signal {r['signal_date']}). Target = flat cloud top {r['target']} (+{r['target_pct']}%). Plan: BUY {r['buy_call']} call / SELL {r['sell_call']} call, expiry {r['expiry']}; exit at target, else close by {r['time_exit_date']}. Est. cost per lot Rs{r['est_pay_per_lot_Rs']}, max profit Rs{r['max_profit_per_lot_Rs']} (model)\n    TradingView: {tv_link(r['name'])}")
            if CHARTS: print(f"    chart image: {make_chart(r['name'], DFS[r['name']], 'charts/' + r['name'].replace(' ', '_') + '_setup.png', 'STRICT FLAT-CLOUD SETUP today')}")
    else: print("No new strict flat-cloud setups.")
    print("\nWATCHLIST (flat-top red cloud: BELOW it within 6% = could trigger soon; INSIDE it = entry already passed, price still short of the flat top):")
    for n, st_ in watch:
        print(f"  {n:16s} {st_['where']} | close {st_['close']:.2f} | cloud {st_['bot']:.2f}-{st_['top']:.2f} | cloud bottom {st_['dist_bottom']:+.1f}% from the close, flat top {st_['dist_top']:+.1f}% above the close\n      TradingView: {tv_link(n)}")
        if CHARTS: print(f"      chart image: {make_chart(n, DFS[n], 'charts/' + n.replace(' ', '_').replace('&', '_') + '_watch.png', 'WATCH: %s; flat top %+.1f%% from the close' % (st_['where'], st_['dist_top']))}")
    if not watch: print("  none")
