"""Tests for the update study (update_study.py). Prices are made up."""

import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import update_study as us  # noqa: E402

START = date(2026, 6, 1)


def day(i):
    return (START + timedelta(days=i)).isoformat()


def series(n=120, wiggle=0.01, seed=1, bumps=(), bump=0.15):
    """Random-walk prices; on days in `bumps` the price jumps by about `bump`."""
    rng = random.Random(seed)
    price, points = 1000.0, []
    for i in range(n):
        r = rng.uniform(-wiggle, wiggle)
        if i in bumps:
            r += rng.choice([-1, 1]) * bump
        price *= 1 + r
        points.append([day(i), round(price), 40])
    return points


def write_site(tmp_path, items, events):
    folder = tmp_path / "csgo2"
    (folder / "history").mkdir(parents=True)
    index = []
    for i, points in enumerate(items):
        f = f"f{i}.json"
        (folder / "history" / f).write_text(json.dumps({"item_name": f"Item {i}", "game": "cs2", "points": points}))
        index.append({"item_name": f"Item {i}", "game": "cs2", "file": f})
    (folder / "history" / "index.json").write_text(json.dumps({"items": index}))
    (folder / "events.json").write_text(json.dumps(events))
    return tmp_path


def test_mann_whitney_matches_scipy():
    scipy_stats = pytest.importorskip("scipy.stats")
    rng = random.Random(3)
    a = [rng.gauss(1.3, 1) for _ in range(60)] + [1.0, 1.0]
    b = [rng.gauss(1.0, 1) for _ in range(200)] + [1.0, 1.0, 1.0]
    u, _z, p, _sup = us.mann_whitney_greater(a, b)
    ref = scipy_stats.mannwhitneyu(a, b, alternative="greater", method="asymptotic")
    assert u == pytest.approx(ref.statistic)
    assert p == pytest.approx(ref.pvalue, rel=1e-6)


def test_identical_groups_give_no_signal():
    u, z, p, sup = us.mann_whitney_greater([1, 2, 3, 4], [1, 2, 3, 4])
    assert sup == 0.5 and p > 0.4


def test_windows_cover_update_day_and_three_after():
    w = us.update_windows([{"date": day(10), "label": "Case", "type": "case"}])
    assert set(w) == {day(10), day(11), day(12), day(13)}


def test_bigger_moves_after_updates_are_detected(tmp_path):
    update_days = [30, 55, 80, 100]
    events = [{"date": day(d), "label": f"Update {d}", "type": "case" if d < 60 else "minor"} for d in update_days]
    bumps = {d + k for d in update_days for k in (0, 1)}
    items = [series(seed=s, bumps=bumps) for s in range(8)]
    site = write_site(tmp_path, items, events)
    assert us.main(["--site", str(site)]) == 0
    out = json.loads((site / "csgo2" / "study.json").read_text())
    o = out["overall"]
    assert o["ratio"] > 1.5 and o["p_value"] < 0.001 and o["prob_after_bigger"] > 0.6
    assert {r["type"] for r in out["by_type"]} == {"case", "minor"}
    assert out["events"][0]["lift"] > 1
    assert out["settings"]["from"] == day(30)


def test_no_link_on_random_prices(tmp_path):
    events = [{"date": day(d), "label": f"U{d}", "type": "major"} for d in (30, 60, 90)]
    items = [series(seed=s, bumps={7, 41, 77, 95}) for s in range(10)]  # jumps not tied to updates
    site = write_site(tmp_path, items, events)
    out = us.run_game(site, "cs2")
    assert out["overall"]["p_value"] > 0.05


def test_days_before_the_timeline_are_left_out(tmp_path):
    events = [{"date": day(60), "label": "First", "type": "major"}]
    site = write_site(tmp_path, [series(seed=1)], events)
    out = us.run_game(site, "cs2")
    total = out["overall"]["after"]["days"] + out["overall"]["normal"]["days"]
    assert total <= 60


def test_missing_timeline_skips_the_game(tmp_path):
    site = write_site(tmp_path, [series()], [])
    assert us.run_game(site, "cs2") is None
    assert us.main(["--site", str(site)]) == 1
