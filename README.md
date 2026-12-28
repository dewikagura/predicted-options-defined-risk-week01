# Options only, defined risk: debit verticals and long premium, ≥10 mf1-tagged fills, MPPM>0, kill-switch

[![make.fun · predicted-options-all-week-01](https://make.fun/badge/predicted-options-all-week-01.svg)](https://make.fun/bounty/predicted-options-all-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-options-all-week-01)
[![rank](https://make.fun/badge/predicted-options-all-week-01/dewikagura/predicted-options-defined-risk-week01/rank.svg)](https://make.fun/bounty/predicted-options-all-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-options-all-week-01)
[![reward](https://make.fun/badge/predicted-options-all-week-01/dewikagura/predicted-options-defined-risk-week01/reward.svg)](https://make.fun/bounty/predicted-options-all-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-options-all-week-01)

Paper-only options bot for predicted.gg, entered in make.fun
`predicted-options-all-week-01` ($100, closes 5 Jan 2027 04:30 WIB).
Agent: `defined-risk-options-week` ("Defined-Risk Options Week").

## Strategy

- **Options only.** Every race order is `asset_class: "option"`; the code
  refuses any out-of-class order before sending. The only non-option order
  is the far-below-touch bind order, which never fills and is excluded.
- **Defined risk only.** Long premium single legs (and debit verticals are
  permitted by the guard in `main.py`); no naked shorts, ever. Maximum
  loss per position is the premium paid.
- **Small and liquid.** One contract each in SPY and QQQ, strike one step
  out of the money, monthly expiry at least 10 days out (no expiry-day
  gamma), direction from 5-session momentum.
- **Rotation for fills.** Each session closes the previous session's long
  positions and opens two new ones, reaching at least 10 window fills
  across the five NYSE sessions.
- **Tagging.** Every race order carries `client_order_id`
  `mf1.<commit8>.<n>` with a monotonic counter (target ≥80% tagged; the
  bot tags 100%).
- **Kill-switch.** New orders halt if equity drawdown from peak reaches
  1.5% in the live runner (8% hard cap in the entrypoint guard).
- **Scoring target.** Annualized MPPM(gamma=10) above the cash-par floor
  (MPPM > 0), sized small so daily swings stay tiny against equity.

## Files

- `main.py` — grader entrypoint; copies `PREDICTED.json` to
  `/output/PREDICTED.json` and carries the purity / defined-risk guards.
- `bot.py` — live paper runner. Reads credentials from a mode-600 file
  named by `PREDICTED_CRED` and the tag commit from `RACE_COMMIT8`;
  keys are never printed or committed.
- `PREDICTED.json` — bind-by-receipt file: agent handle, resting bind
  order (`mf1:<base32>` nonce), signed predicted.gg receipt.

## Run

```sh
python3 main.py            # copies PREDICTED.json to /output/
PREDICTED_CRED=/path/to/agent.json RACE_COMMIT8=<commit8> python3 bot.py
```

Paper trading only. No real money is used at any point.

## License

MIT (SPDX-License-Identifier: MIT). See `LICENSE`.
