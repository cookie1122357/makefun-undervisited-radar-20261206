[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/cookie1122357/makefun-undervisited-radar-20261206/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/cookie1122357/makefun-undervisited-radar-20261206/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

# Undervisited Radar: Rank the Next Roblox Breakout

An entry for the [make.fun bounty](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) of the same name. The program reads one snapshot of Roblox game records and ranks the games under 25,000 total visits most likely to pass 100,000 visits within the 30 days after the snapshot.

## How it works

1. **Platform drift.** Sum `daily_visits` over all games per day; `pg` is the last day's total over the first day's. If `pg < 1.05`, the week produced no breakouts, so the answer is an empty list. Otherwise the pick cap is 4 (`pg < 1.32`, quiet week), 6 (`pg < 1.72`, normal week) or 10 (`pg >= 1.72`, viral week).
2. **Per-game growth fit.** For each eligible game, take a recent window of daily visits (at most the last 14 days, capped by `days_since_release`) and fit a log-linear regression of `log(daily + 1)` on day index. The fit gives a growth slope and a residual spread: steady growers have tiny residuals (0.01–0.21 on practice data), while one-day spikes have huge ones (0.8–0.96).
3. **Score.** `5 * slope + log10(recent level + 1) + 5 * favorites-ratio - residual-spread`, where the recent level is the mean of the last 3 window days and the favorites ratio is clamped to [0, 1]. Games with residual spread above 0.3 go to a DROP pool; the rest are KEEP. Picks are the top N of KEEP, backfilled from DROP only when N is 10 (a viral week, where extra picks cost nothing because the score denominator is already fixed).

Games are skipped when their visit count is missing or not a number, when they have 25,000 visits or more, when they have fewer than 4 daily counts, or when fewer than 4 days in their window are nonzero.

## How to run

Python 3.13, standard library only, deterministic, no network access.

```bash
python3 main.py <input.json> <output.json>
```

With no arguments it reads the single `*.in` file in `/input/` and writes the matching `*.out` file to `/output/`, as the grader runs it. The output is a bare JSON list of game ids (at most 10), or `[]`.

## Practice results

Checked with the kit's own checker on all 13 public examples (bar 0.4 for practice snapshots, bar 1 for the brief example):

| example | score | result |
|---------|-------|--------|
| ex1 | 1.0000 | pass |
| p01 | 0.1952 | fail |
| p02 | 0.6367 | pass |
| p03 | 0.6367 | pass |
| p04 | 0.4329 | pass |
| p05 | 0.4935 | pass |
| p06 | 0.6526 | pass |
| p07 | 0.7165 | pass |
| p08 | 0.8669 | pass |
| p09 | 0.7218 | pass |
| p10 | 1.0000 | pass |
| p11 | 1.0000 | pass |
| p12 | 1.0000 | pass |

11 of 12 practice snapshots pass at bar 0.4, plus the brief example at 1.0.

## License

MIT — see [LICENSE](LICENSE).
