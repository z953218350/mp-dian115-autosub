import tempfile
import unittest
from pathlib import Path

from mp_dian115.matcher import (
    parse_episodes_csv,
    rank_and_filter_shares,
    scan_local_strm_episodes,
)


class TestMatcher(unittest.TestCase):
    def test_parse_episodes_csv_handles_ranges_and_lists(self):
        self.assertEqual(parse_episodes_csv("1,2, 5-7"), {1, 2, 5, 6, 7})
        self.assertEqual(parse_episodes_csv("10-8"), {8, 9, 10})
        self.assertEqual(parse_episodes_csv(""), set())

    def test_scan_local_strm_episodes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            s1 = root / "Season 1"
            s1.mkdir()
            (s1 / "Show.S01E01.2160p.strm").write_text("", encoding="utf-8")
            (s1 / "Show.S01E02.2160p.strm").write_text("", encoding="utf-8")
            (s1 / "Show.S02E01.2160p.strm").write_text("", encoding="utf-8")
            self.assertEqual(scan_local_strm_episodes(root, season=1), {1, 2})
            self.assertEqual(scan_local_strm_episodes(root, season=2), {1})

    def test_unlocked_share_filters_out_all_paid_shares(self):
        items = [
            {
                "share_id": 1,
                "is_unlocked": False,
                "unlock_cost": 5,
                "tag": "DT2|4K|WEB-DL|DV|CHS",
                "episodes_csv": "1-24",
                "total_size_bytes": 50_000,
            },
            {
                "share_id": 2,
                "is_unlocked": True,
                "unlock_cost": 3,
                "tag": "DT2|4K|WEB-DL|HDR|CHS",
                "episodes_csv": "1-24",
                "total_size_bytes": 40_000,
            },
        ]
        ranked = rank_and_filter_shares(
            items,
            missing_episodes={23, 24},
            prefer_4k=True,
            max_points_remaining=10,
            skip_paid_if_unlocked=True,
        )
        self.assertEqual([x["share_id"] for x in ranked], [2])

    def test_point_budget_blocks_expensive_paid_shares(self):
        items = [
            {
                "share_id": 10,
                "is_unlocked": False,
                "unlock_cost": 12,
                "tag": "DT2|4K|WEB-DL",
                "episodes_csv": "1-10",
            },
            {
                "share_id": 11,
                "is_unlocked": False,
                "unlock_cost": 4,
                "tag": "DT2|4K|WEB-DL",
                "episodes_csv": "1-10",
            },
            {
                "share_id": 12,
                "is_unlocked": False,
                "unlock_cost": 0,
                "tag": "DT2|1080P|WEB-DL",
                "episodes_csv": "1-10",
            },
        ]
        ranked = rank_and_filter_shares(
            items,
            missing_episodes={9, 10},
            prefer_4k=True,
            max_points_remaining=5,
        )
        # Paid share 10 (cost 12) blocked; free share 12 ranks ahead of paid share 11
        self.assertEqual([x["share_id"] for x in ranked], [12, 11])

    def test_ignores_stale_shares_not_covering_missing_episodes(self):
        items = [
            {
                "share_id": 20,
                "is_unlocked": True,
                "unlock_cost": 0,
                "tag": "DT2|4K|WEB-DL",
                "episodes_csv": "1-17",
            },
            {
                "share_id": 21,
                "is_unlocked": False,
                "unlock_cost": 2,
                "tag": "DT2|4K|WEB-DL|DV",
                "episodes_csv": "1-24",
            },
        ]
        ranked = rank_and_filter_shares(
            items,
            missing_episodes={23, 24},
            max_points_remaining=10,
        )
        self.assertEqual([x["share_id"] for x in ranked], [21])


if __name__ == "__main__":
    unittest.main()
