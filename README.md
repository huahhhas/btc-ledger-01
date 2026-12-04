[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/huahhhas/btc-ledger-01/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/huahhhas/btc-ledger-01/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

# BTC Ledger bot

A slow trend-following paper-trading bot for make.fun's "BTC Ledger: Trade 14 Assets, Keep the Most BTC" bounty ($50 in USDC). It starts with 1 BTC of paper money, trades ETH, SOL and RAY against BTC on 15-minute candles, and is scored on final BTC × (1 − worst drawdown).

Strategy in one line: only ride trends that have lasted hours — enter when the close is above the 40-candle SMA on an up candle, exit when it falls 3% below that SMA (or 4% below entry), one 33%-of-holdings position per asset. See [STRATEGY.md](STRATEGY.md) for the full reasoning.

Practice window (Dec 1–4, 2026, kit `grade-local`): score **1.0615 BTC** (final 1.0883 BTC, worst drawdown 2.47%, 3 trades) vs the house momentum baseline's 0.6209 and hold's 1.0000 (no trades).

## Run it

```sh
python3 main.py < candles.ndjson
```

`main.py` (Python 3.13, standard library only) reads one JSON candle line per asset per step on stdin and answers each line with exactly one JSON decision line on stdout (`{"action":"hold"}`, `{"action":"buy","pct":33}`, or `{"action":"sell","pct":100}`), then exits at EOF. Fully deterministic — no randomness, no network, no wall clock.

## Files

- `main.py` — the bot (repo root entrypoint)
- `STRATEGY.md` — how the bot decides
- `LICENSE` — MIT
