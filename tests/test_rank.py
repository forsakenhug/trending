import os
import tempfile
import unittest

from trending import rank, store
from trending.backfill import parse_history


def repo(rid, name, **kw):
    return store.Repo(id=rid, node_id=f"n{rid}", name=name, **kw)


class SeriesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_backfill_then_snapshots(self):
        # total 100 at the end of 12-03 after gains of 5, 10, 20 on 12-01..12-03
        store.save_backfill(self.data, {1: ("2026-12-03", 100, [5, 10, 20])})
        store.save_snapshot(self.data, "2026-12-03", {1: (999, 0)})  # ignored: backfill covers it
        store.save_snapshot(self.data, "2026-12-04", {1: (130, 0)})
        latest, series = rank.build_series(self.data, log=lambda m: None)
        self.assertEqual(latest, "2026-12-04")
        self.assertEqual(series[1].start, "2026-12-01")
        self.assertEqual(list(series[1].totals), [70, 80, 100, 130])
        self.assertEqual(series[1].gained(1), 30)
        self.assertEqual(series[1].gained(3), 60)
        self.assertIsNone(series[1].gained(4))
        self.assertEqual(series[1].daily_gains(3), [10, 20, 30])

    def test_missed_snapshot_day_carries_total(self):
        store.save_snapshot(self.data, "2026-12-01", {1: (10, 0), 2: (5, 0)})
        store.save_snapshot(self.data, "2026-12-02", {2: (6, 0)})
        store.save_snapshot(self.data, "2026-12-03", {1: (16, 0), 2: (7, 0)})
        _, series = rank.build_series(self.data, log=lambda m: None)
        self.assertEqual(list(series[1].totals), [10, 10, 16])

    def test_stale_repo_is_left_out(self):
        store.save_snapshot(self.data, "2026-12-01", {1: (10, 0), 2: (5, 0)})
        store.save_snapshot(self.data, "2026-12-02", {2: (6, 0)})
        _, series = rank.build_series(self.data, log=lambda m: None)
        self.assertEqual(set(series), {2})

    def test_rankings(self):
        repos = {1: repo(1, "a/big", language="Go"), 2: repo(2, "b/small", language="Rust"),
                 3: repo(3, "c/archived", archived=True), 4: repo(4, "d/flat")}
        series = {
            1: rank.Series("2026-12-01", [10000, 10200]),
            2: rank.Series("2026-12-01", [100, 250]),
            3: rank.Series("2026-12-01", [100, 900]),
            4: rank.Series("2026-12-01", [50, 50]),
        }
        top = rank.trending(repos, series, "daily")
        self.assertEqual([e["repo"] for e in top], ["a/big", "b/small"])
        self.assertEqual(top[0]["gained"], 200)
        self.assertEqual(top[0]["growth_pct"], 2.0)
        self.assertEqual([e["repo"] for e in rank.trending(repos, series, "daily", language="Rust")], ["b/small"])
        self.assertEqual(rank.trending(repos, series, "weekly"), [])  # not enough history yet
        self.assertEqual([e["repo"] for e in rank.breakout(repos, series, "daily")], ["b/small", "a/big"])


class HistoryTest(unittest.TestCase):
    def test_parse_history(self):
        # Weeks start on Sunday. 2026-12-06 is a Sunday (1796515200).
        weeks = [
            {"week": 1796515200, "total": 14, "days": [6, 6, 2, 0, 0, 0, 0]},
            {"week": 1795910400, "total": 36, "days": [10, 3, 6, 7, 2, 4, 4]},
        ]
        last_day, gains, partial = parse_history(weeks, "2026-12-08")
        self.assertEqual(last_day, "2026-12-07")
        self.assertEqual(gains, [10, 3, 6, 7, 2, 4, 4, 6, 6])
        self.assertEqual(partial, 2)

    def test_parse_history_empty(self):
        self.assertIsNone(parse_history([], "2026-12-08"))


class StoreTest(unittest.TestCase):
    def test_repos_round_trip(self):
        with tempfile.TemporaryDirectory() as data:
            r = repo(7, "o/n", language="C", created="2020-01-02", archived=True, stars=5,
                     description='has, commas "and quotes"')
            store.save_repos(data, {7: r})
            self.assertEqual(store.load_repos(data), {7: r})
            self.assertTrue(os.path.exists(os.path.join(data, "repos.csv")))

    def test_clean(self):
        self.assertEqual(store.clean("a\n b\t c"), "a b c")
        self.assertEqual(len(store.clean("x" * 500)), 200)
        self.assertEqual(store.clean(None), "")

    def test_series_shard_is_case_insensitive(self):
        self.assertEqual(store.series_shard("Torvalds/Linux"), store.series_shard("torvalds/linux"))
        # Fixed value: the chart function computes the same shard in JavaScript.
        self.assertEqual(store.series_shard("torvalds/linux"), 913)


if __name__ == "__main__":
    unittest.main()
