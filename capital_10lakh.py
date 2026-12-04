"""Rs 10 LAKH plan: STRICT flat-cloud setup, Nifty 50 / Bank Nifty / Sensex / Midcap 50, last 10 years, exit at the cloud top else day 10.
 BULL CALL SPREAD = buy ATM call / sell call 1.9% above (pay a debit; max loss = the debit).      BULL PUT SPREAD = sell put 2% above / buy ATM put (receive a credit; blocked money = margin ~ strike gap x lot; max loss = gap - credit).
Position size: RISK BUDGET per trade (1% or 2% of Rs 10 lakh) / max loss per lot, rounded down, at least 1 lot. Fixed Rs 10 lakh base (no compounding). Prices MODELLED; lots assumed (Nifty 65, Bank Nifty 30, Sensex 20, Midcap 120); margin for the put spread is an ESTIMATE (strike gap x lot) - check your broker. Brokerage/taxes not included beyond the 2% cost on premiums."""
import numpy as np, pandas as pd
CAP = 1_000_000; LOT = {"Nifty 50": 65, "Bank Nifty": 30, "Sensex": 20, "Nifty Midcap 50": 120}
C = pd.read_csv("india_width_compare_trades.csv", parse_dates=["signal"]); C = C[(C.pattern == "STRICT") & (C.width == 1.9)].copy()
C["risk"] = C.pay_Rs * 1.04; C["blocked"] = C.pay_Rs; C["pl_lot"] = C.P_L_Rs; C["strategy"] = "BULL CALL SPREAD (ATM / +1.9%)"
P = pd.read_csv("bull_put_widths_trades.csv", parse_dates=["signal"]); P = P[P.width == 2.0].copy()
P["blocked"] = (P.sell_put - P.buy_put) * P["index"].map(LOT); P["risk"] = P.max_loss; P["pl_lot"] = P.pl; P["strategy"] = "BULL PUT SPREAD (sell +2% / buy ATM)"
cols = ["strategy", "index", "signal", "risk", "blocked", "pl_lot"]; A = pd.concat([C[cols + ["expiry"]], P[cols + ["expiry"]]]); A["expiry"] = pd.to_datetime(A.expiry)
def plan(df, budget, names):
    d = df[df["index"].isin(names)].copy(); d["lots"] = np.maximum(1, np.floor(budget / d.risk)).astype(int); d["pnl"] = d.pl_lot * d.lots; d["capital_used"] = d.blocked * d.lots; d["max_loss_Rs"] = d.risk * d.lots; return d.sort_values("signal")
def stats(d):
    eq = d.pnl.cumsum(); dd = (eq - eq.cummax()).min(); w = d.pnl > 0
    # concurrent capital: trades whose [signal, signal+14d] windows overlap
    conc = max(d[(d.signal <= s) & (d.signal + pd.Timedelta(days=14) >= s)].capital_used.sum() for s in d.signal) if len(d) else 0
    return dict(trades=len(d), wins=int(w.sum()), losses=int((~w).sum()), total=d.pnl.sum(), pct=100 * d.pnl.sum() / CAP, avg_lots=d.lots.mean(), worst=d.pnl.min(), worst_pct=100 * d.pnl.min() / CAP, maxdd=dd, maxdd_pct=100 * dd / CAP, best=d.pnl.max(), avg_used=d.capital_used.mean(), conc=conc, max_loss_one=d.max_loss_Rs.max())
for label, names in (("ALL 4 INDICES", list(LOT)), ("WITHOUT SENSEX (Nifty, Bank Nifty, Midcap)", ["Nifty 50", "Bank Nifty", "Nifty Midcap 50"])):
    print(f"\n######## {label} ########")
    for bp in (0.02, 0.01):
        print(f"\n  risk per trade = {int(bp*100)}% of Rs10 lakh = Rs{int(bp*CAP):,}")
        print(f"  {'strategy':36s} | trades | W/L    | total Rs  | % of 10L | avg lots | best Rs  | worst Rs  | worst % | max drawdown | money used per trade | peak money used at once")
        for s in A.strategy.unique():
            d = plan(A[A.strategy == s], bp * CAP, names); r = stats(d)
            print(f"  {s:36s} | {r['trades']:5d}  | {r['wins']:2d}/{r['losses']:<3d} | {r['total']:>9,.0f} | {r['pct']:+6.1f}%  | {r['avg_lots']:4.1f}     | {r['best']:>8,.0f} | {r['worst']:>9,.0f} | {r['worst_pct']:+5.1f}% | {r['maxdd']:>9,.0f} ({r['maxdd_pct']:+.1f}%) | Rs{r['avg_used']:>8,.0f}          | Rs{r['conc']:>9,.0f}")
d = plan(A[A.strategy.str.startswith("BULL CALL")], 0.02 * CAP, ["Nifty 50", "Bank Nifty", "Nifty Midcap 50"]); q = plan(A[A.strategy.str.startswith("BULL PUT")], 0.02 * CAP, ["Nifty 50", "Bank Nifty", "Nifty Midcap 50"])
print("\nBY YEAR (Rs, 2% risk, without Sensex):"); Y = pd.DataFrame({"call spread": d.groupby(d.signal.dt.year).pnl.sum(), "put spread": q.groupby(q.signal.dt.year).pnl.sum()}).fillna(0).round(0); print(Y.to_string())
print("\nTRADE SHEET (2% risk, without Sensex) - CALL SPREAD vs PUT SPREAD Rs P&L:"); M = d[["index", "signal", "lots", "max_loss_Rs", "pnl"]].merge(q[["index", "signal", "lots", "capital_used", "pnl"]], on=["index", "signal"], suffixes=("_call", "_put"), how="outer").sort_values("signal"); M["signal"] = M.signal.dt.strftime("%d-%b-%y"); print(M.round(0).to_string(index=False))
