"""BTC: how much can be LOST and WON on the 1.9% wide bull call spread (buy ATM call, sell call 1.9% above), strict flat-cloud setup. Weekly (Friday) expiry >= 10 days away, exit at cloud top else day 10. Modelled prices (Black-Scholes r 6.5%, vol = 1.1 x 20d realised vol); cost 2% of premiums. USD per 1 BTC and per Delta contract (0.001 BTC). Plus the same for Nifty in Rs, as a comparison."""
import numpy as np, pandas as pd, math
src = open("nostop_option_tenure.py").read().split("rows = []\nfor flat in (1, 10):")[0]; exec(src)
df = pd.read_csv("d_btc.csv", index_col=0, parse_dates=True)[["Open", "High", "Low", "Close"]].dropna(); rv = np.log(df.Close).diff().rolling(20).std().shift(1) * math.sqrt(365)
EXs = list(pd.date_range("2014-01-01", "2027-12-31", freq="W-FRI"))
def build(S0, d0, e, iv):
    K0, K1 = S0, S0 * 1.019; T0 = (e - d0).days / 365 + .1 / 365; a0, b0 = call(S0, K0, T0, iv), call(S0, K1, T0, iv); deb = a0 - b0; cost = 0.02 * (a0 + b0); return K0, K1, deb, cost
print("EXAMPLE TODAY'S SETUP (latest BTC close, vol = 1.1 x 20d realised):")
S0 = df.Close.iloc[-1]; d0 = df.index[-1]; iv = 1.1 * rv.iloc[-1]; e = [x for x in EXs if (x - d0).days >= 10][0]; K0, K1, deb, cost = build(S0, d0, e, iv)
w = K1 - K0; print(f"  BTC {S0:,.0f} | vol {100*iv:.0f}% | expiry {e.date()} | BUY {K0:,.0f} call / SELL {K1:,.0f} call (width ${w:,.0f})")
print(f"  you PAY (max LOSS) : ${deb+cost:,.0f} per 1 BTC  = ${(deb+cost)*0.001:,.2f} per Delta contract (0.001 BTC)  = {100*(deb+cost)/S0:.2f}% of the BTC price")
print(f"  MAX WIN (BTC above {K1:,.0f} at expiry or at the cloud top with little time left) : ${w-deb-cost:,.0f} per 1 BTC = ${(w-deb-cost)*0.001:,.2f} per contract  -> {100*(w-deb-cost)/(deb+cost):.0f}% of the premium")
print(f"  break-even at expiry: BTC {K0+deb+cost:,.0f} (+{100*(deb+cost)/S0:.2f}%)")
rows = []
for t in signals(df, 10, 10):
    i = df.index.get_loc(t["d0"]); u = dict(t)
    if t["days"] > 10: k = i + 10; u.update(d1=df.index[k], S1=df.Close.iloc[k], res="TIME EXIT", days=10)
    d0, d1, S0, S1 = u["d0"], u["d1"], u["S0"], u["S1"]; iv0 = 1.1 * rv.loc[:d0].iloc[-1]; iv1 = 1.1 * rv.loc[:d1].iloc[-1]; e = [x for x in EXs if (x - d0).days >= 10][0]
    if not (np.isfinite(iv0) and np.isfinite(iv1)): continue
    K0, K1, deb, cost = build(S0, d0, e, iv0)
    if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; v1 = call(S1, K0, T1, iv1) - call(S1, K1, T1, iv1)
    else: Ec = df.Close.loc[:e].iloc[-1]; v1 = max(Ec - K0, 0) - max(Ec - K1, 0)
    pl = v1 - deb - cost; rows.append(dict(signal=d0.date(), spot=S0, expiry=e.date(), touched=u["res"] == "TOUCHED", days=u["days"], paid=deb + cost, max_win=(K1 - K0) - deb - cost, pl=pl, ret=100 * pl / (deb + cost)))
R = pd.DataFrame(rows); w = R.pl > 0; pd.set_option("display.width", 250)
print(f"\nHISTORY (BTC, last 10 years, strict flat-cloud setups): {len(R)} trades | touched cloud top {int(R.touched.sum())} | WINS {int(w.sum())} / LOSSES {int((~w).sum())}")
print(f"  paid per trade: avg ${R.paid.mean():,.0f} per 1 BTC (${R.paid.mean()*0.001:,.2f} per contract) | max possible win avg ${R.max_win.mean():,.0f}")
print(f"  actual WIN : avg ${R.pl[w].mean():,.0f} per BTC (+{R.ret[w].mean():.0f}% of premium) | best ${R.pl.max():,.0f} (+{R.ret.max():.0f}%)")
print(f"  actual LOSS: avg ${R.pl[~w].mean():,.0f} per BTC ({R.ret[~w].mean():.0f}% of premium) | worst ${R.pl.min():,.0f} ({R.ret.min():.0f}%)")
print(f"  total ${R.pl.sum():,.0f} per 1 BTC over {len(R)} trades | avg {R.ret.mean():+.1f}% per trade")
print(R.round(1).to_string(index=False))
