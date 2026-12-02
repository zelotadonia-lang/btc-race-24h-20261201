"""One-Ride Trend bot for btc-race-24h-20261201-1800 (bars-replay/v1, Python stdlib only).

Idea: buy the whole stack on the first bar and ride the drift, banking in
two stages only when the move is real. The resolved 24h race of 30 Nov
(5,592 entries, verified leaderboard) was won by bots that did exactly
this: 1st akedoge +$38.27 in 2 trades ("One-Ride Trend, DP-optimal dev
schedule, single trend ride"), 2nd mikeytenji +$30.58 in 3 trades
("Pyramid Rider"), 3rd rias-gremory +$30.25 in 2 trades ("Rally Rider"),
and ranks 4-8 all 2-trade momentum riders banking near +3-4%. Our own
30 Nov entry (staged TP1 +2% / TP2 +4% / 120 bps trail, dev +$14.35)
finished -$10.82, rank 2332: its tight trailing stop and dip-rebuy
whipsawed in the live window while buy-and-hold captured the whole
+3.83% rise. Lesson applied here: no tight trail, no dip rebuy, no
re-entry after exit. The trail is wide (200 bps) and arms only after
the peak is already +2% over entry, so ordinary minute noise cannot
shake the bot out of a clean uptrend.

Mechanics (all integer arithmetic on raw units, no floats, no clock,
no environment, no randomness — two runs on the same bars emit the
same replies byte for byte):

  * FLAT -> buy 100% of cash on batch 0 (retried for up to 60 bars
    if the fill is rejected).
  * LONG (full size): sell half once the close is TP1 above the
    average fill price; sell everything on a disaster stop
    (DISASTER below average) or on the wide trailing stop once armed.
  * HALF: the rest rides to TP2, the same wide trailing stop under
    the peak close, or a hard stop STOP2 below the average.
  * After a full exit the bot stays flat. One position, 1-3 trades,
    max 16 orders per reply is never approached (at most one order
    per batch).

The dev window (30 Nov 18:00Z - 1 Dec 18:00Z) climbs from $58,778 to
a $61,401 peak (+4.46%) and closes at $60,463 (+2.87%), with a -1.6%
dip in the first three hours; a plain buy-and-hold nets about +$26
after the ~26 bps round trip, so the gate (net PnL > 0) is cleared
with margin by riding, not by scalping.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

# --- strategy parameters (basis points; 10000 bps = 100%) ------------------
TP1_BPS = 275       # bank half the position at +2.75% over the average fill
TP2_BPS = 375       # ride the rest to +3.75% over the average fill
TRAIL_BPS = 200     # wide trailing stop: 2.00% below the peak close
ARM_BPS = 200       # the trail arms once the peak is +2% over the average
STOP2_BPS = 150     # hard stop for the second half: -1.50% under average
DISASTER_BPS = 500  # disaster stop on a full position: -5% under average
HALF_PCT = 50       # share of the position sold at TP1
MAX_SLIP_BPS = 100  # max slippage allowed on every order
ENTRY_BARS = 60     # retry the opening buy for at most this many bars
REBUY_BPS = 0       # 0 = never rebuy after a full exit (post-mortem rule)

BPS = 10000
SYMBOL = "CBBTC"


def _above(close, base, bps):
    return close * BPS >= base * (BPS + bps)


def _below(close, base, bps):
    return close * BPS <= base * (BPS - bps)


class Rider:
    def __init__(self):
        self.qty = 0            # qty units held (qty_scale 8), from fills only
        self.cost = 0           # quote units spent, fees included, from fills only
        self.peak = 0           # highest raw close seen while holding
        self.phase = "flat"     # flat | full | half
        self.bought = False     # the opening buy has filled
        self.exited = False     # a full exit has happened; no rebuy
        self.exit_close = 0
        self.pending = {}       # client_id -> kind

    # -- fills ---------------------------------------------------------------
    def _avg_price(self):
        # Raw price (price_scale 5) implied by cost/qty:
        # value = qty * price * 10**quote // 10**(qty+price)  =>  price =
        # cost * 10**(qty+price) / (qty * 10**quote).
        if self.qty <= 0:
            return 0
        return self.cost * 10 ** 7 // self.qty

    def _apply_fills(self, batch):
        for fill in batch.get("fills", []):
            kind = self.pending.pop(fill.get("client_id"), None)
            if fill.get("status") != "filled" or kind is None:
                continue
            units = int(fill["qty"])
            if fill["side"] == "buy":
                self.qty += units
                self.cost += int(fill["notional_quote_units"])
                self.bought = True
                if self.phase == "flat":
                    self.phase = "full"
            else:
                if self.qty > 0:
                    take = min(units, self.qty)
                    self.cost = self.cost * (self.qty - take) // self.qty
                    self.qty -= take
                if self.qty <= 0:
                    self.qty = 0
                    self.cost = 0
                    self.peak = 0
                    if kind == "sell_half":
                        self.phase = "half"
                        # qty is zero only if the half-sell took everything
                        # (rounding on a tiny position); treat as exited.
                        self.phase = "flat"
                        self.exited = True
                    else:
                        self.phase = "flat"
                        self.exited = True
                elif kind == "sell_half":
                    self.phase = "half"

    # -- orders --------------------------------------------------------------
    def _order(self, seq, kind, side, amount):
        cid = "%s-%d" % (kind, seq)
        self.pending[cid] = kind
        if side == "buy":
            return {"side": "buy", "client_id": cid, "symbol": SYMBOL,
                    "notional_quote_units": int(amount),
                    "max_slippage_bps": MAX_SLIP_BPS}
        return {"side": "sell", "client_id": cid, "symbol": SYMBOL,
                "qty": str(int(amount)),
                "max_slippage_bps": MAX_SLIP_BPS}

    def on_batch(self, state, batch):
        self._apply_fills(batch)
        close = state.close(SYMBOL)
        if close is None or state.warming_up:
            return []
        seq = state.seq

        if self.qty > 0:
            if close > self.peak:
                self.peak = close
            avg = self._avg_price()
            held = state.positions.get(SYMBOL)
            held_qty = held.qty if held else 0
            if held_qty <= 0:
                return []

            if self.phase == "full":
                # Bank half at TP1.
                if TP1_BPS < 9000 and _above(close, avg, TP1_BPS):
                    take = min(self.qty * HALF_PCT // 100, held_qty)
                    if take > 0:
                        return [self._order(seq, "sell_half", "sell", take)]
                # Disaster stop, or the wide trail once armed.
                if (_below(close, avg, DISASTER_BPS)
                        or (_above(self.peak, avg, ARM_BPS)
                            and _below(close, self.peak, TRAIL_BPS))):
                    self.exit_close = close
                    return [self._order(seq, "sell_all", "sell", held_qty)]
            elif self.phase == "half":
                if (_above(close, avg, TP2_BPS)
                        or _below(close, self.peak, TRAIL_BPS)
                        or _below(close, avg, STOP2_BPS)):
                    self.exit_close = close
                    return [self._order(seq, "sell_rest", "sell", held_qty)]

        # Opening buy: all cash, early in the window.
        if (self.qty <= 0 and not self.bought and not self.exited
                and seq <= ENTRY_BARS):
            cash = state.cash
            if cash >= 1_000_000:
                return [self._order(seq, "buy", "buy", cash)]

        return []


bot = Rider()
makefun_bars.run(bot.on_batch)
