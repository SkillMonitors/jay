#!/usr/bin/env python3
"""PAPER TRADING of the Rs 10 lakh plan (no real orders, ever). Run once a day after the close (the scheduled task does this).
 1) SPREADS: strict flat-cloud setup on Nifty 50, Bank Nifty, Nifty Midcap 50 -> paper BULL CALL SPREAD (buy ATM call / sell call ~1.9% above), expiry >= 10 days away, size = Rs 20,000 risk / max loss per lot (at least 1 lot), total open risk capped at 6% (Rs 60,000).
    Exit: price touches the flat cloud top, else close after 10 trading days (or at expiry if sooner).
 1b) BEARISH mirror: strict GREEN-cloud entry from the top (cloud bottom flat >= 10 days) -> paper BEAR PUT SPREAD (buy ATM put / sell put ~1.9% below), same sizing, caps and 10-day exit; target = the flat cloud bottom.
 2) TREND sleeve: Rs 4 lakh paper-bought into Nifty when the daily close breaks ABOVE the cloud top; sold when Tenkan crosses below Kijun.
 3) CRYPTO trend sleeve (Delta Exchange idea): BTC and ETH, Rs 50,000 paper each (5% + 5%), long only, 1x, no leverage: buy at the daily close (00:00 UTC = 5:30 am IST) that breaks ABOVE the cloud top, sell when Tenkan crosses below Kijun; 0.1% round-trip fee; P&L in Rs on the % move (FX ignored).
Option prices are MODEL estimates (Black-Scholes, vol 1.1 x 20d realised, held at entry); real fills will differ - use --fill to record your real prices later. State: paper_state.json, events: paper_log.csv, summary: paper_report.md.
Usage: python3 paper_trade.py            (process everything up to the latest close)
       python3 paper_trade.py --replay 2025-09-01   (start a fresh simulated state from that date to test the logic; writes paper_replay_*.* only)"""
import sys, json, math, os, datetime as dt
import numpy as np, pandas as pd
from scan_strict_flat import cloud, check, check_green, call, put, expiries, get
from chart_links import tv_link
CAP = 1_000_000; RISK = 20_000; RISK_CAP = 60_000; TREND_AMT = 400_000; HOLD = 10; WIDTH = 0.019
CRYPTO = {"BTC": ("BTC-USD", 50_000), "ETH": ("ETH-USD", 50_000)}
IDX = {"Nifty 50": ("^NSEI", 50, 65, True), "Bank Nifty": ("^NSEBANK", 100, 30, False), "Nifty Midcap 50": ("^NSEMDCP50", 25, 120, False)}
REPLAY = sys.argv[sys.argv.index("--replay") + 1] if "--replay" in sys.argv else None
REBUILD = sys.argv[sys.argv.index("--rebuild") + 1] if "--rebuild" in sys.argv else None   # stateless mode: start from an empty account on this date and replay forward to the latest close
TAG = "paper_replay_" if REPLAY else ("paper_rebuild_" if REBUILD else "paper_"); STATE = f"{TAG}state.json"; LOG = f"{TAG}log.csv"; REPORT = f"{TAG}report.md"
def bs_spread(S, K0, K1, T, iv): return call(S, K0, T, iv) - call(S, K1, T, iv)
def load():
    if os.path.exists(STATE) and not REPLAY and not REBUILD: return json.load(open(STATE))
    return dict(cash_note="paper", last_processed=None, spreads=[], trend=None, closed=[], events=[], crypto={}, crypto_last=None)
def vol(df, i): rv = np.log(df.Close).diff().rolling(20).std().iloc[i] * math.sqrt(252); return 1.1 * rv
def log_event(S, msg, kind):
    S["events"].append(dict(time=dt.datetime.now().isoformat(timespec="seconds"), bar=S.get("_cur"), kind=kind, msg=msg)); print(f"[{kind}] {msg}"); return msg
def process(S, data, dates, new_alerts):
    nf = data["Nifty 50"]; tenk = ((nf.High.rolling(9).max() + nf.Low.rolling(9).min()) / 2).values; kij = ((nf.High.rolling(26).max() + nf.Low.rolling(26).min()) / 2).values
    Ap, Bp, top, bot = cloud(nf)
    for d in dates:
        S["_cur"] = str(d.date())
        # ---- update open spreads
        for p in [q for q in S["spreads"] if q["status"] == "open"]:
            df = data[p["index"]]; i = df.index.get_loc(d) if d in df.index else None
            if i is None: continue
            sd = pd.Timestamp(p["signal"]); bars_since = len(df.loc[sd:d]) - 1
            if bars_since < 1: continue
            row = df.loc[d]; e = pd.Timestamp(p["expiry"]); done = None; S1 = row.Close
            bear = p.get("side", "bull") == "bear"
            if bear and (row.Open <= p["target"] or row.Low <= p["target"]): done = "TARGET"; S1 = min(row.Open, p["target"]) if row.Open <= p["target"] else p["target"]
            elif not bear and (row.Open >= p["target"] or row.High >= p["target"]): done = "TARGET"; S1 = max(row.Open, p["target"]) if row.Open >= p["target"] else p["target"]
            elif bars_since >= HOLD: done = "TIME EXIT"
            elif d >= e: done = "EXPIRY"
            T = max((e - d).days, 0) / 365 + .5 / 365
            if bear: val = max(p["K0"] - S1, 0) - max(p["K1"] - S1, 0) if d >= e else put(S1, p["K0"], T, p["iv"]) - put(S1, p["K1"], T, p["iv"])
            else: val = max(S1 - p["K0"], 0) - max(S1 - p["K1"], 0) if d >= e else bs_spread(S1, p["K0"], p["K1"], T, p["iv"])
            pl = (val - p["debit"] - p["cost"]) * p["lot"] * p["lots"]
            if done:
                p.update(status="closed", exit_date=str(d.date()), exit_reason=done, pl=round(pl)); log_event(S, f"EXIT {p['index']} {'BEAR put spread' if bear else 'bull call spread'} {p['K0']}/{p['K1']} ({p['signal']}) -> {done} on {d.date()}, paper P&L Rs{pl:,.0f}", "EXIT"); new_alerts.append(S["events"][-1]["msg"])
            else: p["mtm"] = round(pl); p["last_price_date"] = str(d.date())
        # ---- new spread signals (use only data up to d)
        for name, (sym, step, lot, weekly) in IDX.items():
            df = data[name]
            if d not in df.index: continue
            i = df.index.get_loc(d); hits, _ = check(df.iloc[:i + 1], 1)
            if not hits or any(q["index"] == name and q["signal"] == str(d.date()) and q.get("side", "bull") == "bull" for q in S["spreads"]): continue
            dfi = df.iloc[:i + 1]; S0 = dfi.Close.iloc[-1]; A_, B_, tp, bt = cloud(dfi); target = tp[len(dfi) - 1]; iv = vol(dfi, len(dfi) - 1)
            e = [x for x in expiries(d.date(), weekly) if (x - d.date()).days >= 10][0]; K0 = round(S0 / step) * step; K1 = max(round(S0 * (1 + WIDTH) / step) * step, K0 + step); T0 = (e - d.date()).days / 365 + .1 / 365
            a0, b0 = call(S0, K0, T0, iv), call(S0, K1, T0, iv); debit = a0 - b0; cost = 0.02 * (a0 + b0); risk_lot = (debit + cost) * lot
            lots = max(1, int(RISK // risk_lot)); openrisk = sum(q["risk"] for q in S["spreads"] if q["status"] == "open")
            if openrisk + risk_lot * lots > RISK_CAP: new_alerts.append(log_event(S, f"SKIPPED {name} setup on {d.date()} (open risk would exceed Rs{RISK_CAP:,})", "SKIP")); continue
            S["spreads"].append(dict(index=name, signal=str(d.date()), entry_close=round(S0, 2), target=round(float(target), 2), K0=K0, K1=K1, expiry=str(e), lots=lots, lot=lot, iv=float(iv), debit=float(debit), cost=float(cost), risk=round(risk_lot * lots), exit_by=str((pd.Timestamp(d) + pd.offsets.BDay(HOLD)).date()), status="open", mtm=0))
            new_alerts.append(log_event(S, f"ENTRY {name}: strict flat-cloud setup on {d.date()} (close {S0:,.0f}, target {target:,.0f}, +{100*(target/S0-1):.1f}%). PAPER BUY {K0} call / SELL {K1} call, expiry {e}, {lots} lot(s), est. cost Rs{debit*lot*lots:,.0f}, max loss ~Rs{risk_lot*lots:,.0f}; exit at target else by {S['spreads'][-1]['exit_by']}. Chart: {tv_link(name)}", "ENTRY"))
        # ---- BEARISH setups: strict GREEN-cloud entry from the top -> bear put spread (buy ATM put / sell put 1.9% below)
        for name, (sym, step, lot, weekly) in IDX.items():
            df = data[name]
            if d not in df.index: continue
            i = df.index.get_loc(d); hits, _ = check_green(df.iloc[:i + 1], 1)
            if not hits or any(q["index"] == name and q["signal"] == str(d.date()) and q.get("side") == "bear" for q in S["spreads"]): continue
            dfi = df.iloc[:i + 1]; S0 = dfi.Close.iloc[-1]; A_, B_, tp, bt = cloud(dfi); target = bt[len(dfi) - 1]; iv = vol(dfi, len(dfi) - 1)
            e = [x for x in expiries(d.date(), weekly) if (x - d.date()).days >= 10][0]; K0 = round(S0 / step) * step; K1 = min(round(S0 * (1 - WIDTH) / step) * step, K0 - step); T0 = (e - d.date()).days / 365 + .1 / 365
            a0, b0 = put(S0, K0, T0, iv), put(S0, K1, T0, iv); debit = a0 - b0; cost = 0.02 * (a0 + b0); risk_lot = (debit + cost) * lot
            lots = max(1, int(RISK // risk_lot)); openrisk = sum(q["risk"] for q in S["spreads"] if q["status"] == "open")
            if openrisk + risk_lot * lots > RISK_CAP: new_alerts.append(log_event(S, f"SKIPPED BEAR {name} setup on {d.date()} (open risk would exceed Rs{RISK_CAP:,})", "SKIP")); continue
            S["spreads"].append(dict(side="bear", index=name, signal=str(d.date()), entry_close=round(S0, 2), target=round(float(target), 2), K0=K0, K1=K1, expiry=str(e), lots=lots, lot=lot, iv=float(iv), debit=float(debit), cost=float(cost), risk=round(risk_lot * lots), exit_by=str((pd.Timestamp(d) + pd.offsets.BDay(HOLD)).date()), status="open", mtm=0))
            new_alerts.append(log_event(S, f"ENTRY BEAR {name}: strict GREEN-cloud setup (entered from the top) on {d.date()} (close {S0:,.0f}, target = flat cloud bottom {target:,.0f}, {100*(target/S0-1):.1f}%). PAPER BUY {K0} put / SELL {K1} put, expiry {e}, {lots} lot(s), est. cost Rs{debit*lot*lots:,.0f}, max loss ~Rs{risk_lot*lots:,.0f}; exit at target else by {S['spreads'][-1]['exit_by']}. Chart: {tv_link(name)}", "ENTRY"))
        # ---- trend sleeve (Nifty)
        if d in nf.index:
            i = nf.index.get_loc(d); C = nf.Close.values; t = S["trend"]
            if t is None and i > 1 and not np.isnan(top[i]) and not np.isnan(top[i - 1]) and C[i] > top[i] and C[i - 1] <= top[i - 1]:
                S["trend"] = dict(entry_date=str(d.date()), entry=float(C[i]), amount=TREND_AMT); new_alerts.append(log_event(S, f"ENTRY TREND: Nifty closed {C[i]:,.0f} above the cloud top ({top[i]:,.0f}) on {d.date()}. PAPER BUY Rs{TREND_AMT:,} of Nifty (ETF); exit when Tenkan crosses below Kijun. Chart: {tv_link('Nifty 50')}", "ENTRY"))
            elif t is not None and i > 1 and tenk[i] < kij[i] and tenk[i - 1] >= kij[i - 1] and str(d.date()) > t["entry_date"]:
                pl = t["amount"] * (C[i] / t["entry"] - 1) - 0.001 * t["amount"]; S["closed"].append(dict(kind="trend", entry_date=t["entry_date"], exit_date=str(d.date()), pl=round(pl))); S["trend"] = None
                new_alerts.append(log_event(S, f"EXIT TREND: Tenkan crossed below Kijun on {d.date()} (Nifty {C[i]:,.0f}) - paper sell, P&L Rs{pl:,.0f}", "EXIT"))
            elif t is not None: t["mtm"] = round(t["amount"] * (C[i] / t["entry"] - 1))
        S["last_processed"] = str(d.date())
def crypto_calc(df):
    m = lambda k: (df.High.rolling(k).max() + df.Low.rolling(k).min()) / 2; tenk, kij = m(9).values, m(26).values; a = ((m(9) + m(26)) / 2).values; b = m(52).values; N = len(df)
    Ap = np.full(N + 26, np.nan); Bp = Ap.copy(); Ap[26:] = a; Bp[26:] = b; return tenk, kij, np.fmax(Ap, Bp)[:N]
def process_crypto(S, cdata, start, new_alerts):
    S.setdefault("crypto", {})
    for name, (sym, amt) in CRYPTO.items():
        df = cdata.get(name)
        if df is None: continue
        tenk, kij, top = crypto_calc(df); C = df.Close.values
        for i in range(1, len(df)):
            d = df.index[i]
            if d < start: continue
            S["_cur"] = str(d.date()); t = S["crypto"].get(name)
            if t is None and not np.isnan(top[i]) and not np.isnan(top[i - 1]) and C[i] > top[i] and C[i - 1] <= top[i - 1]:
                S["crypto"][name] = dict(entry_date=str(d.date()), entry=float(C[i]), amount=amt); new_alerts.append(log_event(S, f"ENTRY CRYPTO {name}: daily close {C[i]:,.0f} broke ABOVE the cloud top ({top[i]:,.0f}) on {d.date()} (candle closes 00:00 UTC = 05:30 IST). PAPER BUY Rs{amt:,} of {name} (1x, long only); sell when Tenkan crosses below Kijun. Chart: {tv_link(name)}", "ENTRY"))
            elif t is not None and tenk[i] < kij[i] and tenk[i - 1] >= kij[i - 1] and str(d.date()) > t["entry_date"]:
                pl = t["amount"] * (C[i] / t["entry"] - 1) - 0.001 * t["amount"]; S["closed"].append(dict(kind=f"crypto-{name}", entry_date=t["entry_date"], exit_date=str(d.date()), pl=round(pl))); S["crypto"][name] = None
                new_alerts.append(log_event(S, f"EXIT CRYPTO {name}: Tenkan crossed below Kijun on {d.date()} ({name} {C[i]:,.0f}) - paper sell, P&L Rs{pl:,.0f}", "EXIT"))
            elif t is not None: t["mtm"] = round(t["amount"] * (C[i] / t["entry"] - 1))
        S.setdefault("crypto_status", {})[name] = dict(close=float(C[-1]), above_cloud=bool(C[-1] > top[-1]) if not np.isnan(top[-1]) else None, tenkan_above_kijun=bool(tenk[-1] >= kij[-1]), date=str(df.index[-1].date()))
        S["crypto_last"] = str(df.index[-1].date())
def report(S, data):
    realized = sum(p.get("pl", 0) for p in S["spreads"] if p["status"] == "closed") + sum(c["pl"] for c in S["closed"])
    openp = [p for p in S["spreads"] if p["status"] == "open"]; unreal = sum(p.get("mtm", 0) for p in openp) + (S["trend"].get("mtm", 0) if S["trend"] else 0) + sum(v.get("mtm", 0) for v in S.get("crypto", {}).values() if v)
    closed_sp = [p for p in S["spreads"] if p["status"] == "closed"]; w = sum(1 for p in closed_sp if p["pl"] > 0)
    L = [f"# Paper trading report (as of {S['last_processed']})", "", f"Paper capital Rs{CAP:,} | realised P&L Rs{realized:,.0f} | open (unrealised) Rs{unreal:,.0f} | paper equity ~Rs{CAP+realized+unreal:,.0f}", f"Closed spreads: {len(closed_sp)} ({w} wins / {len(closed_sp)-w} losses) | open spreads: {len(openp)} | trend: {'IN since ' + S['trend']['entry_date'] if S['trend'] else 'flat'}", ""]
    if openp: L += ["## Open spreads", "", "| index | side | signal | buy/sell | expiry | lots | target | exit by | MTM Rs |", "|---|---|---|---|---|---|---|---|---|"] + [f"| {p['index']} | {p.get('side', 'bull')} | {p['signal']} | {p['K0']}/{p['K1']} | {p['expiry']} | {p['lots']} | {p['target']} | {p['exit_by']} | {p.get('mtm',0):,} |" for p in openp] + [""] + [f"- {p['index']} chart: {tv_link(p['index'])}" for p in openp] + [""]
    if closed_sp: L += ["## Closed spreads", "", "| index | side | signal | buy/sell | exit | reason | P&L Rs |", "|---|---|---|---|---|---|---|"] + [f"| {p['index']} | {p.get('side', 'bull')} | {p['signal']} | {p['K0']}/{p['K1']} | {p['exit_date']} | {p['exit_reason']} | {p['pl']:,} |" for p in closed_sp] + [""]
    tc = [c for c in S["closed"] if c["kind"] == "trend"]
    if tc: L += ["## Closed trend trades", "", "| entry | exit | P&L Rs |", "|---|---|---|"] + [f"| {c['entry_date']} | {c['exit_date']} | {c['pl']:,} |" for c in tc] + [""]
    cc = [c for c in S["closed"] if c["kind"].startswith("crypto")]
    L += ["## Crypto trend sleeve (BTC, ETH; Rs 50,000 paper each)", ""]
    for nme in CRYPTO:
        t = (S.get("crypto") or {}).get(nme); st = (S.get("crypto_status") or {}).get(nme, {})
        L.append(f"- {nme} ([chart]({tv_link(nme)})): " + (f"IN since {t['entry_date']} at {t['entry']:,.0f}, unrealised Rs{t.get('mtm',0):,}" if t else "flat") + (f" | latest {st['close']:,.0f} ({st['date']}), {'above' if st.get('above_cloud') else 'not above'} the cloud, Tenkan {'above' if st.get('tenkan_above_kijun') else 'below'} Kijun" if st else ""))
    if cc: L += ["", "| coin | entry | exit | P&L Rs |", "|---|---|---|---|"] + [f"| {c['kind'][7:]} | {c['entry_date']} | {c['exit_date']} | {c['pl']:,} |" for c in cc]
    L += ["", "*Model prices, paper only. Not advice.*"]; open(REPORT, "w").write("\n".join(L)); return "\n".join(L[:4])
if __name__ == "__main__":
    data = {n: get(sym) for n, (sym, *_) in IDX.items()}; data = {n: d for n, d in data.items() if d is not None}
    if len(data) < 3: print("Could not fetch all index data - nothing processed."); sys.exit(1)
    cdata = {}
    for n, (sym, amt) in CRYPTO.items():
        d = get(sym)
        if d is not None: d = d[d.index.date < dt.datetime.now(dt.timezone.utc).date()]; cdata[n] = d      # drop today's unfinished UTC candle
    S = load(); cal = data["Nifty 50"].index; last = cal[-1]
    start = pd.Timestamp(REPLAY or REBUILD) if (REPLAY or REBUILD) else (pd.Timestamp(S["last_processed"]) + pd.Timedelta(days=1) if S["last_processed"] else last)   # first live run: only the latest bar (no back-filling)
    dates = [d for d in cal if d >= start and d <= last]; alerts = []
    if not dates: print(f"Already up to date (last processed {S['last_processed']}, latest data {last.date()}). Nothing new.")
    else: process(S, data, dates, alerts)
    if cdata:
        cstart = pd.Timestamp(REPLAY or REBUILD) if (REPLAY or REBUILD) else (pd.Timestamp(S["crypto_last"]) + pd.Timedelta(days=1) if S.get("crypto_last") else max(d.index[-1] for d in cdata.values()))
        process_crypto(S, cdata, cstart, alerts)
    json.dump(S, open(STATE, "w"), indent=1); pd.DataFrame(S["events"]).to_csv(LOG, index=False); print("\n" + report(S, data)); print(f"\nALERTS THIS RUN: {len(alerts)}")
    lastbar = {str(cal[-1].date())} | {str(d.index[-1].date()) for d in cdata.values()}
    ev = {e["msg"]: e.get("bar") for e in S["events"]}
    if REBUILD:
        today = [a for a in alerts if ev.get(a) in lastbar]; earlier = [a for a in alerts if a not in today]
        print(f"\nNEW ON THE LATEST BAR ({', '.join(sorted(lastbar))}): {len(today)}"); [print("  *", a) for a in today]
        print(f"EARLIER EVENTS SINCE THE {REBUILD} START (already reported on earlier days): {len(earlier)}"); [print("  -", a) for a in earlier]
    else:
        for a in alerts: print("  *", a)
