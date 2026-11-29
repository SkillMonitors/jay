"""BULL PUT SPREAD at the strict flat-cloud setup: SELL the put 3% ABOVE the price (in the money) + BUY the AT-THE-MONEY put. Credit spread: max profit = credit (if price ends above the sold strike), max loss = width - credit (if below the bought strike).
(Same payoff as the 3%-wide bull call spread ATM / +3%, by put-call parity - that is the structure in your screenshot.)
Part 1: your screenshot's real Nifty prices (25,607, expiry 1 Dec) vs my model, and the spread priced both ways.  Part 2: model examples for each index.  Part 3: 10-year backtest on the strict setups, Nifty 50 / Bank Nifty / Sensex / Midcap 50, expiry >= 10 days, exit at the flat cloud top else day 10.
Modelled (Black-Scholes r 6.5%, Nifty IV = India VIX, others 1.1 x 20d realised vol); cost 2% of premiums; Rs per lot (assumed lots Nifty 65, Bank Nifty 30, Sensex 20, Midcap 120)."""
import numpy as np, pandas as pd, math
src = open("all_indices_wide_spread.py").read().split("for n in DF:\n    for flat, nm")[0]; exec(src)
put = lambda S, K, T, v: call(S, K, T, v) - S + K * math.exp(-0.065 * T) if T > 1e-9 else max(K - S, 0.0)
print("PART 1 - YOUR SCREENSHOT (Nifty 25,607.20, expiry 1 Dec, 65 per lot)")
S = 25607.2; T = 4 / 365 + .1 / 365
for K, ltp, iv in ((25450, 89.70, .138), (25600, 158.25, .142), (26000, 454.10, .158)): print(f"   {K} PUT: screenshot LTP {ltp:7.2f} | model at the screenshot IV {put(S, K, T, iv):7.2f}")
K_hi = round(S * 1.03 / 50) * 50; K_at = 25600; iv_hi = .163; p_hi = put(S, K_hi, T, iv_hi); p_at = 158.25
cred = p_hi - p_at; w = K_hi - K_at
print(f"\n   BULL PUT SPREAD: SELL {K_hi} put (3% above, est. {p_hi:,.0f} - the screenshot stops at 26,000 so this strike is MODELLED at IV {iv_hi*100:.1f}%) + BUY 25,600 put (158.25, real)")
print(f"   credit about {cred:,.0f} pts = Rs{cred*65:,.0f} per lot (this is also the MAX PROFIT) | width {w} pts = Rs{w*65:,.0f} | MAX LOSS about Rs{(w-cred)*65:,.0f} | break-even at expiry {K_hi - cred:,.0f}")
print(f"   MAX PROFIT if Nifty ends ABOVE {K_hi:,} (+3.1%); MAX LOSS if Nifty ends BELOW 25,600 (-0.03%); in between the profit falls 1 point per 1 point Nifty drops. Reward/risk {cred/(w-cred):.1f} : 1")
print(f"   Compare your screenshot's bull call spread 25,450/26,000: max profit +23,686, max loss -12,064, reward/risk ~2. This structure needs a +3% rise to earn its full credit and risks little if the market is flat.")
print("\nPART 2 - MODEL EXAMPLES at the latest stored close (expiry >= 10 days away)")
for n in DF:
    df = DF[n]; d0 = df.index[-1]; S0 = df.Close.iloc[-1]; st = STEP[n]; lst = WEEKLY if n == "Nifty 50" else EXP; e = [x for x in lst if (x - d0).days >= 10]
    if not e: e = [d0 + pd.Timedelta(days=14)]
    e = e[0]; Kh = round(S0 * 1.03 / st) * st; Ka = round(S0 / st) * st; iv = iv_of(n, d0); T0 = (e - d0).days / 365 + .1 / 365; ph, pa = put(S0, Kh, T0, iv), put(S0, Ka, T0, iv); c = ph - pa; cost = 0.02 * (ph + pa)
    print(f"   {n:16s} {S0:>9,.0f} | SELL {Kh} put @ {ph:,.1f} / BUY {Ka} put @ {pa:,.1f} | credit {c:,.1f} (Rs{(c-cost)*LOT[n]:,.0f}) | max profit Rs{(c-cost)*LOT[n]:,.0f} | max loss Rs{((Kh-Ka)-c+cost)*LOT[n]:,.0f} | expiry {e.date()}")
print("\nPART 3 - 10-YEAR BACKTEST, strict flat-cloud setups")
rows = []
for n in DF:
    lst = WEEKLY if n == "Nifty 50" else EXP; st = STEP[n]
    for t in signals(DF[n], 10, 10):
        if t["d0"] < START: continue
        df = DF[n]; i = df.index.get_loc(t["d0"]); u = dict(t)
        if t["days"] > 10: k = i + 10; u.update(d1=df.index[k], S1=df.Close.iloc[k], res="TIME EXIT", days=10)
        d0, d1, S0, S1 = u["d0"], u["d1"], u["S0"], u["S1"]; iv0, iv1 = iv_of(n, d0), iv_of(n, d1); e = [x for x in lst if (x - d0).days >= 10][0]
        if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: continue
        Kh = round(S0 * 1.03 / st) * st; Ka = round(S0 / st) * st; T0 = (e - d0).days / 365 + .1 / 365; ph0, pa0 = put(S0, Kh, T0, iv0), put(S0, Ka, T0, iv0)
        if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; ph1, pa1 = put(S1, Kh, T1, iv1), put(S1, Ka, T1, iv1)
        else: Ec = df.Close.loc[:e].iloc[-1]; ph1, pa1 = max(Kh - Ec, 0.0), max(Ka - Ec, 0.0)
        cr = ph0 - pa0; cost = 0.02 * (ph0 + pa0); pl = cr - (ph1 - pa1) - cost; risk = (Kh - Ka) - cr
        if risk <= 0: continue
        rows.append(dict(index=n, signal=d0.date(), sell_put=Kh, buy_put=Ka, expiry=e.date(), touched=u["res"] == "TOUCHED", days=u["days"], move=100 * (S1 / S0 - 1), max_profit=(cr - cost) * LOT[n], max_loss=(risk + cost) * LOT[n], pl=pl * LOT[n], win=pl > 0))
R = pd.DataFrame(rows); R.to_csv("bull_put_3pct_trades.csv", index=False); pd.set_option("display.width", 250); w = R.win
print(f"   {len(R)} trades | price touched the cloud top {int(R.touched.sum())} | WINS {int(w.sum())} / LOSSES {int((~w).sum())} ({100*w.mean():.0f}%) | total Rs{R.pl.sum():,.0f} per lot | avg win Rs{R.pl[w].mean():,.0f} / avg loss Rs{R.pl[~w].mean():,.0f} | best Rs{R.pl.max():,.0f} worst Rs{R.pl.min():,.0f} | avg max profit Rs{R.max_profit.mean():,.0f} / avg max loss Rs{R.max_loss.mean():,.0f}")
for n in DF:
    Y = R[R["index"] == n]; print(f"   {n:16s}: {len(Y)} trades | wins {int(Y.win.sum())} / losses {int((~Y.win).sum())} | total Rs{Y.pl.sum():>8,.0f} | avg move {Y.move.mean():+.2f}%")
print("\nTRADE SHEET:"); print(R.sort_values("signal")[["index", "signal", "sell_put", "buy_put", "expiry", "touched", "days", "move", "max_profit", "max_loss", "pl"]].round(1).to_string(index=False))
