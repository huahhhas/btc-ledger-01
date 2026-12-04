# Strategy — BTC Ledger bot

## The idea

The score is `final BTC × (1 − worst drawdown)`, so a trade is only worth
making if it earns more than it risks in drawdown and fees. Each round trip
costs ~0.6% in fees, and 15-minute candles are noisy (typical move ~35 bps),
so the bot trades rarely and only on established trends:

- **Enter** (flat in an asset): the close is above the 40-candle (10-hour)
  simple moving average of closes **and** the candle closed up
  (close > open). The slow average keeps the bot in cash through chop and
  downtrends; it rides only a trend that has already lasted hours.
- **Exit** (long): the close falls 3% below the 40-candle SMA (trend broken),
  or 4% below the entry close (crash stop). Either exit sells 100%.
- **Size**: each entry buys 33% of total holdings, so the three assets
  together deploy ~99% of the 1 BTC paper stake, diversified across
  ETH, SOL and RAY.
- **No trade** in the first 40 candles (no average yet), and none on the
  last step (an order decided there never fills).

## Why this shape

On the practice window (Dec 1–4, 2026) all three assets drifted up
~7–10% vs BTC, so being invested paid — but the house momentum baseline,
which buys 20% on every up candle and sells everything on every down
candle, churned 440 times and finished at 0.788 BTC. This bot made 3
trades (one entry per asset, no exit fired) and finished at 1.088 BTC
with a 2.47% worst drawdown: score 1.0615 BTC vs momentum's 0.6209.

The slow filter is also the drawdown guard for a window that does *not*
drift up: on the practice window played backwards in time (a −9%
downtrend with identical volatility) the same rules score 0.9827 with
final BTC 1.0043 — the bot barely enters, and exits fast when it does.
The parameter plateau is broad (SMA 40–64 candles, exit margin 3–3.5%
all score within ~0.5%), so nothing is fitted to a single wiggle.

## Mechanics (how it tracks itself)

The bot mirrors the replay engine in exact integer math on the pBTC
price strings — no floats ever touch a price:

- It tracks its own BTC balance and each position's quantity. An order
  decided on a line fills at the open of that asset's next candle
  (t + 15 min); when the next line arrives at exactly t + 15 min the bot
  applies the fill (buy: balance −= spend, quantity +=
  floor(floor(spend × 9970 / 10000) × 10¹² / open); sell: the reverse).
  If the next line is later, the order was rejected and nothing changes.
- Total holdings E = balance + positions valued at latest closes. A buy
  spends floor(E × 33 / 100), never more than the free balance (pending
  buys are reserved), so a buy is never rejected for insufficient BTC.
- A sell always asks for 100%, which closes the whole position whatever
  its size.

## Determinism

No randomness, no wall clock, no dict-order dependence (per-asset state
is independent; assets are handled in arrival order). Two runs give
identical decisions on every line (verified: the kit's grade-local
regrade reproduced the action log byte for byte).
