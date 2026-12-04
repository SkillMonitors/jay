"""FINAL fixed rule: wide bull call spread (buy ATM, sell +1.9%), expiry = first one with >= 5 calendar days left (ROLL, N=5), exit at cloud top else 60 days, no stop. 4 indices, last 10 years. Uses expiry_filter_trades.csv."""
import pandas as pd
R = pd.read_csv("expiry_filter_trades.csv", parse_dates=["signal"]); R = R[(R["mode"] == "roll") & (R.N == 5)]; pd.set_option("display.width", 250)
for pat in ("RELAXED", "STRICT"):
    X = R[R.pattern == pat].sort_values("signal"); print(f"\n===== {pat}: {len(X)} trades =====")
    for n, g in X.groupby("index"): print(f"  {n:16s} {len(g):2d} trades | win {100*g.profit.mean():3.0f}% | total Rs{g.P_L_Rs.sum():>8,.0f} | avg win Rs{g.P_L_Rs[g.profit].mean():,.0f} avg loss Rs{g.P_L_Rs[~g.profit].mean():,.0f} | worst Rs{g.P_L_Rs.min():,.0f}")
    eq = X.P_L_Rs.cumsum(); print(f"  ALL: win {100*X.profit.mean():.0f}% | total Rs{X.P_L_Rs.sum():,.0f} | avg Rs{X.P_L_Rs.mean():,.0f}/trade | max drawdown Rs{(eq-eq.cummax()).min():,.0f} | avg capital per trade Rs{X.pay_Rs.mean():,.0f}")
    mid = X.signal.median(); a, b = X[X.signal <= mid], X[X.signal > mid]
    print(f"  first half ({a.signal.min().year}-{a.signal.max().year}): {len(a)} trades win {100*a.profit.mean():.0f}% Rs{a.P_L_Rs.sum():,.0f} | second half ({b.signal.min().year}-{b.signal.max().year}): {len(b)} trades win {100*b.profit.mean():.0f}% Rs{b.P_L_Rs.sum():,.0f}")
    print("  by year:", X.groupby(X.signal.dt.year).P_L_Rs.sum().astype(int).to_dict())
X = R[R.pattern == "STRICT"].sort_values("signal"); X["date"] = X.signal.dt.strftime("%d-%b-%y"); print("\nSTRICT trade sheet:"); print(X[["date", "index", "spot", "buy", "sell", "expiry", "days", "touched", "pay_Rs", "P_L_Rs"]].to_string(index=False))
