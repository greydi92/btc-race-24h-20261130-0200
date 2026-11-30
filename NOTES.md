# DriftCatcher — notes (btc-race-24h-20261130-0200, $100, top 50, FREE)

Deadline: 1 Dec 2026 04:48 WIB. Race window: 24h starting 15 min after deadline.
Dev gate: net PnL > 0 on the frozen dev window (1,440 1-min bars).

## Final state (after iterate R2)

- Official `grade-local` (kit CLI, `--driver process --worktree`, Python 3.13.18):
  net PnL **+17.218852 USDC**, 5 trades, win rate 1.0, max drawdown 0.66%,
  fees $0.71, guardrails met. **L1 regrade reproduced byte for byte**
  (determinism PASS). action_log_sha256
  `103044d54a0a81dfd5001b9aa21f835b694ea691c95228d16c238e2e30f4e069`,
  result_sha256 `fcab91096ca1934f463943b24a9ed02df7af5841de8b9df1f8c154776353cd67`
  (local result hash differs from the server's — server grader runs node
  v26.13.1; score itself is unaffected).
- Dev fills (sim trace, identical to the grade): BUY $550 @ $59,051.93 bar 836
  (probe), BUY $202.50 @ $59,913.52 bar 943 (add-on), BUY $123.75 @ $59,448.87
  bar 959 (pullback top-up), SELL 0.0074 BTC @ $60,804.04 bar 1241 (take
  profit half), SELL 0.0074 BTC @ $60,233.56 bar 1347 (trailing-stop exit).
  Final cash $1,017.22.
- Stress (offline sim.py replay, same bars): rev −1.92, shuf −2.97 / +1.36 /
  −5.81 / −2.87 (mean −2.57, worst −5.81), first +0.00, last +17.42,
  chop +0.00, crash −3.32, up +26.19, whip −17.79. Stress mean +2.94,
  worst window whipsaw −17.79.

## Iterate round 2 (final round, 30 Nov 2026 ~06:00 WIB)

One measured change adopted: **ADD_TRIGGER_BPS 60 → 100** — the add-on now
fires only once the probe holds +1.0% profit (was +0.6%), still after 45 bars.
Effect, measured on all 12 sim windows: dev PnL unchanged (+$17.22, same 5
fills to the cent), shuffled-noise mean −3.64 → −2.57, shuffled worst
−7.31 → −5.81, every other window identical. Mechanism: a higher profit
threshold before adding size filters out adds into dead-cat bounces on noise
windows, while the dev leg's probe is already ≥+1.0% when the 45-bar age
gate opens, so the dev add fires at the same bar.

Tested and REJECTED in R2 (all measured with sim.py on the full window set;
do not re-test without a new idea):
- probe-only tighter trailing stop (50/60 bps while unadded): dev goes
  NEGATIVE (−6.41 / −7.73) — shakes the probe out before the add can fire.
  Whip improves (−12.02) but the dev gate fails, so it is dead.
- Shorter post-exit cooldown 120/90 bars (was 180): dev unchanged, whipsaw
  −25.79 / −26.09 (much worse), shuffled worse. Dead.
- Bigger probe 70% (was 55%): dev +19.32 but whipsaw −23.13, crash −4.49,
  shuffled worse, stress mean +2.49. Dead — more size = more variance.
- TRAIL_BPS 110: dev +16.34. TRAIL_BPS 70: dev −8.12. TP 300: dev +12.56.
  TP 200: dev +15.31. Top-up RSI 40: dev +15.14. Top-up RSI 45: dev
  unchanged, up leg +25.19 (worse). ENTRY_SLOPE 30: shuffled worst −14.50.
  ENTRY_SLOPE 45: dev +1.81. ADD_TRIGGER 40: no-op (age gate binds).
  ADD_TRIGGER 120: same as 100 but shuffled mean slightly worse (−2.78).
  Top-up slope gate (top-up only while 30-bar slope still strong): no-op —
  the gate never binds when the top-up fires. HARD_STOP 250: no-op.

Known weakness (honest): whipsaw −17.79 is a regression vs the builder's
+18.24 — the 180-bar cooldown plus the staged add keep the bot in legs that
reverse. No tested variant fixed it without breaking the dev gate. The race
window needs at least one real trend leg to pay; a flat/choppy race window
pays ~$0 and the bot sits out (chop +0.00, first 12h +0.00).

## History

- Builder: DriftCatcher v1, dev +$15.98 (4 trades), stress worst −$10.77.
- Iterate R1: second-leg pullback top-up (half remaining cash, RSI<50),
  tighter slope filter (0.35%/30 + 0.3%/60 + 0.1%/90), 180-bar cooldown.
  Dev +$17.22 (5 trades), crash −3.32, shuffled worst −$7.31.
- Iterate R2: ADD_TRIGGER 60 → 100 only. Dev +$17.22 unchanged, shuffled
  mean/worst improved. README refreshed to final numbers. Ready to submit.

## Tools

- Offline replay + sweep: `~/workspace/goals/make-fun-new-bounty-watch/hidden_files/btc-race-20261130/sim.py`
  and `sweep.py` (R1 variants), `/tmp/r2sweep.py` (R2 variants).
- Official grade: `node cli/makefun.mjs grade-local --kit . --bot <dir>
  --driver process --worktree` from inside the kit dir. Needs Python 3.13:
  `~/.local/share/uv/python/cpython-3.13-linux-x86_64-gnu/bin/python3.13`
  (uv-managed; /tmp/py313 is gone, do not rely on it).
- Python 3.12 (system) CANNOT run the bot — the kit runtime is Python 3.13.
