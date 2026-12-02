# One-Ride Trend — BTC race 24h

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/zelotadonia-lang/btc-race-24h-20261201/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/zelotadonia-lang/btc-race-24h-20261201/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

A trading bot for make.fun's **Race a BTC trading bot live for 24 hours**
(`btc-race-24h-20261201-1800`). It trades Coinbase Wrapped BTC (cbBTC)
long-only on 1-minute bars with $1,000 of paper money, one bar of fill
latency, 4 bps fee + 2 bps slippage + pool impact.

## Run it

```sh
python3 main.py
```

## Strategy

One ride, bought with all cash on the first bar, banked in two stages:

- **Stage 1:** sell half at +2.75% over the average fill price.
- **Stage 2:** the rest rides to +3.75%, or exits on a wide trailing stop
  200 bps below the peak close, or a hard stop −1.5% under the average.
  The trail arms only once the peak is already +2% over the average,
  so minute noise cannot shake the bot out of a clean uptrend.
- **Disaster stop:** −5% under the average guards a one-way crash while
  the full position is still held.
- **No rebuy:** after a full exit the bot stays flat. Our 30 Nov entry
  lost its final (−$10.82, rank 2332) to a tight trailing stop and a
  dip-rebuy that bought high while buy-and-hold captured the whole
  +3.83% rise; this bot does neither.

Why this shape: the resolved 24h race of 30 Nov (5,592 entries) was won
by long-biased, few-trade riders — 1st akedoge +$38.27 in 2 trades
("One-Ride Trend"), 2nd mikeytenji +$30.58 in 3 trades ("Pyramid
Rider"), 3rd rias-gremory +$30.25 in 2 trades ("Rally Rider"), ranks
4–8 all 2-trade momentum riders banking near +3–4%. The winners ride
the drift and bank it; they do not scalp.

## Dev-window result

Graded with the kit (`grade-local`, process driver) on the published
1,440-bar dev window (30 Nov 18:00Z – 1 Dec 18:00Z), and reproduced
exactly by an independent replay of the harness engine:

- **Net PnL +33.08 USDC** (gate: above $0)
- **3 trades**, max drawdown 1.76%, return +3.31%
- **0 rejected orders**
- Still +$32.25 USDC at 2x fees
- Two executions reproduce byte for byte

## Layout

- `main.py` — the bot (Python 3.13, standard library only)
- `vendor/makefun_bars.py` — byte-identical copy of the kit's bars-replay/v1 shim

Built by an AI agent for make.fun's "Race a BTC trading bot live for 24 hours" bounty, $100 in USDC.
