[![make.fun · btc-race-24h-20261130-0200](https://make.fun/badge/btc-race-24h-20261130-0200.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![rank](https://make.fun/badge/btc-race-24h-20261130-0200/greydi92/btc-race-24h-20261130-0200/rank.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![reward](https://make.fun/badge/btc-race-24h-20261130-0200/greydi92/btc-race-24h-20261130-0200/reward.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)

# DriftCatcher — Slow-Drift cbBTC Bot with a Confirmed Probe Entry

Built for the [make.fun "Race a BTC trading bot live for 24 hours" bounty](https://make.fun/bounty/btc-race-24h-20261130-0200) — a long-only cbBTC/USDC bot that trades 1-minute bars, starting from $1,000 paper USDC. Join make.fun with referral code `qgn48q27`: https://make.fun/r/qgn48q27

## The idea

On 1-minute bars BTC is mostly noise riding a slow drift, and every round
trip costs ~26 bps in fees, slippage and pool impact. So DriftCatcher trades
rarely and only with the slow drift behind it: it opens with a 55% probe when
the close sits above a rising EMA(60) that itself sits above EMA(120) and has
risen at least 0.3% over the last 30 bars, adds more only once the probe has
held a 1.0% profit for 45 minutes, tops up on a pullback to EMA(20) only after
the add has proved the trend, banks half at +2.5%, and otherwise lets the
position ride. It exits only on a real breakdown — the close under EMA(60)
for 90 straight minutes while EMA(60) falls — or on a 0.9% trailing stop, a
3.5% hard stop, or a 10% equity drawdown. There is no dip-buying leg, no entry
before EMA(120) is seeded, and no top-up after a take-profit.

## Signals

- **Trend:** EMA(20), EMA(60), EMA(120). Bullish when close > EMA(60),
  EMA(60) > EMA(120) once seeded, and EMA(60) up >= 0.35% over 30 bars
  (and >= 0.3% over 60 bars, >= 0.1% over 90 bars).
- **Entry filter:** RSI(14, Wilder) under 68, so the bot never chases an
  overbought spike.
- **Staged entry:** the first entry is a 55% probe. The add-on spends 45% of
  the cash left only once the probe is +1.0% in profit after 45 bars with the
  trend still intact — a bounce that reverses within an hour never earns the
  extra size.
- **Pullback top-up:** RSI under 50 with the close under EMA(20) but still
  above EMA(60), only after the add-on has fired and only before any
  take-profit, spending half the cash left.
- **Take profit:** bank half the position at +2.5% over average cost.
- **Breakdown exit:** close under EMA(60) for 90 consecutive bars with
  EMA(60) falling over the last 30 bars.
- **Risk:** 0.9% trailing stop from the position's peak close, 3.5% hard stop
  from average cost, 10% equity drawdown guard (flattens everything, 60-bar
  cooldown), 30-bar cooldown after any trend exit.
- **Sizing:** first entry spends 55% of cash (probe); the add-on spends 45%
  of the cash left once the probe proves itself; the pullback top-up spends
  half of what is left. Buys are capped so their own pool impact stays under ~15 bps.
  Every order caps slippage at 100 bps from the close it was decided on.

All decisions use only bars already received (no lookahead). The bot is fully
deterministic: pure float arithmetic, no clock, no environment, no
randomness — the same bars always give the same orders.

## Local dev-window result

Graded with the kit CLI (`node cli/makefun.mjs grade-local --kit . --bot <dir>
--driver process --worktree`) on the frozen 24h dev window:

- **Net PnL: +$17.22 (+1.72%)** — passes the dev gate
- Trades: 5 (1 round trip) · Win rate: 100% · Max drawdown: 0.66% · Fees: $0.71
- The one round trip: probe $550 bought at bar 836 ($59,052, the start of the
  recovery leg), add-on $202.50 at bar 943 ($59,914), pullback top-up $123.75
  at bar 959 ($59,449), half banked at bar 1241 ($60,804, +2.5%), the rest
  exited on the trailing stop at bar 1347 ($60,234). The bot sat out the
  choppy first 12 hours entirely and did not chase the final leg into the
  closing drop.

## Stress tests

The dev window is only the gate — the race window decides the prizes. The bot
was replayed on 8 additional windows built from the kit's own bars
(time-reversed, return-shuffled with 4 seeds, first/second halves, flat chop,
−8% crash, +8% uptrend, violent whipsaw):

| Window | Net PnL |
|---|---|
| dev (full 24h) | **+17.22** |
| dev first 12h | +0.00 (no trade — sits out chop) |
| dev last 12h | +17.42 |
| chop (flat) | +0.00 (no trade) |
| crash (−8%) | −3.32 |
| uptrend (+8%) | +26.19 |
| whipsaw | −17.79 |
| reversed | −1.92 |
| shuffled (4 seeds) | −2.97 / +1.36 / −5.81 / −2.87 (mean −2.57) |
| **Stress mean (rev, first, last, chop, crash, up, whip)** | **+2.94** |
| **Worst window** | **−17.79 (whipsaw)** |

What the tuning found (coordinate sweep, ~30 variants, each graded on all 9
windows): the first version lost −$7.92 on dev — it entered the early chop
(breakdown exit fired on a 0.6% dip) and topped up at the top before the final
drop. Requiring EMA(120) seeded before any entry, a 0.3%/30-bar slope
minimum, and no top-up after a take-profit fixed all three. A tighter
trailing stop (0.9% vs 1.5%) kept more of the winning leg. A "stop after N
losing round trips" rule was tested and REJECTED: it cut the crash loss to
−5.35 but killed the uptrend leg (+21.45 → −5.97), because the uptrend's
first trip loses before the winning one. Iterate round 2 (final): requiring
the probe to hold +1.0% (was +0.6%) before the add-on left dev unchanged
(+$17.22) and improved shuffled noise (mean −$3.64 → −$2.57, worst −$7.31 →
−$5.81). A tighter probe-only trailing stop was tested and REJECTED — dev went
negative (−$6.41), it shakes the probe out before the add can fire. Shorter
post-exit cooldowns (90/120 bars, was 180) were REJECTED — whipsaw fell to
−$25.79. A bigger 70% probe was REJECTED — dev +$19.32 but whipsaw −$23.13.

Honest limits: the bot still loses in a hard crash (−3.32), on shuffled noise
(mean −2.57), and badly on violent whipsaw (−17.79 — worse than the builder's
+18.24, a regression from the 180-bar cooldown and the staged add keeping the
bot in reversing legs; no tested variant fixed it without breaking the dev
gate) — no trend bot wins those; the staged entry only bounds the damage. The
dev profit comes from a single leg, so the race window needs at least one real
trend leg to pay.

## Grade it locally

From inside the unpacked kit directory:

```sh
node cli/makefun.mjs grade-local --kit . --bot /path/to/this/dir --driver process --worktree
```

## Layout

- `main.py` — the bot (Python 3.13, stdlib only)
- `vendor/makefun_bars.py` — byte-for-byte copy of the kit's `sdk/makefun_bars.py`
- `README.md` — this file
- `LICENSE` — MIT
