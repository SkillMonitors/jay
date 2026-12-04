"""BULL PUT SPREAD at the strict flat-cloud setup: SELL the put W% ABOVE the price (W = 1%, 1.9%, 2%, 3%) (in the money) + BUY the AT-THE-MONEY put. Credit spread: max profit = credit (if price ends above the sold strike), max loss = width - credit (if below the bought strike).
(Same payoff as the 3%-wide bull call spread ATM / +3%, by put-call parity - that is the structure in your screenshot.)
Part 1: your screenshot's real Nifty prices (25,607, expiry 1 Dec) vs my model, and the spread priced both ways.  Part 2: model examples for each index.  Part 3: 10-year backtest on the strict setups, Nifty 50 / Bank Nifty / Sensex / Midcap 50, expiry >= 10 days, exit at the flat cloud top else day 10.
Modelled (Black-Scholes r 6.5%, Nifty IV = India VIX, others 1.1 x 20d realised vol); cost 2% of premiums; Rs per lot (assumed lots Nifty 65, Bank Nifty 30, Sensex 20, Midcap 120)."""
import numpy as np, pandas as pd, math
src = open("all_indices_wide_spread.py").read().split("for n in DF:\n    for flat, nm")[0]; exec(src)
put = lambda S, K, T, v: call(S, K, T, v) - S + K * math.exp(-0.065 * T) if T > 1e-9 else max(K - S, 0.0)
rows = []
for W in (1.0, 1.9, 2.0, 3.0):
  for n in DF:
      lst = WEEKLY if n == "Nifty 50" else EXP; st = STEP[n]
      for t in signals(DF[n], 10, 10):
          if t["d0"] < START: continue
          df = DF[n]; i = df.index.get_loc(t["d0"]); u = dict(t)
          if t["days"] > 10: k = i + 10; u.update(d1=df.index[k], S1=df.Close.iloc[k], res="TIME EXIT", days=10)
          d0, d1, S0, S1 = u["d0"], u["d1"], u["S0"], u["S1"]; iv0, iv1 = iv_of(n, d0), iv_of(n, d1); e = [x for x in lst if (x - d0).days >= 10][0]
          if not (np.isfinite(iv0) and np.isfinite(iv1)) or iv0 <= 0: continue
          Kh = round(S0 * (1 + W / 100) / st) * st; Ka = round(S0 / st) * st; T0 = (e - d0).days / 365 + .1 / 365; ph0, pa0 = put(S0, Kh, T0, iv0), put(S0, Ka, T0, iv0)
          if d1 <= e: T1 = max((e - d1).days, 0) / 365 + .5 / 365; ph1, pa1 = put(S1, Kh, T1, iv1), put(S1, Ka, T1, iv1)
          else: Ec = df.Close.loc[:e].iloc[-1]; ph1, pa1 = max(Kh - Ec, 0.0), max(Ka - Ec, 0.0)
          cr = ph0 - pa0; cost = 0.02 * (ph0 + pa0); pl = cr - (ph1 - pa1) - cost; risk = (Kh - Ka) - cr
          if risk <= 0: continue
          rows.append(dict(width=W, index=n, signal=d0.date(), sell_put=Kh, buy_put=Ka, expiry=e.date(), touched=u["res"] == "TOUCHED", days=u["days"], move=100 * (S1 / S0 - 1), max_profit=(cr - cost) * LOT[n], max_loss=(risk + cost) * LOT[n], pl=pl * LOT[n], win=pl > 0))
R = pd.DataFrame(rows); R.to_csv("bull_put_widths_trades.csv", index=False); pd.set_option("display.width", 250)
C = pd.read_csv("india_width_compare_trades.csv"); C = C[(C.pattern == "STRICT") & (C.width.isin([1.0, 1.9]))]
print("BULL PUT SPREAD (SELL put W% above / BUY ATM put), strict flat-cloud setups, 10 years, 4 indices, exit cloud top else day 10\n")
print(f"{'W':>5} | trades | wins | losses | win% | total Rs/lot | avg win | avg loss | best | worst | avg max profit | avg max loss | reward:risk | maxDD Rs | Nifty | BankNifty | Sensex | Midcap")
for W in (1.0, 1.9, 2.0, 3.0):
    Y = R[R.width == W].sort_values("signal"); w = Y.win; eq = Y.pl.cumsum(); per = " | ".join(f"{Y[Y['index']==n].pl.sum():>7,.0f}" for n in DF)
    print(f"{W:>4}% | {len(Y):5d}  | {int(w.sum()):3d}  | {int((~w).sum()):4d}   | {100*w.mean():3.0f}% | {Y.pl.sum():>9,.0f}    | {Y.pl[w].mean():>6,.0f} | {Y.pl[~w].mean():>7,.0f} | {Y.pl.max():>6,.0f} | {Y.pl.min():>7,.0f} | {Y.max_profit.mean():>8,.0f}       | {Y.max_loss.mean():>8,.0f}     | {Y.max_profit.mean()/Y.max_loss.mean():4.2f}        | {(eq-eq.cummax()).min():>8,.0f} | {per}")
print("\nFOR COMPARISON - BULL CALL SPREAD (buy ATM call / sell call W% above), same setups, same exit:")
for W in (1.0, 1.9):
    Y = C[(C.width == W) & (C.X == 10)] if "X" in C.columns else C[C.width == W]; w = Y.P_L_Rs > 0
    print(f"  {W:>4}% | {len(Y)} trades | wins {int(w.sum())} / losses {int((~w).sum())} ({100*w.mean():.0f}%) | total Rs{Y.P_L_Rs.sum():,.0f} | avg win Rs{Y.P_L_Rs[w].mean():,.0f} / avg loss Rs{Y.P_L_Rs[~w].mean():,.0f} | worst Rs{Y.P_L_Rs.min():,.0f}")
print("\nSAME 22 TRADES, P&L per lot by width (bull put spread):")
P = R.pivot_table(index=["index", "signal"], columns="width", values="pl").round(0); P["move_%"] = R[R.width == 1.0].set_index(["index", "signal"]).move.round(1); print(P.to_string())
