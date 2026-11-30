"""
Update study: do skin prices move more right after a game update than on normal days?

This is the main test of our research question. For every item and every trading day
it takes the size of that day's price move (how far the price went, up or down) and
puts the day into one of two groups:

    after an update   the update went live that day or up to 3 days before
    normal day        no update in the 3 days before

Then it compares the two groups:

    median move       the typical size of a daily move in each group
    ratio             median after updates / median on normal days (1.0 = no difference)
    Mann-Whitney U    a test of whether moves after updates tend to be bigger. It works on
                      ranks, so a few huge outliers can't decide the result on their own
    p-value           the chance of a gap this big if updates made no difference.
                      Under 0.05 is the usual bar for "probably not luck"
    P(after > normal) pick one move from each group at random: how often is the
                      after-update move the bigger one? 0.5 means no difference

It also breaks the result down by update type (case, major, balance, operation, minor)
and ranks single updates by how much they stirred the market compared with the
30 days before them.

Only days from the first update in our timeline onward are used. Before that date the
timeline has no entries, so updates from then would wrongly count as normal days.

The test is written in plain Python (no SciPy) so it runs on the EC2 server as is.

Usage (after build_events.py):
    python loader/update_study.py --site frontend/public/data
Writes csgo2/study.json and dota2/study.json, which the Research page reads.
"""

import argparse
import json
import math
import statistics
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from flag_anomalies import FOLDERS, MIN_SOLD, daily_changes, load_json  # noqa: E402

AFTER_UPDATE = 3  # days 0..3 after an update count as "after an update"
BASELINE_DAYS = 30  # per-event baseline: the 30 days before the update
TYPES = ["case", "major", "operation", "balance", "minor"]


def pct(log_move):
    """Size of a log move as a plain percentage: 0.0953 -> 10.0."""
    return round((math.exp(abs(log_move)) - 1) * 100, 2)


def mann_whitney_greater(after, normal):
    """One-sided Mann-Whitney U test: are values in `after` bigger than in `normal`?

    Returns (U, z, p_value, prob_superiority). Uses the normal approximation with a
    tie correction and a continuity correction, which is what SciPy does for large
    samples like ours.
    """
    n1, n2 = len(after), len(normal)
    if n1 == 0 or n2 == 0:
        return None
    values = sorted([(v, 0) for v in after] + [(v, 1) for v in normal])
    n = n1 + n2
    rank_sum_after = 0.0
    tie_term = 0.0
    i = 0
    while i < n:
        j = i
        while j + 1 < n and values[j + 1][0] == values[i][0]:
            j += 1
        avg_rank = (i + j) / 2 + 1  # ranks start at 1
        group = j - i + 1
        tie_term += group ** 3 - group
        rank_sum_after += avg_rank * sum(1 for k in range(i, j + 1) if values[k][1] == 0)
        i = j + 1
    u = rank_sum_after - n1 * (n1 + 1) / 2
    mean = n1 * n2 / 2
    var = n1 * n2 / 12 * ((n + 1) - tie_term / (n * (n - 1))) if n > 1 else 0
    if var <= 0:
        return u, 0.0, 1.0, u / (n1 * n2)
    z = (u - mean - 0.5) / math.sqrt(var)
    p = 0.5 * math.erfc(z / math.sqrt(2))
    return u, round(z, 3), p, round(u / (n1 * n2), 3)


def update_windows(events, after=AFTER_UPDATE):
    """day (ISO string) -> list of events that went live 0..after days before it."""
    windows = defaultdict(list)
    for e in events:
        start = date.fromisoformat(e["date"])
        for k in range(after + 1):
            windows[(start + timedelta(days=k)).isoformat()].append(e)
    return windows


def group_summary(moves):
    if not moves:
        return {"days": 0, "median_pct": None, "mean_pct": None}
    return {
        "days": len(moves),
        "median_pct": pct(statistics.median(moves)),
        "mean_pct": pct(statistics.fmean(moves)),
    }


def compare(after, normal):
    """Everything we report about one after-vs-normal comparison."""
    out = {"after": group_summary(after), "normal": group_summary(normal)}
    test = mann_whitney_greater(after, normal)
    if test and after and normal:
        u, z, p, sup = test
        med_a, med_n = statistics.median(after), statistics.median(normal)
        out.update({
            "ratio": round(med_a / med_n, 2) if med_n else None,
            "u": round(u, 1),
            "z": z,
            "p_value": float(f"{p:.3g}"),
            "prob_after_bigger": sup,
        })
    return out


def run_game(site, game, after=AFTER_UPDATE, min_sold=MIN_SOLD):
    folder = Path(site) / FOLDERS[game]
    index = load_json(folder / "history" / "index.json")
    events = load_json(folder / "events.json") or []
    if not index or not index.get("items") or not events:
        return None
    events = sorted(events, key=lambda e: e["date"])
    start = events[0]["date"]
    windows = update_windows(events, after)

    after_moves, normal_moves = [], []
    by_type = defaultdict(list)
    by_event = defaultdict(list)  # event key -> moves in its window
    item_days = {}  # item -> {day: |log move|}, for per-event baselines
    items_used = 0

    for entry in index["items"]:
        hist = load_json(folder / "history" / entry["file"])
        if not hist or not isinstance(hist.get("points"), list):
            continue
        days = {}
        for day, _prev, _cents, _sold, change in daily_changes(hist["points"], min_sold):
            days[day] = abs(change)
            if day < start:
                continue
            hits = windows.get(day)
            if hits:
                after_moves.append(abs(change))
                for t in {e.get("type", "minor") for e in hits}:
                    by_type[t].append(abs(change))
                for e in hits:
                    by_event[(e["date"], e["label"])].append(abs(change))
            else:
                normal_moves.append(abs(change))
        if days:
            items_used += 1
            item_days[entry["item_name"]] = days

    if not after_moves or not normal_moves:
        return None

    types = []
    for t in TYPES:
        if by_type.get(t):
            row = compare(by_type[t], normal_moves)
            row["type"] = t
            row["events"] = sum(1 for e in events if e.get("type", "minor") == t)
            types.append(row)

    event_rows = []
    for e in events:
        moves = by_event.get((e["date"], e["label"]))
        if not moves:
            continue
        d0 = date.fromisoformat(e["date"])
        base_days = {(d0 - timedelta(days=k)).isoformat() for k in range(1, BASELINE_DAYS + 1)}
        baseline = [m for days in item_days.values() for d, m in days.items() if d in base_days]
        if not baseline:
            continue
        med, base = statistics.median(moves), statistics.median(baseline)
        event_rows.append({
            "date": e["date"],
            "label": e["label"],
            "type": e.get("type", "minor"),
            "item_days": len(moves),
            "median_pct": pct(med),
            "baseline_pct": pct(base),
            "lift": round(med / base, 2) if base else None,
        })
    event_rows.sort(key=lambda r: -(r["lift"] or 0))

    return {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "settings": {"after_update_days": after, "min_sold": min_sold, "from": start,
                     "baseline_days": BASELINE_DAYS},
        "items": items_used,
        "updates": len(events),
        "overall": compare(after_moves, normal_moves),
        "by_type": types,
        "events": event_rows,
    }


def describe(result):
    o = result["overall"]
    p = o.get("p_value")
    verdict = ("moves after updates are bigger, and unlikely to be luck (p < 0.05)" if p is not None and p < 0.05
               else "no clear difference yet (p >= 0.05)")
    return (f"median move after updates {o['after']['median_pct']}% vs {o['normal']['median_pct']}% on normal days, "
            f"ratio {o.get('ratio')}, p = {p}, P(after > normal) = {o.get('prob_after_bigger')}: {verdict}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--site", type=Path, required=True, help="website data folder, e.g. frontend/public/data")
    parser.add_argument("--after", type=int, default=AFTER_UPDATE)
    parser.add_argument("--min-sold", type=int, default=MIN_SOLD)
    args = parser.parse_args(argv)

    wrote = 0
    for game in FOLDERS:
        result = run_game(args.site, game, args.after, args.min_sold)
        if result is None:
            print(f"{game}: not enough history or no update timeline, skipped")
            continue
        (args.site / FOLDERS[game] / "study.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        wrote += 1
        print(f"\n{game}: {result['items']} items, {result['updates']} updates since {result['settings']['from']}")
        print("  " + describe(result))
        for row in result["by_type"]:
            print(f"  {row['type']:<10} {row['events']:>2} updates  median {row['after']['median_pct']}%  "
                  f"ratio {row.get('ratio')}  p = {row.get('p_value')}")
        for row in result["events"][:5]:
            print(f"  top: {row['date']} {row['label']} ({row['type']}) lift {row['lift']}x")
    return 0 if wrote else 1


if __name__ == "__main__":
    sys.exit(main())
