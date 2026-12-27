"""usage_report 单元测试：聚合、占比、demo、缺文件/缺字段报错。

运行：python3 -m unittest discover -s tests -v
"""

import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import usage_report as ur  # noqa: E402

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "usage_report.py"


def rec(day, category, inp, out):
    return {
        "day": day,
        "category": category,
        "input_tokens": inp,
        "output_tokens": out,
    }


class AggregateTests(unittest.TestCase):
    def test_daily_totals_and_window(self):
        records = [
            rec(date(2026, 12, 27), "主对话", 100, 10),
            rec(date(2026, 12, 27), "子代理", 50, 5),
            rec(date(2026, 12, 26), "主对话", 200, 20),
            rec(date(2026, 12, 1), "主对话", 999, 999),  # 窗口外，应排除
        ]
        report = ur.aggregate(records, days=14)
        self.assertEqual(report["end_date"], "2026-12-27")
        self.assertEqual(report["start_date"], "2026-12-14")
        self.assertEqual(report["record_count"], 3)
        self.assertEqual(report["total_tokens"], 100 + 10 + 50 + 5 + 200 + 20)
        by_date = {d["date"]: d for d in report["daily"]}
        self.assertEqual(len(report["daily"]), 14)
        self.assertEqual(by_date["2026-12-27"]["total_tokens"], 165)
        self.assertEqual(by_date["2026-12-26"]["total_tokens"], 220)
        self.assertEqual(by_date["2026-12-25"]["total_tokens"], 0)

    def test_category_share_sums_to_one_and_sorted(self):
        records = [
            rec(date(2026, 12, 27), "主对话", 300, 0),
            rec(date(2026, 12, 27), "浏览器", 100, 0),
        ]
        report = ur.aggregate(records, days=7)
        cats = report["categories"]
        self.assertEqual([c["category"] for c in cats], ["主对话", "浏览器"])
        self.assertAlmostEqual(cats[0]["share"], 0.75)
        self.assertAlmostEqual(cats[1]["share"], 0.25)
        self.assertAlmostEqual(sum(c["share"] for c in cats), 1.0)

    def test_days_must_be_positive(self):
        with self.assertRaises(ur.UsageDataError):
            ur.aggregate([rec(date(2026, 12, 27), "主对话", 1, 1)], days=0)


class LoadRecordsTests(unittest.TestCase):
    def _write(self, text):
        fh = tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False, encoding="utf-8"
        )
        fh.write(text)
        fh.close()
        self.addCleanup(Path(fh.name).unlink, missing_ok=True)
        return Path(fh.name)

    def test_load_date_and_ts_variants(self):
        path = self._write(
            '{"date": "2026-12-27", "category": "主对话", '
            '"input_tokens": 10, "output_tokens": 2}\n'
            '{"ts": "2026-12-26T08:00:00+08:00", "category": "Feed", '
            '"input_tokens": 5, "output_tokens": 1}\n'
            "\n"
        )
        records = ur.load_records(path)
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["day"], date(2026, 12, 27))
        self.assertEqual(records[1]["day"], date(2026, 12, 26))

    def test_missing_file_errors(self):
        with self.assertRaises(ur.UsageDataError):
            ur.load_records(Path("/nonexistent/usage.jsonl"))

    def test_missing_field_errors(self):
        path = self._write(
            '{"date": "2026-12-27", "category": "主对话", "input_tokens": 10}\n'
        )
        with self.assertRaises(ur.UsageDataError) as ctx:
            ur.load_records(path)
        self.assertIn("output_tokens", str(ctx.exception))

    def test_missing_date_and_ts_errors(self):
        path = self._write(
            '{"category": "主对话", "input_tokens": 10, "output_tokens": 2}\n'
        )
        with self.assertRaises(ur.UsageDataError):
            ur.load_records(path)

    def test_invalid_json_errors(self):
        path = self._write("not json\n")
        with self.assertRaises(ur.UsageDataError):
            ur.load_records(path)

    def test_empty_file_errors(self):
        path = self._write("\n\n")
        with self.assertRaises(ur.UsageDataError):
            ur.load_records(path)


class DemoAndCliTests(unittest.TestCase):
    def test_demo_records_aggregate(self):
        records = ur.demo_records(today=date(2026, 12, 27))
        report = ur.aggregate(records, days=14)
        self.assertGreater(report["total_tokens"], 0)
        self.assertTrue(report["categories"])

    def test_cli_demo_json_is_labeled(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--demo", "--json"],
            capture_output=True,
            text=True,
            check=True,
        )
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["demo"])
        self.assertIn("demo", payload["source"])
        self.assertIn("不等于官方额度扣减", payload["disclaimer"])

    def test_cli_demo_text_has_bar_and_label(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--demo", "--days", "7"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("DEMO", proc.stdout)
        self.assertIn("█", proc.stdout)
        self.assertIn("分类占比", proc.stdout)

    def test_cli_missing_file_exit_nonzero(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "/nonexistent/usage.jsonl"],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("不存在", proc.stderr)

    def test_cli_no_path_no_demo_errors(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT)], capture_output=True, text=True
        )
        self.assertNotEqual(proc.returncode, 0)


if __name__ == "__main__":
    unittest.main()
