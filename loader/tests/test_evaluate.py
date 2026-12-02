"""Tests for evaluate.py and label_sample.py. Data is made up."""

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import evaluate as ev  # noqa: E402
import label_sample as ls  # noqa: E402


def site(tmp_path):
    folder = tmp_path / "csgo2"
    (folder / "history").mkdir(parents=True)
    a = [["2026-11-01", 100, 10], ["2026-11-02", 101, 10], ["2026-11-05", 103, 10]]  # 2 missing days
    b = [[f"2026-11-{d:02d}", 200 + d, 20] for d in range(1, 29)]
    (folder / "history" / "f0.json").write_text(json.dumps({"item_name": "A", "points": a}))
    (folder / "history" / "f1.json").write_text(json.dumps({"item_name": "B", "points": b}))
    (folder / "history" / "index.json").write_text(json.dumps({"items": [
        {"item_name": "A", "game": "cs2", "file": "f0.json", "last": "2026-11-05"},
        {"item_name": "B", "game": "cs2", "file": "f1.json", "last": "2026-11-28"}]}))
    (folder / "steam-latest.json").write_text(json.dumps({"collected_at": "2026-11-29T22:00:00Z"}))
    (folder / "anomalies.json").write_text(json.dumps({"flags": [
        {"item_name": "B", "date": "2026-11-10", "change_pct": 30},
        {"item_name": "B", "date": "2026-11-20", "change_pct": -25}]}))
    return tmp_path


def test_freshness_and_gaps(tmp_path):
    s = site(tmp_path)
    now = ev.parse_time("2026-11-30T00:00:00Z")
    f = ev.freshness(s / "csgo2", now)
    assert f["snapshot_age_hours"] == 2.0 and f["items_fresh_2d"] == 1 and f["share_fresh_2d"] == 0.5
    g = ev.gaps(s / "csgo2")
    assert g["missing_days"] == 2 and g["longest_gap_days"] == 2 and g["items_with_gaps"] == 1
    assert g["observations"] == 31


def test_precision_and_recall_from_labels(tmp_path):
    s = site(tmp_path)
    labels = tmp_path / "labels.csv"
    with labels.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["game", "item_name", "date", "change_pct", "real", "notes"])
        w.writerow(["cs2", "B", "2026-11-10", "30", "y", ""])   # flagged, real -> TP
        w.writerow(["cs2", "B", "2026-11-20", "-25", "n", ""])  # flagged, noise -> FP
        w.writerow(["cs2", "A", "2026-11-05", "2", "y", ""])    # missed -> FN
        w.writerow(["cs2", "B", "2026-11-03", "0", "n", ""])    # TN
        w.writerow(["cs2", "B", "2026-11-04", "0", "", ""])     # unlabeled, skipped
    a = ev.accuracy(s / "csgo2", labels, "cs2")
    assert (a["true_pos"], a["false_pos"], a["false_neg"], a["true_neg"]) == (1, 1, 1, 1)
    assert a["precision"] == 0.5 and a["recall"] == 0.5 and a["labeled"] == 4


def test_cli_writes_evaluation_with_cost(tmp_path):
    s = site(tmp_path)
    assert ev.main(["--site", str(s), "--now", "2026-11-30T00:00:00Z", "--hourly-usd", "0.01"]) == 0
    out = json.loads((s / "evaluation.json").read_text())
    assert out["cost"]["monthly_usd"] == 7.3
    assert out["cost"]["usd_per_million_obs"] == round(7.3 / 31 * 1e6, 2)
    assert "cs2" in out["games"]


def test_label_sample_mixes_flags_misses_and_random_days(tmp_path):
    s = site(tmp_path)
    out = tmp_path / "labels.csv"
    assert ls.main(["--site", str(s), "--out", str(out), "--flagged", "2", "--missed", "3", "--random", "2"]) == 0
    rows = list(csv.DictReader(out.open()))
    keys = {(r["item_name"], r["date"]) for r in rows}
    assert {("B", "2026-11-10"), ("B", "2026-11-20")} <= keys
    assert len(rows) == 7 and all(r["real"] == "" for r in rows)
    assert "flagged" not in rows[0]  # labeling stays blind
