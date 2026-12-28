#!/usr/bin/env python3
"""Live paper runner: options only, defined risk (long premium only).

Each run (inside a regular NYSE session):
1. Refuses to trade if equity drawdown from peak hits the kill-switch.
2. Closes long option positions opened on earlier sessions (sell to close).
3. Opens at most two new long single-leg positions (SPY and QQQ),
   direction from 5-session momentum, expiry at least 10 days out,
   one contract each. Maximum loss per position is the premium paid.
Every order is asset_class=option and tagged mf1.<commit8>.<n>.
Credentials are read from a mode-600 file named by PREDICTED_CRED and
are never printed or committed. Paper only; no real money.
"""
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

API = "https://api.predicted.gg"
STATE = os.environ.get("BOT_STATE", os.path.expanduser(
    "~/workspace/makefun/predicted-options-all-week-01-state.json"))
KILL_DRAWDOWN = 0.015
UNDERLYINGS = ("SPY", "QQQ")
STRIKE_STEP = {"SPY": 5, "QQQ": 5}
HOLIDAYS = {"2027-01-01"}


def http(method, path, key=None, body=None, url=None):
    cmd = ["curl", "-s", "--max-time", "30", "-w", "\nHTTP:%{http_code}"]
    if key:
        cmd += ["-H", "Authorization: Bearer " + key]
    if body is not None:
        cmd += ["-H", "Content-Type: application/json", "-X", method,
                "-d", json.dumps(body)]
    cmd.append(url or (API + path))
    r = subprocess.run(cmd, capture_output=True, text=True)
    out, _, code = r.stdout.rpartition("\nHTTP:")
    try:
        return int(code), json.loads(out)
    except Exception:
        return int(code or 0), {"raw": out[:300]}


def load_state():
    if os.path.exists(STATE):
        with open(STATE) as fh:
            return json.load(fh)
    return {"n": 0, "peak_equity": 100000.0, "fills": 0, "log": []}


def save_state(st):
    tmp = STATE + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(st, fh, indent=2)
    os.replace(tmp, STATE)


def nyse_open(now_utc):
    # EST (UTC-5) throughout this race window.
    et = now_utc - timedelta(hours=5)
    if et.weekday() >= 5 or et.strftime("%Y-%m-%d") in HOLIDAYS:
        return False
    mins = et.hour * 60 + et.minute
    return 9 * 60 + 35 <= mins <= 15 * 60 + 50


def yahoo_closes(symbol):
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/%s"
           "?interval=1d&range=1mo" % symbol)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.load(resp)
    result = data["chart"]["result"][0]
    closes = [c for c in result["indicators"]["quote"][0]["close"] if c]
    price = result["meta"]["regularMarketPrice"]
    return price, closes


def occ_symbol(underlying, expiry, kind, strike):
    return "%s%s%s%08d" % (underlying, expiry.strftime("%y%m%d"),
                           "C" if kind == "call" else "P",
                           int(round(strike * 1000)))


def pick_expiry(now_utc):
    # Third Friday at least 10 days out (liquid monthly), else +14d Friday.
    day = now_utc.date() + timedelta(days=10)
    while True:
        if day.weekday() == 4 and 15 <= day.day <= 21:
            return day
        day += timedelta(days=1)


def place(key, st, commit8, symbol, side, qty):
    st["n"] += 1
    tag = "mf1.%s.%d" % (commit8, st["n"])
    body = {"client_order_id": tag, "symbol": symbol,
            "asset_class": "option", "side": side, "qty": str(qty),
            "type": "market", "time_in_force": "gtc"}
    code, resp = http("POST", "/v1/orders", key, body)
    order = resp.get("order", resp) if isinstance(resp, dict) else {}
    entry = {"tag": tag, "symbol": symbol, "side": side, "qty": str(qty),
             "http": code, "status": order.get("status"),
             "filled_qty": order.get("filled_qty"),
             "avg_price": order.get("avg_fill_price") or order.get("filled_avg_price"),
             "code": resp.get("code") if isinstance(resp, dict) else None,
             "at": datetime.now(timezone.utc).isoformat()}
    st["log"].append(entry)
    if str(order.get("filled_qty") or "0") not in ("0", "0.0", "None"):
        st["fills"] += 1
    print(json.dumps(entry))
    return entry


def main():
    cred_path = os.environ["PREDICTED_CRED"]
    commit8 = os.environ["RACE_COMMIT8"][:8]
    with open(cred_path) as fh:
        cred = json.load(fh)
    key = cred["api_key"]
    st = load_state()
    now = datetime.now(timezone.utc)
    if not nyse_open(now):
        print("outside NYSE regular session; no orders")
        return 0
    code, acct = http("GET", "/v1/account", key)
    equity = float(acct.get("equity", 0))
    st["peak_equity"] = max(st["peak_equity"], equity)
    drawdown = 1.0 - equity / st["peak_equity"] if st["peak_equity"] else 0
    print("equity %.2f peak %.2f drawdown %.4f fills %d" %
          (equity, st["peak_equity"], drawdown, st["fills"]))
    if drawdown >= KILL_DRAWDOWN:
        print("KILL-SWITCH: drawdown limit reached; no new orders")
        save_state(st)
        return 0
    code, pos = http("GET", "/v1/positions", key)
    items = pos.get("items", []) if isinstance(pos, dict) else []
    today = now.strftime("%Y-%m-%d")
    if "--flatten" in sys.argv:
        for p in items:
            qty = float(p.get("qty") or 0)
            if qty > 0 and p.get("asset_class") in (None, "option"):
                place(key, st, commit8, p["symbol"], "sell", int(qty))
                time.sleep(2)
        save_state(st)
        print("flattened")
        return 0
    if st.get("last_run_day") == today:
        print("already ran today; no duplicate orders")
        save_state(st)
        return 0
    # Close long option positions from earlier sessions first.
    for p in items:
        if p.get("asset_class") not in (None, "option"):
            print("non-option position present, refusing to touch:", p.get("symbol"))
            continue
        qty = float(p.get("qty") or 0)
        if qty > 0:
            place(key, st, commit8, p["symbol"], "sell", int(qty))
            time.sleep(2)
    # Open today's defined-risk long premium positions.
    expiry = pick_expiry(now)
    for und in UNDERLYINGS:
        price, closes = yahoo_closes(und)
        mom = closes[-1] / closes[-6] - 1.0 if len(closes) >= 6 else 0.0
        kind = "call" if mom >= 0 else "put"
        step = STRIKE_STEP[und]
        strike = round(price / step) * step
        if kind == "call":
            strike += step
        else:
            strike -= step
        symbol = occ_symbol(und, expiry, kind, strike)
        print("%s price %.2f mom5 %.4f -> %s" % (und, price, mom, symbol))
        place(key, st, commit8, symbol, "buy", 1)
        time.sleep(2)
    st["last_run_day"] = today
    save_state(st)
    return 0


if __name__ == "__main__":
    sys.exit(main())
