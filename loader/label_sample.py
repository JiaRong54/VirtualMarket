"""
Pick price days for hand-labeling, so we can measure how accurate the anomaly flags are.

The sample mixes three kinds of days, shuffled together:
  - days the detector flagged
  - big moves it did NOT flag (to catch real events it missed)
  - ordinary random days

The CSV does not say which is which, so the person labeling isn't swayed by the
detector. For each row, open the item's chart on the site and fill the `real` column:

    y   a real price event (a jump or drop that held, or one with an obvious cause)
    n   noise (a one-day blip, a thin-market spike, nothing happened)

Leave `real` empty to skip a row. Then run evaluate.py with --labels to get
precision and recall.

Usage:
    python loader/label_sample.py --site frontend/public/data --game cs2 --out timeline/labels_cs2.csv
"""

import argparse
import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from flag_anomalies import FOLDERS, MIN_SOLD, daily_changes, load_json  # noqa: E402

COLUMNS = ["game", "item_name", "date", "change_pct", "real", "notes"]


def sample(site, game, flagged=30, missed=10, random_days=10, seed=7):
    folder = Path(site) / FOLDERS[game]
    report = load_json(folder / "anomalies.json") or {"flags": []}
    index = load_json(folder / "history" / "index.json") or {"items": []}
    flag_keys = {(f["item_name"], f["date"]) for f in report["flags"]}
    rng = random.Random(seed)

    rows = [{"game": game, "item_name": f["item_name"], "date": f["date"], "change_pct": f["change_pct"]}
            for f in rng.sample(report["flags"], min(flagged, len(report["flags"])))]

    others = []
    for entry in index["items"]:
        hist = load_json(folder / "history" / entry["file"])
        if not hist:
            continue
        for day, prev, cents, _sold, change in daily_changes(hist["points"], MIN_SOLD):
            if (entry["item_name"], day) not in flag_keys:
                others.append({"game": game, "item_name": entry["item_name"], "date": day,
                               "change_pct": round((cents - prev) / prev * 100, 1), "_size": abs(change)})
    others.sort(key=lambda r: -r["_size"])
    rows += others[:missed]
    rest = others[missed:]
    rows += rng.sample(rest, min(random_days, len(rest)))
    for r in rows:
        r.pop("_size", None)
        r["real"] = ""
        r["notes"] = ""
    rng.shuffle(rows)
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--site", type=Path, required=True)
    parser.add_argument("--game", choices=list(FOLDERS), default="cs2")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--flagged", type=int, default=30)
    parser.add_argument("--missed", type=int, default=10)
    parser.add_argument("--random", type=int, default=10)
    args = parser.parse_args(argv)

    rows = sample(args.site, args.game, args.flagged, args.missed, args.random)
    if not rows:
        print("nothing to sample: run flag_anomalies.py first")
        return 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {len(rows)} rows to {args.out}. Fill the 'real' column with y or n.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
