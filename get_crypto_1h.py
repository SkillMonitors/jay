import requests, pandas as pd, time
URL = "https://data-api.binance.vision/api/v3/klines"
for sym, f in (("BTCUSDT", "cx_btc_1h_5y.csv.gz"), ("ETHUSDT", "cx_eth_1h_5y.csv.gz")):
    t = int(pd.Timestamp("2021-10-01", tz="UTC").timestamp() * 1000); end = int(pd.Timestamp.now(tz="UTC").timestamp() * 1000); rows = []
    while t < end:
        for a in range(5):
            try: r = requests.get(URL, params=dict(symbol=sym, interval="1h", startTime=t, limit=1000), timeout=30); r.raise_for_status(); k = r.json(); break
            except Exception as e: time.sleep(2 + a * 2)
        else: raise SystemExit("fail")
        if not k: break
        rows += [(x[0], float(x[1]), float(x[2]), float(x[3]), float(x[4])) for x in k]; t = k[-1][0] + 3600000; time.sleep(0.1)
    d = pd.DataFrame(rows, columns=["t", "Open", "High", "Low", "Close"]); d["t"] = pd.to_datetime(d.t, unit="ms", utc=True); d = d.drop_duplicates("t").set_index("t"); d.index = d.index.tz_localize(None); d.to_csv(f); print(sym, len(d), d.index[0], d.index[-1])
