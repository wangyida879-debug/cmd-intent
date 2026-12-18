#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""usage_stats.py 的回归测试（仅用标准库 unittest）。

运行（Windows）：
    py -3 -m unittest discover -s tests -v
运行（macOS / Linux）：
    python3 -m unittest discover -s tests -v
"""
import shutil
import subprocess
import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "usage_stats.py"


def run_script(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )


class UsageStatsTest(unittest.TestCase):
    def setUp(self):
        # 临时目录放在 tests 下并显式建目录，兼容受限沙箱（tempfile 的 0o700 ACL 可能被拒）
        self.tmpdir = Path(__file__).resolve().parent / ("tmp_" + uuid.uuid4().hex[:8])
        self.tmpdir.mkdir()
        self.addCleanup(shutil.rmtree, self.tmpdir, ignore_errors=True)

    def write_bytes(self, name, data):
        path = self.tmpdir / name
        path.write_bytes(data)
        return str(path)

    def write_text(self, name, text):
        return self.write_bytes(name, text.encode("utf-8"))

    def test_normal_metrics(self):
        path = self.write_text(
            "normal.jsonl",
            "\n".join(
                [
                    '{"ts":"2026-12-17","verdict":"A","asked":true,"n_q":2,"signal":"accepted","gap":"none"}',
                    '{"ts":"2026-12-17","verdict":"A","asked":true,"n_q":1,"signal":"partial","gap":"missing_context"}',
                    '{"ts":"2026-12-17","verdict":"B","asked":false,"n_q":0,"signal":"accepted","gap":"none"}',
                    '{"ts":"2026-12-17","verdict":"CLEAR","asked":false,"n_q":0,"signal":"rejected","gap":"missing_context"}',
                    '{"ts":"2026-12-17","verdict":"CLEAR","asked":false,"n_q":0,"signal":"accepted","gap":"none"}',
                    '{"ts":"2026-12-17","verdict":"NORMAL","asked":false,"n_q":0,"signal":"accepted","gap":"none"}',
                    '{"ts":"2026-12-17","verdict":"A","asked":true,"n_q":1,"signal":"pending","gap":"none"}',
                ]
            )
            + "\n",
        )
        proc = run_script(path)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn(
            "总记录 7 条，待回填 1 条，非 pending 6 条，"
            "有效计分样本 5 条（不含 NORMAL、pending）",
            proc.stdout,
        )
        self.assertIn("总体指标：样本不足", proc.stdout)
        self.assertIn("需 ≥ 20", proc.stdout)
        self.assertIn("误问计数：0 条 / A、B 非 pending 3 条", proc.stdout)
        self.assertIn("漏问计数：1 条 / CLEAR 非 pending 2 条", proc.stdout)
        self.assertIn(
            "采纳计数：accepted 3 条，partial 1 条 / 有效计分样本 5 条",
            proc.stdout,
        )
        self.assertNotIn("%", proc.stdout)
        self.assertIn("2× missing_context", proc.stdout)
        self.assertNotIn("none", proc.stdout)
        self.assertEqual(proc.stderr, "")

    def test_19_scored_samples_insufficient_no_ratio(self):
        rows = (
            [
                '{"verdict":"CLEAR","asked":false,"n_q":0,"signal":"accepted","gap":"none"}'
            ]
            * 19
            + [
                '{"verdict":"NORMAL","asked":false,"n_q":0,"signal":"accepted","gap":"none"}'
            ]
            * 5
            + [
                '{"verdict":"A","asked":true,"n_q":1,"signal":"pending","gap":"none"}'
            ]
            * 3
        )
        path = self.write_text("s19.jsonl", "\n".join(rows) + "\n")
        proc = run_script(path)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("有效计分样本 19 条", proc.stdout)
        self.assertIn("样本不足", proc.stdout)
        self.assertIn("需 ≥ 20", proc.stdout)
        self.assertNotIn("%", proc.stdout)
        self.assertNotIn("达标", proc.stdout)
        self.assertIn("误问计数：0 条 / A、B 非 pending 0 条", proc.stdout)
        self.assertIn("漏问计数：0 条 / CLEAR 非 pending 19 条", proc.stdout)
        self.assertIn(
            "采纳计数：accepted 19 条，partial 0 条 / 有效计分样本 19 条",
            proc.stdout,
        )
        self.assertEqual(proc.stderr, "")

    def test_20_scored_samples_outputs_ratios(self):
        rows = (
            [
                '{"verdict":"A","asked":true,"n_q":1,"signal":"accepted","gap":"none"}'
            ]
            * 10
            + [
                '{"verdict":"CLEAR","asked":false,"n_q":0,"signal":"accepted","gap":"none"}'
            ]
            * 10
        )
        path = self.write_text("s20.jsonl", "\n".join(rows) + "\n")
        proc = run_script(path)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("有效计分样本 20 条", proc.stdout)
        self.assertNotIn("样本不足", proc.stdout)
        self.assertIn("误问率 0/10 = 0.0%", proc.stdout)
        self.assertIn("漏问率 0/10 = 0.0%", proc.stdout)
        self.assertIn("采纳率 (20 + 0×0.5)/20 = 100.0%", proc.stdout)

    def test_legacy_gap_and_invalid_enum_not_echoed(self):
        path = self.write_text(
            "privacy.jsonl",
            "\n".join(
                [
                    '{"verdict":"CLEAR","asked":false,"n_q":0,"signal":"accepted","gap":"自由文本秘密GAP"}',
                    '{"verdict":"CLEAR","asked":false,"n_q":0,"signal":"accepted","gap":"非法枚举SECRET"}',
                    '{"verdict":"BADVERDICT_SECRET","signal":"accepted"}',
                    '{"verdict":"A","asked":true,"n_q":1,"signal":"BADSIGNAL_SECRET"}',
                    '{"verdict":"A","asked":true,"n_q":1,"signal":"accepted","gap":"none"}',
                ]
            )
            + "\n",
        )
        proc = run_script(path)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        combined = proc.stdout + proc.stderr
        for secret in (
            "自由文本秘密GAP",
            "非法枚举SECRET",
            "BADVERDICT_SECRET",
            "BADSIGNAL_SECRET",
        ):
            self.assertNotIn(secret, combined)
        self.assertIn("总记录 3 条", proc.stdout)
        self.assertIn("2× other", proc.stdout)
        self.assertIn("共跳过 2 条坏行", proc.stderr)
        self.assertRegex(proc.stderr, r"第 3 行无效")
        self.assertRegex(proc.stderr, r"第 4 行无效")
        self.assertIn("verdict 非法", proc.stderr)
        self.assertIn("signal 非法", proc.stderr)

    def test_bad_lines_skipped(self):
        path = self.write_text(
            "bad.jsonl",
            "\n".join(
                [
                    '{"verdict":"A","asked":true,"n_q":1,"signal":"accepted","gap":"none"}',
                    "not-json",
                    "[1, 2]",
                    "123",
                    '{"verdict":"X","signal":"accepted"}',
                    '{"verdict":"B","signal":"weird"}',
                    '{"verdict":"B","asked":false,"n_q":0,"signal":"accepted","gap":null}',
                ]
            )
            + "\n",
        )
        proc = run_script(path)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("总记录 2 条", proc.stdout)
        self.assertIn("共跳过 5 条坏行", proc.stderr)
        for lineno in ("2", "3", "4", "5", "6"):
            self.assertRegex(proc.stderr, rf"第 {lineno} 行")
        self.assertNotIn("Traceback", proc.stderr)

    def test_missing_file(self):
        proc = run_script(str(self.tmpdir / "does-not-exist.jsonl"))
        self.assertEqual(proc.returncode, 3)
        self.assertIn("文件不存在", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_directory_instead_of_file(self):
        proc = run_script(str(self.tmpdir))
        self.assertEqual(proc.returncode, 3)
        self.assertIn("目录", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_invalid_utf8(self):
        path = self.write_bytes("gbk.jsonl", "记录".encode("gbk") + b"\xff\n")
        proc = run_script(path)
        self.assertEqual(proc.returncode, 4)
        self.assertIn("UTF-8", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_empty_file(self):
        path = self.write_text("empty.jsonl", "")
        proc = run_script(path)
        self.assertEqual(proc.returncode, 5)
        self.assertIn("记录为空", proc.stderr)

    def test_only_bad_lines(self):
        path = self.write_text("onlybad.jsonl", "not-json\n123\n")
        proc = run_script(path)
        self.assertEqual(proc.returncode, 5)
        self.assertIn("记录为空", proc.stderr)
        self.assertIn("跳过 2 条坏行", proc.stderr)

    def test_no_args(self):
        proc = run_script()
        self.assertEqual(proc.returncode, 2)
        self.assertIn("用法", proc.stderr)

    def test_legacy_utterance_not_printed(self):
        path = self.write_text(
            "legacy.jsonl",
            '{"ts":"2026-12-17 15:20:00","utterance":"敏感原话XYZ","verdict":"CLEAR",'
            '"asked":false,"n_q":0,"signal":"accepted","gap":""}\n',
        )
        proc = run_script(path)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("敏感原话XYZ", proc.stdout + proc.stderr)
        self.assertIn("总记录 1 条", proc.stdout)

    def test_a_not_asked_warning(self):
        path = self.write_text(
            "a.jsonl",
            '{"verdict":"A","asked":false,"n_q":0,"signal":"accepted","gap":"none"}\n',
        )
        proc = run_script(path)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("A 档未提问 1 条", proc.stdout)


if __name__ == "__main__":
    unittest.main()
