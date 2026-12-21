#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MKV 字幕事件级无损清理测试。

依赖 mkvmerge/mkvextract/mkvpropedit（MKVToolNix）；本机未安装时整体跳过，
不允许在测试中擅自安装软件。
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "scripts"))
sys.path.insert(0, SCRIPTS)

import _toolbox as tb  # noqa: E402

HAVE_MKV = all(tb.find_tool(n) for n in
                ("mkvmerge", "mkvextract", "mkvpropedit"))


def run_script(name, *args):
    return subprocess.run(
        [sys.executable, os.path.join(SCRIPTS, name), *args],
        capture_output=True, text=True, timeout=900)


@unittest.skipUnless(HAVE_MKV, "未安装 MKVToolNix，跳过 MKV 无损清理测试")
class TestMkvClean(unittest.TestCase):
    def test_event_level_clean(self):
        tmp = tempfile.mkdtemp(prefix="vca_mkv_")
        work = os.path.join(tmp, "work")
        os.makedirs(work)
        srt = os.path.join(tmp, "a.srt")
        with open(srt, "w", encoding="utf-8") as f:
            f.write("1\n00:00:01,000 --> 00:00:03,000\n"
                    "更多影视信息 关注QQ 195383233\n"
                    "2\n00:00:04,000 --> 00:00:06,000\n正常剧情台词\n")
        mkv = os.path.join(tmp, "movie.mkv")
        ffmpeg = tb.find_tool("ffmpeg")
        subprocess.run([ffmpeg, "-y", "-v", "error", "-f", "lavfi", "-i",
                        "color=c=red:s=160x120:d=8", "-i", srt,
                        "-map", "0:v", "-map", "1:s", "-c:v", "libx264",
                        "-c:s", "srt", mkv], check=True)

        self.assertEqual(
            run_script("enumerate_videos.py", tmp, work).returncode, 0)
        self.assertEqual(run_script("probe_all.py", work).returncode, 0)
        self.assertEqual(run_script("sub_survey.py", work).returncode, 0)
        self.assertEqual(run_script("sub_text_audit.py", work).returncode, 0)
        self.assertEqual(run_script("sub_clean.py", work, "manifest").returncode, 0)
        r = run_script("sub_clean.py", work, "one", "movie.mkv")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        with open(os.path.join(work, "sub_clean_log.jsonl"),
                  encoding="utf-8") as fh:
            logs = [json.loads(l) for l in fh if l.strip()]
        self.assertTrue(logs)
        rec = logs[-1]
        self.assertTrue(rec["ok"])
        self.assertTrue(rec["removed"])
        self.assertTrue(os.path.exists(rec["out_mkv"]))


if __name__ == "__main__":
    unittest.main()
