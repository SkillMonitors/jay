"""TradingView links and Ichimoku chart images for the scanner / paper trader.
tv_link(name)  -> a TradingView chart URL you can click (stocks: NSE, indices, BTC/ETH on Binance as the closest public chart to Delta).
make_chart(name, df, path, note) -> PNG of the last ~110 daily candles with Tenkan, Kijun and the cloud drawn 26 days ahead (red = Senkou A below B), a dashed line at the cloud top, and the latest price. Built from the same Yahoo data the scanner uses (not a TradingView screenshot)."""
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, urllib.parse
SPECIAL = {"Nifty 50": "NSE:NIFTY", "Bank Nifty": "NSE:BANKNIFTY", "Sensex": "BSE:SENSEX", "Nifty Midcap 50": "NSE:NIFTYMIDCAP50", "BTC": "BINANCE:BTCUSDT", "ETH": "BINANCE:ETHUSDT"}
def tv_symbol(name): return SPECIAL.get(name) or "NSE:" + name.replace("-", "_").replace("&", "_")
def tv_link(name): return "https://www.tradingview.com/chart/?symbol=" + urllib.parse.quote(tv_symbol(name), safe="")
def make_chart(name, df, path, note="", edge="top"):
    N = len(df); m = lambda k: (df.High.rolling(k).max() + df.Low.rolling(k).min()) / 2; ten, kij = m(9).values, m(26).values; a = ((m(9) + m(26)) / 2).values; b = m(52).values
    Ap = np.full(N + 26, np.nan); Bp = Ap.copy(); Ap[26:] = a; Bp[26:] = b; top = np.fmax(Ap, Bp); n0 = max(0, N - 110); x = np.arange(n0, N + 26)
    fig, ax = plt.subplots(figsize=(11, 6), dpi=110); up = df.Close.values >= df.Open.values
    for i in range(n0, N):
        c = "#1a9850" if up[i] else "#d73027"; ax.plot([i, i], [df.Low.iloc[i], df.High.iloc[i]], color=c, lw=0.8); ax.add_patch(plt.Rectangle((i - 0.3, min(df.Open.iloc[i], df.Close.iloc[i])), 0.6, abs(df.Close.iloc[i] - df.Open.iloc[i]) or 1e-9, color=c))
    ax.plot(np.arange(n0, N), ten[n0:N], color="#2166ac", lw=1.2, label="Tenkan (9)"); ax.plot(np.arange(n0, N), kij[n0:N], color="#e08214", lw=1.2, label="Kijun (26)")
    ax.fill_between(x, Ap[n0:], Bp[n0:], where=Ap[n0:] < Bp[n0:], color="#d73027", alpha=0.18, label="red cloud"); ax.fill_between(x, Ap[n0:], Bp[n0:], where=Ap[n0:] >= Bp[n0:], color="#1a9850", alpha=0.18, label="green cloud")
    t = top[N - 1] if edge == "top" else np.fmin(Ap, Bp)[N - 1]
    if not np.isnan(t): ax.axhline(t, color="#7b3294", ls="--", lw=1); ax.text(n0, t, f"  cloud {edge} {t:,.2f}", color="#7b3294", va="bottom", fontsize=8)
    ax.axhline(df.Close.iloc[-1], color="grey", ls=":", lw=0.8); ax.text(N + 25, df.Close.iloc[-1], f" last {df.Close.iloc[-1]:,.2f}", va="center", fontsize=8, ha="right")
    ticks = list(range(n0, N, 20)); ax.set_xticks(ticks); ax.set_xticklabels([df.index[i].strftime("%d %b %y") for i in ticks], fontsize=8)
    ax.set_title(f"{name} - daily Ichimoku (data to {df.index[-1].date()})" + (f"\n{note}" if note else ""), fontsize=10); ax.legend(loc="upper left", fontsize=8, ncol=4); ax.grid(alpha=0.2); fig.tight_layout(); fig.savefig(path); plt.close(fig); return path
