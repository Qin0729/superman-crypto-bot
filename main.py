#!/usr/bin/env python3
"""superman - predicted.gg paper trading bot.

Hourly EMA12/26 trend flip on BTC/ETH/SOL perps (OKX public 1h closes).
~$500 notional per coin, max 3 positions. Paper trading only.
API key from env CT_API_KEY (never commit a real key).
"""
import json, os, sys, time, urllib.request, urllib.error

BASE = "https://predicted.gg"
KEY = os.environ.get("CT_API_KEY", "")
COINS = {"BTC": ("BTC-PERP.HYPERLIQUID", 0.01),
         "ETH": ("ETH-PERP.HYPERLIQUID", 0.3),
         "SOL": ("SOL-PERP.HYPERLIQUID", 8.0)}

def call(method, path, payload=None):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(payload).encode() if payload else None,
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {KEY}"},
        method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:800]
    except Exception as e:
        return 0, str(e)[:200]

def ema(vals, n):
    k = 2 / (n + 1); e = vals[0]
    for v in vals[1:]:
        e = v * k + e * (1 - k)
    return e

def trend(coin):
    url = f"https://www.okx.com/api/v5/market/candles?instId={coin}-USDT-SWAP&bar=1H&limit=60"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    d = json.load(urllib.request.urlopen(req, timeout=20))
    closes = [float(c[4]) for c in reversed(d["data"])]
    return (1 if ema(closes, 12) > ema(closes, 26) else -1), closes[-1]

def main():
    if not KEY:
        print("CT_API_KEY not set; nothing to do"); return
    _, pos = call("GET", "/v1/positions")
    held = {it["symbol"]: float(it["qty"]) for it in pos.get("items", [])} \
        if isinstance(pos, dict) else {}
    ts = int(time.time())
    for coin, (sym, qty) in COINS.items():
        try:
            t, px = trend(coin)
        except Exception as e:
            print(coin, "market data unavailable", str(e)[:120]); continue
        cur = held.get(sym, 0.0)
        want = qty * t
        if abs(cur - want) < 1e-9:
            print(coin, "hold", cur, "trend", "long" if t > 0 else "short", "@", px)
            continue
        delta = want - cur
        side = "buy" if delta > 0 else "sell"
        payload = {"symbol": sym, "side": side, "type": "market",
                   "qty": str(abs(delta)),
                   "client_order_id": f"mf1.superman.{ts}.{coin}"}
        s, r = call("POST", "/v1/orders", payload)
        print(coin, side, abs(delta), s, r if s >= 400 else "ok")
    _, acct = call("GET", "/v1/account")
    if isinstance(acct, dict):
        print("equity", acct.get("equity"))

if __name__ == "__main__":
    main()
