# BTC Ledger bot: trend-following with drawdown guard (Python 3.13, stdlib only).
#
# Idea: the score is final BTC x (1 - worst drawdown), so the bot rides the
# broad drift of ETH/SOL/RAY vs BTC while stepping aside when the trend breaks.
# Per asset it holds at most one position, sized at a third of total holdings,
# and it only trades on confirmed trend changes - no churn on single candles.
#
# Rules, all in exact integer math on the pBTC price strings (never floats):
#   - ENTER (flat): close above the 40-candle simple moving average of closes
#     AND the candle closed up (close > open). The slow average keeps the bot
#     in cash through chop and downtrends; it only rides established trends.
#   - EXIT (long): close 3% below the 40-candle SMA (trend broken), or the
#     close 4% below the entry close (crash stop). Any exit sells 100%.
#   - No trade in the first 40 candles (no SMA yet); after that the bot may
#     enter on any step. It never trades on the very last step (an order
#     decided there never fills) - it simply holds, the end sale is automatic.
#
# Bookkeeping mirrors the replay engine: an order decided on a line fills at
# the open of that asset's next candle (t + 15 min). The bot tracks its own
# BTC balance and position quantities from its fills, so its estimate of
# total holdings E (balance + positions at latest closes) matches the engine
# and a buy is never sized beyond the free balance.
#
# Fully deterministic: no randomness, no wall clock, no dict-order dependence
# (assets are handled in arrival order; per-asset state is independent).

import json
import sys

STEP_MS = 15 * 60_000
HOLD = {"action": "hold"}

# --- strategy parameters (chosen on the practice window + a time-reversed
# downtrend check; the plateau K=40..64 / margin 300..350bps is flat, so the
# exact values are not fitted to one wiggle) ---
SMA_K = 40           # candles in the trend average (10 hours)
BUY_PCT = 33         # percent of total holdings per asset entry (~1/3 each)
STOP_BPS = 400       # exit if close falls 4% below entry (crash insurance)
TRAIL_BPS = 0        # no trailing stop (unused)
REQUIRE_UP = True    # entry also needs an up candle (close > open)
EXIT_MARGIN_BPS = 300  # exit when close falls 3% below the 40-candle SMA
RISE_BPS = 0         # no extra rise confirmation (unused)
DROP_BPS = 0         # no fast-drop exit (unused)
# ---------------------------------------------------------------------------

class Asset:
    __slots__ = ("closes", "qty", "pending", "entry", "peak")

    def __init__(self):
        self.closes = []      # closes, oldest first, capped at SMA_K
        self.qty = 0          # position quantity in 1e-12 units (0 = flat)
        self.pending = None   # (side, t, spend, qty) order awaiting its fill
        self.entry = 0        # close at entry (pBTC)
        self.peak = 0         # highest close since entry (pBTC)


class Ledger:
    def __init__(self):
        self.balance = 1_000_000_000_000  # pBTC
        self.assets = {}
        self.committed = 0    # spend of buy orders still waiting to fill

    def view(self, name):
        v = self.assets.get(name)
        if v is None:
            v = Asset()
            self.assets[name] = v
        return v

    def total_holdings(self, latest):
        """E = BTC balance + positions valued at latest closes."""
        e = self.balance
        for name, v in self.assets.items():
            if v.qty:
                e += v.qty * latest.get(name, 0) // 10**12
        return e


LEDGER = Ledger()
LATEST = {}  # asset -> latest close seen (pBTC)


def decide(line):
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return HOLD
    if not isinstance(c, dict):
        return HOLD
    asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
    if not isinstance(asset, str) or type(t) is not int:
        return HOLD
    if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
            and isinstance(close, str) and close.isascii() and close.isdigit()):
        return HOLD
    if len(open_) > 20 or len(close) > 20:
        return HOLD
    o, k = int(open_), int(close)
    v = LEDGER.view(asset)

    # Settle any pending order: it filled at this candle's open iff this is
    # the very next step; otherwise it was rejected (no next candle).
    p = v.pending
    if p is not None:
        side, pt, spend, qty = p
        if t == pt + STEP_MS:
            if side == "buy":
                q = (spend * 9970 // 10000) * 10**12 // o
                if q > 0:
                    LEDGER.balance -= spend
                    v.qty += q
                    v.entry = k
                    v.peak = k
            else:
                q = qty if qty < v.qty else v.qty
                if q > 0:
                    LEDGER.balance += (q * o // 10**12) * 9970 // 10000
                    v.qty -= q
                    if v.qty == 0:
                        v.entry = 0
                        v.peak = 0
        v.pending = None
        if side == "buy":
            LEDGER.committed -= spend

    LATEST[asset] = k
    v.closes.append(k)
    if len(v.closes) > SMA_K:
        v.closes.pop(0)
    if SMA_K == 0:
        # Buy-and-hold: enter at once, never exit.
        if v.qty == 0:
            e = LEDGER.total_holdings(LATEST)
            spend = e * BUY_PCT // 100
            if spend > 0 and spend <= LEDGER.balance - LEDGER.committed:
                v.pending = ("buy", t, spend, 0)
                LEDGER.committed += spend
                return {"action": "buy", "pct": BUY_PCT}
        return HOLD
    if len(v.closes) < SMA_K:
        return HOLD

    sma = sum(v.closes) // SMA_K
    if v.qty == 0:
        # ENTER: trend up (close above SMA) plus an up candle.
        rising = (not RISE_BPS or
                  k * 10000 >= v.closes[0] * (10000 + RISE_BPS))
        if k > sma and rising and (not REQUIRE_UP or k > o):
            e = LEDGER.total_holdings(LATEST)
            spend = e * BUY_PCT // 100
            if spend > 0 and spend <= LEDGER.balance - LEDGER.committed:
                v.pending = ("buy", t, spend, 0)
                LEDGER.committed += spend
                return {"action": "buy", "pct": BUY_PCT}
        return HOLD

    # LONG: update the post-entry high, then check exits.
    if k > v.peak:
        v.peak = k
    if k * 10000 < sma * (10000 - EXIT_MARGIN_BPS):
        reason = True
    elif STOP_BPS and k * 10000 < v.entry * (10000 - STOP_BPS):
        reason = True
    elif TRAIL_BPS and k * 10000 < v.peak * (10000 - TRAIL_BPS):
        reason = True
    elif DROP_BPS and k * 10000 < v.closes[-3] * (10000 - DROP_BPS):
        reason = True
    else:
        reason = False
    if reason:
        v.pending = ("sell", t, 0, v.qty)
        return {"action": "sell", "pct": 100}
    return HOLD


def main():
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
