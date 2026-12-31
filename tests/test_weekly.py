"""Offline weekly reports from synthetic Eagle metadata and temporary local files."""

import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "aesthetic-daily" / "scripts"
with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
    import weekly


def sha(content):
    return hashlib.sha256(content).hexdigest()


def contents(folder):
    return {
        file.relative_to(folder): file.read_bytes() for file in folder.rglob("*") if file.is_file()
    }


class WeeklyTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.drive = base / "手选 图"
        self.drive.mkdir()
        self.work = base / "reports"
        self.lib = base / "example.library"
        self.context = (self.lib, "root", {"scene": "01"})
        self.add("a", "2026-01-05", b"a")
        (self.drive / "renamed.JPG").write_bytes(b"a")

    def add(self, item_id, date, content, **fields):
        folder = self.lib / "images" / (item_id + ".info")
        folder.mkdir(parents=True)
        item = dict(
            id=item_id,
            folders=["scene"],
            name="sample",
            ext="png",
            tags=["作者：Artist", "平台：Site", "采集日期：" + date],
            url="https://example.org/" + item_id,
            annotation="评分：3/4/5/3/3/4",
        )
        item.update(fields)
        weekly.write(folder / "metadata.json", item)
        (folder / "sample.png").write_bytes(content)

    def report(self, end="2026-01-11"):
        with patch.object(weekly, "build_opener", side_effect=AssertionError):
            path, summary = weekly.run(self.work, self.drive, self.context, weekly.window(end))
        self.assertEqual(summary, weekly.read(path / "inventory.json")["summary"])
        return path, summary

    def test_window_and_dates(self):
        self.assertEqual(weekly.window("2027-01-03")[0], "2026-12-28")
        self.assertEqual(weekly.window("2024-03-06")[0], "2024-02-29")
        self.assertEqual(weekly.day({"annotation": "发布日期：2025-12-12", "mtime": 123}), "")
        self.assertEqual(weekly.day({"tags": ["批次:2026-03-04-pm"]}), "2026-03-04")
        self.assertIsNone(weekly.score({"annotation": "评分：24/30"})["six"])

    def test_originals_unchanged_scope_and_replay(self):
        self.add("b", "2026-01-06", b"a")
        self.add("deleted", "2026-01-07", b"d", isDeleted=True)
        self.add("outside", "2026-01-08", b"o", folders=["other"])
        self.add("unknown", "", b"u")
        self.add("late", "2026-01-12", b"l")
        self.add("old", "2025-12-01", b"a")
        (self.drive / "nested").mkdir()
        (self.drive / "nested" / "copy.png").write_bytes(b"a")
        before = contents(self.lib), contents(self.drive)
        p, s = self.report()
        self.assertEqual(
            [s[k] for k in ("raw", "works", "picked", "first_seen", "drive_files", "matched")],
            [2, 1, 1, 0, 2, 1],
        )
        self.assertEqual(s["undated"], ["unknown"])
        first = contents(p)
        self.report()
        self.assertEqual(first, contents(p))
        self.assertEqual(before, (contents(self.lib), contents(self.drive)))
        with self.assertRaises(ValueError):
            weekly.run(self.lib, self.drive, self.context, weekly.window("2026-01-11"))
        self.context = (self.lib, "another-root", {})
        with self.assertRaises(ValueError):
            self.report()
        self.assertEqual(first, contents(p))

    def test_historical_selection_not_a_new_collection(self):
        self.add("old", "2026-01-06", b"b")
        self.add("new", "2026-01-13", b"c")
        self.report()
        (self.drive / "old.png").write_bytes(b"b")
        _, s = self.report("2026-01-18")
        self.assertEqual(s["new_older_selections"], ["old"])
        self.assertEqual((s["works"], s["picked"], s["first_seen"]), (1, 0, 1))

    def test_manual_variants_and_reject_cycles(self):
        (self.drive / "small.png").write_bytes(b"preview")
        file = self.work / "weekly" / "confirmed-variants.json"
        weekly.write(file, {sha(b"preview"): sha(b"a")})
        _, s = self.report()
        self.assertEqual((s["drive_hashes"], s["drive_groups"]), (2, 1))
        weekly.write(file, {sha(b"preview"): sha(b"a"), sha(b"a"): sha(b"preview")})
        with self.assertRaises(ValueError):
            self.report()

    def test_review_gate_and_local_exclusions(self):
        self.add("b", "2026-01-05", b"b")
        self.add("c", "2026-01-06", b"c")
        self.add("repost", "2026-01-07", b"c")
        scores = {
            sha(b): dict(six=[4] * 6, reviewed=True, reason="window light")
            for b in [b"a", b"b", b"c"]
        }
        out = self.work / "weekly"
        weekly.write(out / "reviews.json", scores)
        p, _ = self.report()
        snapshot = weekly.read(p / "inventory.json")
        self.assertEqual(len(snapshot["observation_checks"]), 1)
        self.assertEqual(len(snapshot["evidence"]), 3)
        self.assertEqual(snapshot["authors"][0]["passed_mean"], 24)
        self.assertEqual(snapshot["week"][0]["score"]["total"], 22)
        scores[sha(b"c")]["six"] = [True, 4, 4, 4, 4, 4]
        weekly.write(out / "reviews.json", scores)
        _, s = self.report()
        self.assertTrue(s["errors"])
        self.assertFalse(weekly.read(p / "inventory.json")["observation_checks"])
        weekly.write(out / "known-artists.json", ["ARTIST"])
        self.report()
        self.assertFalse(weekly.read(p / "inventory.json")["authors"])

    def test_later_source_does_not_invent_another_day(self):
        self.add("b", "2026-01-05", b"b")
        self.add("c", "2026-01-05", b"c", url="")
        self.add("source", "2026-01-06", b"c")
        weekly.write(self.work / "weekly/reviews.json", {
            sha(b): dict(six=[4]*6, reviewed=True, reason="lighting") for b in [b"a", b"b", b"c"]
        })
        folder, summary = self.report()
        self.assertEqual(summary["works"], 3)
        self.assertFalse(weekly.read(folder / "inventory.json")["observation_checks"])

    def test_single_item_multiple_uses_and_blind_view(self):
        self.context[2].update(main="审美主选", photo="Cosplay 摄影")
        self.add("b", "2026-01-06", b"a", folders=["main", "scene", "photo"],
                 tags=["采集日期：2026-01-06", "合成场景"])
        p, s = self.report()
        self.assertEqual(s["works"], 1)
        self.assertEqual(s["uses"], {"审美主选": 1, "技法参考": 0, "Cosplay 摄影": 1})
        self.assertEqual(s["picked_uses"], s["uses"])
        data = weekly.read(p / "inventory.json")["week"][0]
        self.assertEqual(data["board"], "01")
        self.assertEqual(data["photo_tags"], ["合成场景"])
        html = (p / "周复盘.html").read_text(encoding="utf-8")
        self.assertIn('<body class="blind">', html)
        self.assertIn("结束盲评", html)

    def test_only_verified_manifest_can_supply_missing_date(self):
        self.add("b", "", b"b", tags=[])
        self.add("c", "", b"c", tags=[])
        entry = dict(
            eagle_id="b",
            state="verified",
            author="Second",
            date="2026-01-06",
            reviewed=True,
            scores=[4] * 6,
        )
        weekly.write(
            self.work / "runs" / "slot" / "manifest.json",
            dict(session="slot", items=[entry, dict(entry, eagle_id="c", state="submitted")]),
        )
        p, s = self.report()
        self.assertEqual((s["raw"], len(s["pending"]), s["undated"]), (2, 1, ["c"]))
        self.assertEqual(weekly.read(p / "inventory.json")["week"][1]["score"]["kind"], "日更清单")

    def test_untrusted_labels_are_data(self):
        self.add(
            "unsafe",
            "2026-01-06",
            b"d",
            url="javascript:alert(1)",
            tags=["作者：</script><script>bad()</script>", "采集日期：2026-01-06"],
        )
        p, _ = self.report()
        html = (p / "周复盘.html").read_text(encoding="utf-8")
        self.assertNotIn("javascript:alert", html)
        self.assertNotIn("<script>bad()", html)
        self.assertNotIn("/*REPORT_DATA*/", html)
        self.assertIn("新署名作品", html)
