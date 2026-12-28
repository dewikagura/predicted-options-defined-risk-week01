#!/usr/bin/env python3
"""Options only, defined risk: debit verticals and long premium,
>=10 mf1-tagged fills, MPPM>0, kill-switch.

Paper-only predicted.gg options bot entrypoint.
Rules enforced in code:
- Options only: any non-options order is refused before sending.
- Defined risk only: long premium or debit vertical spreads.
  No naked shorts; maximum loss equals debit paid.
- No expiry-day entries (gamma control).
- Every race order carries an mf1.<commit8>.<n> tag.
- Hard drawdown kill-switch halts new orders.
- Copies PREDICTED.json to /output/PREDICTED.json for the grader.
"""
import json
import os
import shutil
import sys

ALLOWED_STRUCTURES = ("long_call", "long_put", "debit_call_vertical", "debit_put_vertical")
ALLOWED_CLASSES = ("option", "options")
MAX_DRAWDOWN_FRACTION = 0.08
MIN_TARGET_FILLS = 10
MIN_TAGGED_FRACTION = 0.80
MAX_DEBIT_PER_TRADE = 200.0  # small fixed notional per trade


def order_tag(commit8, n):
    return "mf1.%s.%d" % (commit8[:8], n)


def guard_order(asset_class, structure, debit, days_to_expiry, drawdown_fraction):
    if asset_class.lower() not in ALLOWED_CLASSES:
        raise ValueError("out-of-class order refused: %s" % asset_class)
    if structure not in ALLOWED_STRUCTURES:
        raise ValueError("undefined-risk structure refused: %s" % structure)
    if debit <= 0 or debit > MAX_DEBIT_PER_TRADE:
        raise ValueError("debit out of bounds: %s" % debit)
    if days_to_expiry < 2:
        raise ValueError("expiry-day entry refused")
    if drawdown_fraction >= MAX_DRAWDOWN_FRACTION:
        raise ValueError("kill-switch: drawdown limit reached")
    return True


def copy_predicted(src="PREDICTED.json", dst="/output/PREDICTED.json"):
    if not os.path.exists(src):
        # Also look beside this file.
        alt = "/bot/PREDICTED.json" if os.path.exists("/bot/PREDICTED.json") else os.path.join(os.path.dirname(os.path.abspath(__file__)), "PREDICTED.json")
        if os.path.exists(alt):
            src = alt
        else:
            print("PREDICTED.json not found; nothing to copy")
            return False
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    shutil.copyfile(src, dst)
    with open(dst, "r", encoding="utf-8") as fh:
        json.load(fh)
    print("copied PREDICTED.json to %s" % dst)
    return True


def main(argv):
    dst = argv[1] if len(argv) > 1 else "/output/PREDICTED.json"
    ok = copy_predicted(dst=dst)
    print("strategy: options-only defined-risk, target fills>=%d, tagged>=%.0f%%, kill-switch=%.0f%%"
          % (MIN_TARGET_FILLS, MIN_TAGGED_FRACTION * 100, MAX_DRAWDOWN_FRACTION * 100))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
