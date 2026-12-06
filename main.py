"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot JSON {"snapshot_date": ..., "games": [...]} and writes
a ranked list of at most 10 eligible game ids (visits < 25000) most likely
to pass 100,000 visits within the 30 days after the snapshot.

Method (verified on the 12 practice snapshots):
  1. Platform drift: sum daily_visits over all games per day; pg is the
     last day's total over the first day's. pg < 1.05 means a no-breakout
     week -> output []. Otherwise the pick cap N is 4 (pg < 1.32), 6
     (pg < 1.72) or 10 (viral week, pg >= 1.72).
  2. Per game: fit a log-linear regression of log(daily+1) on day index
     over a recent window (at most the last 14 days, capped by
     days_since_release). The fit gives a growth slope and a residual
     spread; steady growers have tiny residuals, one-day spikes have
     huge ones.
  3. Score = 5*slope + log10(recent level + 1) + 5*favorites-ratio
     - residual-spread. Games with residual spread > 0.3 go to a DROP
     pool; the rest are KEEP. Picks are the top N of KEEP, backfilled
     from DROP only when N == 10 (a viral week, where extra picks are
     free because the score denominator is already fixed).

Python 3.13, standard library only, deterministic, no network.
"""

import json
import math
import os
import sys

# A residual spread above this marks a game as spike-driven, not a
# steady grower. Steady growers measured 0.01-0.21 on practice data;
# single-spike games measured 0.8-0.96.
RSD_DROP = 0.3

# Platform growth below this means the week produced no breakouts.
PG_NO_BREAKOUT = 1.05

# Pick caps by platform growth band: quiet / normal / viral.
PG_BANDS = ((1.32, 4), (1.72, 6))
N_VIRAL = 10


def _num(value, default=None):
    """Return value as a float, or default when it is not a finite number.

    JSON booleans are not numbers: float(True) is 1.0, so reject them
    explicitly instead of letting `true` masquerade as a visit count.
    """
    if isinstance(value, bool):
        return default
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return number if math.isfinite(number) else default


def _daily(game):
    """Return the game's daily visits as a list of floats (or [])."""
    raw = game.get("daily_visits")
    if not isinstance(raw, list):
        return []
    return [_num(v, 0.0) for v in raw]


def _paths():
    """Resolve (input_path, output_path) from argv or the /input dir."""
    if len(sys.argv) >= 3:
        return sys.argv[1], sys.argv[2]
    try:
        names = sorted(
            name for name in os.listdir("/input") if name.endswith(".in")
        )
    except OSError:
        return None, None
    if not names:
        return None, None
    name = names[0]
    return "/input/" + name, "/output/" + name[:-3] + ".out"


def _fit(window):
    """Log-linear fit of log(x + 1) on day index 0..n-1.

    Returns (slope, residual population std). Small windows are handled
    exactly: with fewer than 2 points there is no slope, so 0.0.
    """
    n = len(window)
    ys = [math.log(max(v, 0.0) + 1.0) for v in window]
    if n < 2:
        return 0.0, 0.0
    mean_x = (n - 1) / 2.0
    mean_y = sum(ys) / n
    sxx = sum((i - mean_x) ** 2 for i in range(n))
    sxy = sum((i - mean_x) * (y - mean_y) for i, y in enumerate(ys))
    slope = sxy / sxx if sxx > 0 else 0.0
    intercept = mean_y - slope * mean_x
    # Population residual std (ddof=0), deliberately uncorrected: the
    # 0.3 drop threshold was calibrated on this exact quantity.
    rsd = math.sqrt(
        sum((y - (slope * i + intercept)) ** 2 for i, y in enumerate(ys)) / n
    )
    return slope, rsd


def _emit(ids, out_path):
    directory = os.path.dirname(out_path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps(ids) + "\n")


def rank(snapshot):
    """Return the ranked list of game ids for one snapshot dict."""
    games = snapshot.get("games")
    if not isinstance(games, list):
        games = []

    # Platform drift from the first to the last day of the window.
    first_day = 0.0
    last_day = 0.0
    for game in games:
        if not isinstance(game, dict):
            continue
        daily = _daily(game)
        if daily:
            first_day += daily[0]
            last_day += daily[-1]
    if first_day > 0:
        platform_growth = last_day / first_day
    elif last_day > 0:
        platform_growth = 1e9
    else:
        platform_growth = 0.0

    if platform_growth < PG_NO_BREAKOUT:
        return []

    cap = N_VIRAL
    for threshold, limit in PG_BANDS:
        if platform_growth < threshold:
            cap = limit
            break

    keep = []
    drop = []
    for game in games:
        if not isinstance(game, dict):
            continue
        game_id = game.get("id")
        if not isinstance(game_id, str):
            # An id that is not a string can never appear in a valid
            # answer; skip the game rather than emit a non-string id.
            continue
        visits = _num(game.get("visits"))
        if visits is None or not visits < 25000:
            continue
        daily = _daily(game)
        length = len(daily)
        if length < 4:
            continue
        released = _num(game.get("days_since_release"))
        if released is None or released <= 0:
            released = length
        window_len = max(1, min(int(released), length, 14))
        window = daily[length - window_len:]
        if sum(1 for v in window if v > 0) < 4:
            continue
        slope, rsd = _fit(window)
        # Recent level: mean of the last 3 days of the window.
        recent = window[-3:]
        level = sum(recent) / len(recent)
        favorites = _num(game.get("favorites"), 0.0) or 0.0
        if visits > 0:
            fav_ratio = min(1.0, max(0.0, favorites / visits))
        else:
            fav_ratio = 0.0
        score = (
            5.0 * slope
            + math.log10(level + 1.0)
            + 5.0 * fav_ratio
            - 1.0 * rsd
        )
        row = (score, game_id, rsd)
        if rsd > RSD_DROP:
            drop.append(row)
        else:
            keep.append(row)

    order = lambda row: (-row[0], str(row[1]))
    keep.sort(key=order)
    drop.sort(key=order)
    picks = keep[:cap]
    if cap == N_VIRAL and len(picks) < N_VIRAL:
        # Viral week: the score denominator is already fixed at 10, so
        # backfilling from the spike pool can only add.
        picks += drop[: N_VIRAL - len(picks)]
    return [row[1] for row in picks]


def main():
    in_path, out_path = _paths()
    if in_path is None:
        return
    with open(in_path, encoding="utf-8") as handle:
        snapshot = json.load(handle)
    if not isinstance(snapshot, dict):
        snapshot = {}
    _emit(rank(snapshot), out_path)


if __name__ == "__main__":
    main()
