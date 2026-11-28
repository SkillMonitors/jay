"""BEST DAILY ICHIMOKU RULE (from earlier searches): BUY when a daily close crosses ABOVE the cloud top; EXIT when Tenkan-sen crosses BELOW Kijun-sen. Executed three ways, last 10 years, indices:
 (A) index/futures-style exposure, (B) calls bought on an expiry >= 45 days away (ATM / 5% ITM / 10% ITM), rolled when < 15 days remain, premium = fixed % of equity, marked daily.
Options MODELLED (Black-Scholes r 6.5%, India VIX for Nifty, 1.1 x 20d realised vol for others), 2% spread cost on every option buy/sell/roll. Cash earns 0. No stop other than the exit rule."""
import numpy as np, pandas as pd, math
src = open("all_markets_signals.py").read().split("\nif __name__")[0]; exec(src)            # call(), EXP, vix, rd
import ichi_strats as IS
def run(name, f, mode, itm=0.0, roll_days=15, min_days=45, cost=0.02, yrs=10):
    df = rd({"Nifty 50": "mk_nifty_50.csv", "Sensex": "mk_sensex.csv", "Bank Nifty": "mk_bank_nifty.csv"}[name]); d = IS.ind(df); idx = df.index; N = len(df)
    s, en, ex = IS.signals(d, "long", "cloud breakout", "TK cross down"); C = df.Close.values
    rv = np.log(df.Close).diff().rolling(20).std().shift(1) * math.sqrt(252); iv = (vix.reindex(idx).ffill().shift(1) if name == "Nifty 50" else rv * 1.1).values
    start = max(80, N - 252 * yrs); eq = 1.0; cash = 1.0; units = 0.0; K = None; e = None; held = False; curve = []; trades = []; ent_val = 0.0; pos_frac = 0.0
    for i in range(start, N):
        S = C[i]; sig_in = False
        if held:
            if mode == "under": eq = cash + units * S / 1.0
            else:
                T = (e - idx[i]).days / 365; mark = call(S, K, max(T, 0), iv[i]) if np.isfinite(iv[i]) else 0.0; eq = cash + units * mark
            if ex[i]:                                                                  # exit signal
                if mode == "under": cash = cash + units * S; units = 0.0
                else: cash += units * mark * (1 - cost); units = 0.0
                trades.append(((cash / ent_val) - 1) * 100 if False else None); held = False; eq = cash
            elif mode != "under" and (e - idx[i]).days < roll_days:                      # roll
                cash += units * mark * (1 - cost); e2 = next(x for x in EXP if (x - idx[i]).days >= min_days); K = round(S * (1 - itm) / 50) * 50
                p = call(S, K, (e2 - idx[i]).days / 365, iv[i]); alloc = min(cash, f * (cash + 0) if False else cash * 0 + units * 0 + pos_frac * cash)
                units = (cash * 0 + pos_frac * eq * (1 - 0)) / (p * (1 + cost)) if False else (min(cash, pos_frac * eq)) / (p * (1 + cost)); cash -= units * p * (1 + cost); e = e2
        else:
            eq = cash
            if en[i] and not np.isnan(d["top"][i]) and np.isfinite(iv[i]):
                held = True; ent_val = eq
                if mode == "under": units = f * eq / S; cash = eq - f * eq
                else:
                    e = next(x for x in EXP if (x - idx[i]).days >= min_days); K = round(S * (1 - itm) / 50) * 50; p = call(S, K, (e - idx[i]).days / 365, iv[i]); pos_frac = f
                    units = f * eq / (p * (1 + cost)); cash = eq - units * p * (1 + cost)
        curve.append(eq)
    c = np.array(curve); yrs_n = len(c) / 252; dd = (c / np.maximum.accumulate(c) - 1).min() * 100
    return c[-1], (c[-1] ** (1 / yrs_n) - 1) * 100, dd
print("Rs1 -> final multiple | CAGR | max drawdown (10 years, one position at a time, signals = daily cloud breakout, exit = Tenkan/Kijun cross down)\n")
for name in ("Nifty 50", "Sensex", "Bank Nifty"):
    df = rd({"Nifty 50": "mk_nifty_50.csv", "Sensex": "mk_sensex.csv", "Bank Nifty": "mk_bank_nifty.csv"}[name]); bh = df.Close.iloc[-1] / df.Close.iloc[-252 * 10]
    print(f"=== {name}: buy & hold {bh:.2f}x ({(bh**(1/10)-1)*100:.1f}%/yr) ===")
    for lab, f, mode, itm in (("index exposure, 100% of capital", 1.0, "under", 0), ("index exposure, 50% of capital", 0.5, "under", 0), ("ATM call, 10% of capital as premium", 0.10, "opt", 0.0), ("ATM call, 20% of capital", 0.20, "opt", 0.0), ("5% ITM call, 10% of capital", 0.10, "opt", 0.05), ("5% ITM call, 20% of capital", 0.20, "opt", 0.05), ("10% ITM call, 10% of capital", 0.10, "opt", 0.10), ("10% ITM call, 20% of capital", 0.20, "opt", 0.10), ("10% ITM call, 30% of capital", 0.30, "opt", 0.10)):
        m, cg, dd = run(name, f, mode, itm); print(f"  {lab:38s} {m:5.2f}x | {cg:5.1f}%/yr | max drawdown {dd:5.1f}%")
