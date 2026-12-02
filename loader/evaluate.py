"""
Evaluation numbers promised in the proposal, for each game:

  freshness   how old the newest listing snapshot is, and how many items have a
              price from the last 2 days
  gaps        share of days with a price between each item's first and last day,
              and the longest run of missing days
  accuracy    precision and recall of the anomaly flags against hand labels
              (from label_sample.py). Precision: of the days we flagged, how many
              were real events. Recall: of the real events, how many we flagged
  cost        monthly server cost and cost per million price observations

Usage:
    python loader/evaluate.py --site frontend/public/data \
        --labels timeline/labels_cs2.csv --hourly-usd 0.0104

--hourly-usd is the EC2 on-demand price of the instance (t3.micro in us-east-2 is
about $0.0104 an hour; check the AWS pricing page for yours). Writes evaluation.json
next to the data, which the Research page reads.
"""

import argparse
import csv
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from flag_anomalies import FOLDERS, load_json  # noqa: E402

HOURS_PER_MONTH = 730


def parse_time(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def freshness(folder, now):
    snap = load_json(folder / "steam-latest.json") or {}
    collected = parse_time(snap.get("collected_at"))
    index = load_json(folder / "history" / "index.json") or {"items": []}
    cutoff = (now.date() - timedelta(days=2)).isoformat()
    lasts = [e.get("last") for e in index["items"] if e.get("last")]
    return {
        "snapshot_at": snap.get("collected_at"),
        "snapshot_age_hours": round((now - collected).total_seconds() / 3600, 1) if collected else None,
        "items": len(index["items"]),
        "items_fresh_2d": sum(1 for d in lasts if d >= cutoff),
        "share_fresh_2d": round(sum(1 for d in lasts if d >= cutoff) / len(lasts), 3) if lasts else None,
    }


def gaps(folder):
    index = load_json(folder / "history" / "index.json") or {"items": []}
    expected = have = observations = 0
    longest = 0
    items_with_gaps = 0
    for entry in index["items"]:
        hist = load_json(folder / "history" / entry["file"])
        if not hist or not hist.get("points"):
            continue
        days = sorted({p[0] for p in hist["points"]})
        observations += len(hist["points"])
        first, last = date.fromisoformat(days[0]), date.fromisoformat(days[-1])
        span = (last - first).days + 1
        expected += span
        have += len(days)
        item_longest = 0
        for a, b in zip(days, days[1:]):
            item_longest = max(item_longest, (date.fromisoformat(b) - date.fromisoformat(a)).days - 1)
        longest = max(longest, item_longest)
        items_with_gaps += item_longest > 0
    return {
        "coverage": round(have / expected, 4) if expected else None,
        "missing_days": expected - have,
        "items_with_gaps": items_with_gaps,
        "longest_gap_days": longest,
        "observations": observations,
    }


def accuracy(folder, labels_path, game):
    report = load_json(folder / "anomalies.json") or {"flags": []}
    flagged = {(f["item_name"], f["date"]) for f in report["flags"]}
    tp = fp = fn = tn = 0
    with Path(labels_path).open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("game", game) != game:
                continue
            real = (row.get("real") or "").strip().lower()
            if real not in ("y", "n"):
                continue
            hit = (row["item_name"], row["date"]) in flagged
            if hit and real == "y":
                tp += 1
            elif hit:
                fp += 1
            elif real == "y":
                fn += 1
            else:
                tn += 1
    labeled = tp + fp + fn + tn
    return {
        "labeled": labeled,
        "true_pos": tp, "false_pos": fp, "false_neg": fn, "true_neg": tn,
        "precision": round(tp / (tp + fp), 3) if tp + fp else None,
        "recall": round(tp / (tp + fn), 3) if tp + fn else None,
    }


def cost(observations, hourly_usd):
    monthly = hourly_usd * HOURS_PER_MONTH
    return {
        "hourly_usd": hourly_usd,
        "monthly_usd": round(monthly, 2),
        "observations": observations,
        "usd_per_million_obs": round(monthly / observations * 1e6, 2) if observations else None,
        "note": "monthly server cost divided by all stored daily price points",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--site", type=Path, required=True)
    parser.add_argument("--labels", type=Path, action="append", default=[], help="labels CSV, can repeat")
    parser.add_argument("--hourly-usd", type=float, default=0.0104)
    parser.add_argument("--now", help="ISO time to measure freshness from (default: now)")
    args = parser.parse_args(argv)
    now = parse_time(args.now) if args.now else datetime.now(timezone.utc)

    out = {"generated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "games": {}}
    total_obs = 0
    for game, name in FOLDERS.items():
        folder = args.site / name
        if not (folder / "history" / "index.json").exists():
            continue
        g = {"freshness": freshness(folder, now), "gaps": gaps(folder)}
        total_obs += g["gaps"]["observations"]
        labels = [p for p in args.labels if p.exists()]
        if labels:
            acc = [accuracy(folder, p, game) for p in labels]
            merged = {k: sum(a[k] for a in acc) for k in ("labeled", "true_pos", "false_pos", "false_neg", "true_neg")}
            tp, fp, fn = merged["true_pos"], merged["false_pos"], merged["false_neg"]
            merged["precision"] = round(tp / (tp + fp), 3) if tp + fp else None
            merged["recall"] = round(tp / (tp + fn), 3) if tp + fn else None
            g["accuracy"] = merged
        out["games"][game] = g
    if not out["games"]:
        print("no history found")
        return 1
    out["cost"] = cost(total_obs, args.hourly_usd)
    (args.site / "evaluation.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")

    for game, g in out["games"].items():
        f, gp = g["freshness"], g["gaps"]
        print(f"\n{game}: snapshot {f['snapshot_age_hours']} h old, {f['items_fresh_2d']}/{f['items']} items fresh")
        print(f"  coverage {gp['coverage']:.1%}, {gp['missing_days']} missing days, longest gap {gp['longest_gap_days']} days")
        if "accuracy" in g:
            a = g["accuracy"]
            print(f"  {a['labeled']} labeled: precision {a['precision']}, recall {a['recall']}")
    c = out["cost"]
    print(f"\ncost: ${c['monthly_usd']}/month, ${c['usd_per_million_obs']} per million observations")
    return 0


if __name__ == "__main__":
    sys.exit(main())
