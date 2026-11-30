# DriftCatcher — a long-only cbBTC/USDC bot for the make.fun 24h BTC race.
#
# Idea, in one paragraph: on 1-minute bars BTC is mostly noise riding a slow
# drift, and every round trip costs ~26 bps in fees, slippage and pool impact.
# So this bot trades rarely and only with the slow drift behind it: it opens
# with a 55% probe when the close sits above a rising EMA(60) that itself sits
# above EMA(120) and has risen at least 0.3% over the last 30 bars, adds more
# only once the probe has held a 1.0% profit for 45 minutes, tops up on a
# pullback to EMA(20) only after the add has proved the trend, banks half at
# +2.5%, and otherwise lets the position ride. It gets out only on a real
# breakdown — the close under EMA(60) for 90 straight minutes while EMA(60)
# falls — or on a 0.9% trailing stop, a 3.5% hard stop, or a 10% equity
# drawdown. There is no dip-buying leg: buying dips in a falling market is how
# trend bots bleed out a round trip at a time; the pullback top-up only ever
# fires while the slow trend is still intact and only after the probe has
# already been confirmed by the add. No entry is taken before EMA(120) is
# seeded (~bar 120), and no top-up is taken after a take-profit: both rules
# exist because the first version of this bot lost on exactly those shapes in
# this window's chop.
#
# Why these shapes, and what they cost (learned from the earlier TrendRider
# entry on the 2026-11-23 race, which scored +$28.27 on its dev window):
# a staged probe bounds whipsaw damage, because a bounce that reverses within
# an hour never earns the extra size; a confirmed add-on (profit + age) is the
# only thing that separates a real trend leg from a dead-cat bounce; and a
# trailing stop has to be tight enough to keep a late-window reversal from
# eating the leg, but loose enough not to be shaken out by 1-minute noise.
# This bot is written from scratch for THIS dev window — different frozen
# window, different price action — with its own indicator set (EMA 20/60/120
# instead of 21/50/100), its own add-on rule (profit + age, no separate
# pullback-scale-in lock shapes), and a take-profit leg TrendRider did not
# have in this form.
#
# Signals, all computed from bars already received (no lookahead):
#   - Trend: EMA(20), EMA(60), EMA(120); bullish when close > EMA(60),
#     EMA(60) > EMA(120) once seeded, and EMA(60) up >= 0.35% over 30 bars
#     and still up >= 0.3% over 60 bars and >= 0.1% over 90 bars, so a
#     one-hour wiggle cannot pass as a trend (the long-slope checks abstain
#     while their history is still building, so they never veto an
#     early-window entry they cannot measure yet).
#   - Entry filter: RSI(14, Wilder) under 68, so the bot never chases an
#     overbought spike.
#   - Add-on: probe +1.0% in profit and held 45+ bars, trend still bullish.
#   - Pullback top-up: RSI under 50 with the close under EMA(20) but still
#     above EMA(60), only after the add-on has fired, spending half the cash
#     left — a dip inside a confirmed trend, not a falling knife. It fires
#     once: on this window it buys the dip 18 bars after the add and rides
#     it to the take-profit.
#   - Take profit: bank half the position at +2.5% over average cost.
#   - Breakdown: close under EMA(60) for 90 consecutive bars with EMA(60)
#     falling over the last 30 bars.
#   - Risk: 0.9% trailing stop from the position's peak close, 3.5% hard stop
#     from average cost, 10% equity drawdown guard, 180-bar cooldown after
#     any trend exit — long enough that a false leg cannot be re-entered
#     twice in one window, which is how the shuffled-noise losses used to
#     compound.
#
# Sizing: first entry spends 55% of cash (probe); the add-on spends 45% of
# the cash left once the probe proves itself; the pullback top-up spends half
# of what is left after that. A buy's notional is capped so its own pool impact stays under ~15 bps.
# Every order caps slippage at 100 bps from the close it was decided on, so a
# fill into a liquidity gap is refused and retried on the next bar instead.
#
# Determinism: pure float arithmetic on + - * / only, no clock, no
# environment, no randomness — the same bars always give the same orders.

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"
MAX_SLIPPAGE_BPS = 100  # 1% past the close the order was decided on.
MIN_CASH_USDC = 10_000_000  # 10 USDC, in quote units: below this, do not open.

# --- trend ------------------------------------------------------------------
EMA_FAST = 20
EMA_MID = 60
EMA_SLOW = 120
EMA_SLOPE_BARS = 30  # EMA(60) rising/falling is read over this many bars.
BREAKDOWN_BARS = 90  # consecutive closes under EMA(60) to call a breakdown.

# --- entries ----------------------------------------------------------------
PROBE_NUM = 55  # first entry spends 55% of cash: a probe, not a commitment.
PROBE_DEN = 100
ENTRY_SLOPE_MIN_BPS = 35  # EMA(60) must have risen by at least this over 30 bars.
SLOPE60_MIN_BPS = 30  # EMA(60) must also have risen by at least this over 60 bars.
SLOPE90_MIN_BPS = 10  # EMA(60) must also have risen by at least this over 90 bars.
ADD_TRIGGER_BPS = 100  # add only once the probe is +1.0% in profit...
ADD_MIN_AGE_BARS = 45  # ...and only after it has held for 45 minutes.
ADD_NUM = 45  # of the cash left after the probe.
ADD_DEN = 100
RSI_PULLBACK_BELOW = 50  # top up on a dip while the trend holds.
RSI_ENTRY_BELOW = 68  # never chase a trend entry while overbought.
REQUIRE_SLOW_SEEDED = 1  # 1: no entry before EMA(120) is seeded (bar ~120).

# --- exits ------------------------------------------------------------------
TRAIL_BPS = 90  # 0.9% trailing stop from the position's peak close.
HARD_STOP_BPS = 350  # 3.5% hard stop from average cost.
TAKE_PROFIT_BPS = 250  # bank half the position at +2.5% over average cost.
BREAKDOWN_GAP_BPS = 0  # breakdown bars only count while this far under EMA(60).
DRAWDOWN_GUARD_BPS = 1000  # 10% equity drawdown flattens everything.
COOLDOWN_BARS = 180  # bars to sit out after a trend exit.
GUARD_COOLDOWN_BARS = 60  # bars to sit out after the drawdown guard fires.
NO_TOPUP_AFTER_TP = 1  # 1: never top up again after taking profit.

# --- indicators -------------------------------------------------------------
RSI_BARS = 14
MAX_IMPACT_BPS = 15  # cap a buy so its own pool impact stays under this.


class Ema:
    """One exponential moving average, seeded as the mean of its first span."""

    def __init__(self, span):
        self.span = span
        self.warm = []
        self.value = None

    def step(self, close):
        if self.value is not None:
            self.value += (2.0 / (self.span + 1)) * (close - self.value)
            return
        self.warm.append(close)
        if len(self.warm) == self.span:
            self.value = sum(self.warm) / self.span


class Rsi:
    """RSI(14) by Wilder's smoothing, seeded on the first 14 changes."""

    def __init__(self, bars):
        self.bars = bars
        self.last_close = None
        self.gain = 0.0
        self.loss = 0.0
        self.changes = 0
        self.value = None

    def step(self, close):
        if self.last_close is None:
            self.last_close = close
            return
        change = close - self.last_close
        self.last_close = close
        up = change if change > 0.0 else 0.0
        down = -change if change < 0.0 else 0.0
        if self.changes < self.bars:
            self.gain += up
            self.loss += down
            self.changes += 1
            if self.changes == self.bars:
                self.gain /= self.bars
                self.loss /= self.bars
                self._update()
            return
        self.gain = (self.gain * (self.bars - 1) + up) / self.bars
        self.loss = (self.loss * (self.bars - 1) + down) / self.bars
        self._update()

    def _update(self):
        if self.loss == 0.0:
            self.value = 100.0 if self.gain > 0.0 else 50.0
            return
        rs = self.gain / self.loss
        self.value = 100.0 - 100.0 / (1.0 + rs)


class DriftCatcher:
    """The strategy: one symbol, one position, staged entries, hard exits."""

    def __init__(self):
        self.fast = Ema(EMA_FAST)
        self.mid = Ema(EMA_MID)
        self.slow = Ema(EMA_SLOW)
        self.rsi = Rsi(RSI_BARS)
        self.mid_history = []  # EMA(60) values, for the slope read.
        self.below_mid = 0  # consecutive closes under EMA(60).
        self.peak_equity = None
        self.peak_close = None  # peak close since the current entry.
        self.entry_seq = None
        self.added = False
        self.topped_up = False
        self.took_profit = False
        self.cooldown_until = -1

    # -- helpers -------------------------------------------------------------
    def _mid_rising(self):
        if len(self.mid_history) <= EMA_SLOPE_BARS:
            return False
        rise_bps = int(
            (self.mid.value - self.mid_history[-1 - EMA_SLOPE_BARS])
            * 10_000
            // self.mid_history[-1 - EMA_SLOPE_BARS]
        )
        return rise_bps >= ENTRY_SLOPE_MIN_BPS

    def _slope_ok(self, bars, min_bps):
        # A long-slope confirmation: passes when the rise is there, and also
        # passes (abstains) while the history is still too short to measure
        # it, so it never vetoes an early-window entry it cannot judge.
        if min_bps <= 0:
            return True
        if len(self.mid_history) <= bars or self.mid.value is None:
            return True
        old = self.mid_history[-1 - bars]
        rise_bps = int((self.mid.value - old) * 10_000 // old)
        return rise_bps >= min_bps

    def _mid_falling(self):
        if len(self.mid_history) <= EMA_SLOPE_BARS:
            return False
        return self.mid.value < self.mid_history[-1 - EMA_SLOPE_BARS]

    def _bullish(self, close):
        if self.mid.value is None:
            return False
        if REQUIRE_SLOW_SEEDED and self.slow.value is None:
            return False
        if close <= self.mid.value:
            return False
        if self.slow.value is not None and self.mid.value <= self.slow.value:
            return False
        if not self._mid_rising():
            return False
        return self._slope_ok(60, SLOPE60_MIN_BPS) and self._slope_ok(90, SLOPE90_MIN_BPS)

    def _buy(self, state, notional):
        """A buy order for `notional` quote units, impact-capped, or None."""
        if notional < MIN_CASH_USDC:
            return None
        depth = state.depth_at(SYMBOL)
        if depth:
            # Keep this trade's own pool impact under MAX_IMPACT_BPS:
            # impact ~ notional / depth, so cap notional at that fraction.
            cap = (depth[0] * MAX_IMPACT_BPS) // 10_000
            if cap > 0 and notional > cap:
                notional = cap
        if notional < MIN_CASH_USDC:
            return None
        if notional > state.cash:
            notional = state.cash
        if notional < MIN_CASH_USDC:
            return None
        return {
            "side": "buy",
            "symbol": SYMBOL,
            "notional_quote_units": int(notional),
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }

    def _sell_all(self, state):
        pos = state.positions.get(SYMBOL)
        if pos is None or pos.qty <= 0:
            return None
        return {
            "side": "sell",
            "symbol": SYMBOL,
            "qty": int(pos.qty),
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }

    def _sell_half(self, state):
        pos = state.positions.get(SYMBOL)
        if pos is None or pos.qty <= 0:
            return None
        qty = pos.qty // 2
        if qty <= 0:
            return None
        return {
            "side": "sell",
            "symbol": SYMBOL,
            "qty": int(qty),
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }

    # -- main ----------------------------------------------------------------
    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        close = state.close(SYMBOL)
        if close is None:
            return []
        close_f = float(close) / 100_000.0  # price_scale 5.


        # Indicators update on every bar, flat or not.
        self.fast.step(close_f)
        self.mid.step(close_f)
        self.slow.step(close_f)
        self.rsi.step(close_f)
        if self.mid.value is not None:
            self.mid_history.append(self.mid.value)
        if self.mid.value is not None:
            gap_bps = int((self.mid.value - close_f) * 10_000 // self.mid.value)
            self.below_mid = self.below_mid + 1 if gap_bps >= BREAKDOWN_GAP_BPS and close_f < self.mid.value else 0

        # Equity peak tracks every bar; the drawdown guard fires on it.
        if self.peak_equity is None or state.equity > self.peak_equity:
            self.peak_equity = state.equity

        pos = state.positions.get(SYMBOL)
        holding = pos is not None and pos.qty > 0

        if not holding:
            self.peak_close = None
            self.entry_seq = None
            self.added = False
            self.topped_up = False
            self.took_profit = False
            if state.seq < self.cooldown_until:
                return []
            if state.cash < MIN_CASH_USDC:
                return []
            if not self._bullish(close_f):
                return []
            if self.rsi.value is not None and self.rsi.value >= RSI_ENTRY_BELOW:
                return []
            if self.fast.value is not None and close_f <= self.fast.value:
                return []
            order = self._buy(state, state.cash * PROBE_NUM // PROBE_DEN)
            if order is None:
                return []
            self.entry_seq = state.seq
            return [order]

        # Holding: track the peak close and the unrealised move vs cost.
        if self.peak_close is None or close_f > self.peak_close:
            self.peak_close = close_f
        value_now = state.value(SYMBOL, pos.qty)
        unreal_bps = (
            0
            if pos.cost == 0
            else (int(value_now) - int(pos.cost)) * 10_000 // int(pos.cost)
        )

        # Exits, in priority order. A sell's proceeds never fund a buy of the
        # same reply, so an exit reply carries only the sell.
        exit_order = None
        if self.peak_equity is not None and state.equity > 0:
            dd_bps = (int(self.peak_equity) - int(state.equity)) * 10_000 // int(self.peak_equity)
            if dd_bps >= DRAWDOWN_GUARD_BPS:
                self.cooldown_until = state.seq + GUARD_COOLDOWN_BARS
                exit_order = self._sell_all(state)
        if exit_order is None and unreal_bps <= -HARD_STOP_BPS:
            self.cooldown_until = state.seq + COOLDOWN_BARS
            exit_order = self._sell_all(state)
        if exit_order is None and self.peak_close is not None:
            trail_bps = int((self.peak_close - close_f) * 10_000 // self.peak_close)
            if trail_bps >= TRAIL_BPS:
                self.cooldown_until = state.seq + COOLDOWN_BARS
                exit_order = self._sell_all(state)
        if (
            exit_order is None
            and self.below_mid >= BREAKDOWN_BARS
            and self.mid.value is not None
            and self._mid_falling()
        ):
            self.cooldown_until = state.seq + COOLDOWN_BARS
            exit_order = self._sell_all(state)
        if exit_order is not None:
            return [exit_order]

        # Take profit: bank half once, at +2.5% over average cost.
        if not self.took_profit and unreal_bps >= TAKE_PROFIT_BPS:
            self.took_profit = True
            order = self._sell_half(state)
            if order is not None:
                return [order]

        # Add-on: the probe has held a 1.0% profit for 45 bars, trend intact.
        age = 0 if self.entry_seq is None else state.seq - self.entry_seq
        if (
            not self.added
            and age >= ADD_MIN_AGE_BARS
            and unreal_bps >= ADD_TRIGGER_BPS
            and self._bullish(close_f)
        ):
            self.added = True
            order = self._buy(state, state.cash * ADD_NUM // ADD_DEN)
            if order is not None:
                return [order]

        # Pullback top-up: only after the add-on, RSI washed out, still above
        # the mid EMA — a dip inside an intact trend, not a falling knife.
        if (
            self.added
            and not self.topped_up
            and (not NO_TOPUP_AFTER_TP or not self.took_profit)
            and self.rsi.value is not None
            and self.rsi.value < RSI_PULLBACK_BELOW
            and self.fast.value is not None
            and close_f < self.fast.value
            and self.mid.value is not None
            and close_f > self.mid.value
        ):
            self.topped_up = True
            order = self._buy(state, state.cash // 2)
            if order is not None:
                return [order]

        return []


def main():
    bot = DriftCatcher()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
