"""LIMITS (max loss / max win) and 10-YEAR HISTORY of the 1.9% WIDE BULL CALL SPREAD (buy ATM call, sell call 1.9% above) on the STRICT flat-cloud setup, for: USD forex pairs (EUR/USD, GBP/USD, USD/JPY, AUD/USD, NZD/USD, USD/CAD, USD/CHF, USD/INR), Gold (XAU/USD proxy = gold futures), Silver (XAG/USD proxy), BTC/USD, ETH/USD, and NIFTY 50 in rupees.
Expiry >= 10 days away (forex/metals month-end, crypto weekly Friday, Nifty weekly); exit at the flat cloud top else day 10. Modelled prices (Black-Scholes r 6.5%, vol = 1.1 x 20d realised; Nifty = India VIX); cost 2% of premiums. Max loss = premium paid; max win = width - premium (both per 1 unit; Nifty x 65 per lot)."""
import numpy as np, pandas as pd, math, calendar
src = open("nostop_option_tenure.py").read().split("rows = []\nfor flat in (1, 10):")[0]; exec(src)
from intraday_straddle import exs as WK
M = {"EUR/USD": ("mk_eurusd.csv", 252, "M", "EUR"), "GBP/USD": ("mk_gbpusd.csv", 252, "M", "GBP"), "USD/JPY": ("mk_usdjpy.csv", 252, "M", "JPY"), "AUD/USD": ("mk_audusd.csv", 252, "M", "AUD"), "NZD/USD": ("mk_nzdusd.csv", 252, "M", "NZD"), "USD/CAD": ("mk_usdcad.csv", 252, "M", "CAD"), "USD/CHF": ("mk_usdchf.csv", 252, "M", "CHF"), "USD/INR": ("mk_usdinr.csv", 252, "M", "INR"), "GOLD (XAU/USD proxy)": ("d_gold.csv", 252, "M", "USD/oz"), "SILVER (XAG/USD proxy)": ("d_silver.csv", 252, "M", "USD/oz"), "BTC/USD": ("d_btc.csv", 365, "W", "USD"), "ETH/USD": ("d_eth.csv", 365, "W", "USD")}
def exps(kind, a, b):
    if kind == "W": return list(pd.date_range(a, b, freq="W-FRI"))
    return [pd.Timestamp(y, m, calendar.monthrange(y, m)[1]) for y in range(a.year, b.year + 1) for m in range(1, 13)]
def legs(S0, d0, e, iv, K1=None):
    K0 = S0; K1 = S0 * 1.019; T0 = (e - d0).days / 365 + .1 / 365; a0, b0 = call(S0, K0, T0, iv), call(S0, K1, T0, iv); return K0, K1, a0 - b0, 0.02 * (a0 + b0)
def run(name, df, ivf, EXs, years=10):
    rows = []
    for t in signals(df, years, 10):
        i = df.index.get_loc(t["d0"]); u = dict(t)
        if t["days"] > 10: k = i + 10; u.update(d1=df.index[k], S1=df.Close.iloc[k], res="TIME EXIT", days=10)
        d0, d1, S0, S1 = u["d0"], u["d1"], u["S0"], u["S1"]; iv0, iv1 = ivf(d0), ivf(d1); e = [x for x in EXs if (x - d0).days >= 10][0]
        if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: continue
        K0, K1, deb, cost = legs(S0, d0, e, iv0)
        if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; v1 = call(S1, K0, T1, iv1) - call(S1, K1, T1, iv1)
        else: Ec = df.Close.loc[:e].iloc[-1]; v1 = max(Ec - K0, 0) - max(Ec - K1, 0)
        pl = v1 - deb - cost; rows.append(dict(market=name, signal=d0.date(), touched=u["res"] == "TOUCHED", paid_pct=100 * (deb + cost) / S0, maxwin_pct=100 * ((K1 - K0) - deb - cost) / S0, pl_pct_spot=100 * pl / S0, ret=100 * pl / (deb + cost), win=pl > 0))
    return rows
allr = []; today = []
for name, (f, ann, kind, ccy) in M.items():
    df = pd.read_csv(f, index_col=0, parse_dates=True)[["Open", "High", "Low", "Close"]].dropna(); rv = np.log(df.Close).diff().rolling(20).std().shift(1) * math.sqrt(ann); ivf = lambda d, rv=rv: 1.1 * rv.loc[:d].iloc[-1]; EXs = exps(kind, df.index[0], df.index[-1] + pd.Timedelta(days=60))
    allr += run(name, df, ivf, EXs); S0 = df.Close.iloc[-1]; d0 = df.index[-1]; e = [x for x in EXs if (x - d0).days >= 10][0]; K0, K1, deb, cost = legs(S0, d0, e, ivf(d0)); today.append(dict(market=name, spot=S0, buy=K0, sell=K1, expiry=e.date(), max_loss=deb + cost, max_win=(K1 - K0) - deb - cost, loss_pct=100 * (deb + cost) / S0, win_pct=100 * ((K1 - K0) - deb - cost) / S0))
R = pd.DataFrame(allr); R.to_csv("all_markets_limits_trades.csv", index=False); T = pd.DataFrame(today); pd.set_option("display.width", 250)
print("LIMITS ON A SPREAD OPENED AT THE LATEST CLOSE (per 1 unit of the price; % of price)\n")
fmt = lambda x: f"{x:,.4f}" if x < 10 else f"{x:,.2f}"
for r in today: print(f"  {r['market']:24s} price {fmt(r['spot']):>10s} | buy {fmt(r['buy']):>10s} / sell {fmt(r['sell']):>10s} | exp {r['expiry']} | MAX LOSS {fmt(r['max_loss']):>9s} ({r['loss_pct']:.2f}%) | MAX WIN {fmt(r['max_win']):>9s} ({r['win_pct']:.2f}%) | win/loss ratio {r['max_win']/r['max_loss']:.2f}")
u = [x for x in today if x["market"] == "USD/INR"][0]; print(f"\n  USD/INR per lot of $1,000: max loss Rs{u['max_loss']*1000:,.0f}, max win Rs{u['max_win']*1000:,.0f}")
print("\n10-YEAR HISTORY, STRICT flat-cloud setups (% of premium paid)\n")
print(f"{'market':24s} | trades | touched | WINS | LOSSES | win% | avg win | avg loss | best | worst | avg/trade")
for m in M:
    Y = R[R.market == m]
    if not len(Y): continue
    w = Y.win; print(f"{m:24s} | {len(Y):5d}  | {int(Y.touched.sum()):4d}    | {int(w.sum()):3d}  | {int((~w).sum()):4d}   | {100*w.mean():3.0f}% | {Y.ret[w].mean() if w.any() else 0:+6.0f}% | {Y.ret[~w].mean() if (~w).any() else 0:+6.0f}% | {Y.ret.max():+5.0f}% | {Y.ret.min():+5.0f}% | {Y.ret.mean():+6.1f}%")
w = R.win; print(f"{'ALL 12 MARKETS':24s} | {len(R):5d}  | {int(R.touched.sum()):4d}    | {int(w.sum()):3d}  | {int((~w).sum()):4d}   | {100*w.mean():3.0f}% | {R.ret[w].mean():+6.0f}% | {R.ret[~w].mean():+6.0f}% | {R.ret.max():+5.0f}% | {R.ret.min():+5.0f}% | {R.ret.mean():+6.1f}%")
# NIFTY in rupees
src2 = open("all_indices_wide_spread.py").read().split("for n in DF:\n    for flat, nm")[0]; exec(src2)
dn = DF["Nifty 50"]; d0 = dn.index[-1]; S0 = dn.Close.iloc[-1]; e = (d0 + pd.Timedelta(days=10)); e = e + pd.Timedelta(days=(1 - e.weekday()) % 7); st = 50; K0 = round(S0 / st) * st; K1 = round(S0 * 1.019 / st) * st; iv = iv_of("Nifty 50", d0)
T0 = (e - d0).days / 365 + .1 / 365; a0, b0 = call(S0, K0, T0, iv), call(S0, K1, T0, iv); deb = a0 - b0; cost = 0.02 * (a0 + b0)
print(f"\nNIFTY 50 (latest close {S0:,.0f} on {d0.date()}, weekly Tuesday expiry {e.date()}, IV {100*iv:.1f}%): BUY {K0} call / SELL {K1} call, width {K1-K0} points")
print(f"  per lot of 65: you PAY (max LOSS) Rs{(deb+cost)*65:,.0f} ({deb+cost:.0f} pts) | MAX WIN Rs{((K1-K0)-deb-cost)*65:,.0f} | win/loss ratio {((K1-K0)-deb-cost)/(deb+cost):.2f} | break-even at expiry {K0+deb+cost:,.0f}")
N = pd.read_csv("india_width_compare_trades.csv"); N = N[(N["index"] == "Nifty 50") & (N.pattern == "STRICT") & (N.width == 1.9)]
if len(N): w = N.P_L_Rs > 0; print(f"  HISTORY: {len(N)} strict setups in 10 years | WINS {int(w.sum())} / LOSSES {int((~w).sum())} | avg paid Rs{N.pay_Rs.mean():,.0f} | avg win Rs{N.P_L_Rs[w].mean():,.0f} | avg loss Rs{N.P_L_Rs[~w].mean():,.0f} | best Rs{N.P_L_Rs.max():,.0f} | worst Rs{N.P_L_Rs.min():,.0f} | total Rs{N.P_L_Rs.sum():,.0f}")
