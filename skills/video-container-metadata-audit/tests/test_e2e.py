#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ffmpeg 合成文件的端到端冒烟测试。

覆盖修复前的 P0 静默漏检场景：mov_text 转码审计、attached_pic 封面普查、
probe 增量续跑、非 MKV 对账跳过。本机缺少 ffmpeg 时整体跳过。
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

FFMPEG = tb.find_tool("ffmpeg")
FFPROBE = tb.find_tool("ffprobe")
HAVE_FFMPEG = bool(FFMPEG and FFPROBE)

AD_SRT = "1\n00:00:01,000 --> 00:00:03,000\n更多影视信息 关注QQ 195383233\n"


def run_script(name, *args):
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    return subprocess.run(
        [sys.executable, os.path.join(SCRIPTS, name), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=env, timeout=600)


def make_ad_srt(path):
    with open(path, "w", encoding="utf-8") as f:
        f.write(AD_SRT)


@unittest.skipUnless(HAVE_FFMPEG, "本机未安装 ffmpeg/ffprobe，跳过端到端测试")
class TestE2E(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="vca_e2e_")
        self.work = os.path.join(self.tmp, "work")
        os.makedirs(self.work)

    def _probe_pipeline(self):
        r = run_script("enumerate_videos.py", self.tmp, self.work)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = run_script("probe_all.py", self.work)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_mov_text_transcode_audit(self):
        srt = os.path.join(self.tmp, "a.srt")
        make_ad_srt(srt)
        mp4 = os.path.join(self.tmp, "mov.mp4")
        r = subprocess.run(
            [FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i",
             "color=c=red:s=160x120:d=4", "-i", srt,
             "-map", "0:v", "-map", "1:s", "-c:v", "libx264",
             "-c:s", "mov_text", mp4], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

        self._probe_pipeline()
        self.assertEqual(run_script("sub_survey.py", self.work).returncode, 0)
        r = run_script("sub_text_audit.py", self.work)
        self.assertEqual(r.returncode, 0, r.stderr)

        with open(os.path.join(self.work, "sub_audit_log.jsonl"),
                  encoding="utf-8") as fh:
            logs = [json.loads(l) for l in fh if l.strip()]
        self.assertEqual(len(logs), 1)
        rec = logs[0]
        self.assertTrue(rec["ok"])
        self.assertTrue(rec["transcoded"])          # mov_text 走了转码
        self.assertEqual(rec["coverage"], "full")
        self.assertTrue(any("195383233" in h["text"] for h in rec["A"]))

    def test_attached_pic_covers_survey(self):
        base = os.path.join(self.tmp, "base.mp4")
        cover = os.path.join(self.tmp, "c.jpg")
        target = os.path.join(self.tmp, "withcover.mp4")
        subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i",
                        "color=c=red:s=160x120:d=1", "-c:v", "libx264", base],
                       check=True)
        subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i",
                        "color=c=green:s=64x64:d=1", "-frames:v", "1", cover],
                       check=True)
        subprocess.run([FFMPEG, "-y", "-v", "error", "-i", base, "-i", cover,
                        "-map", "0:v", "-map", "1:v", "-c", "copy",
                        "-disposition:v:1", "attached_pic", target], check=True)

        self._probe_pipeline()
        r = run_script("classify_findings.py", self.work)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(self.work, "findings.json"),
                  encoding="utf-8") as fh:
            findings = json.load(fh)
        survey = findings["_meta"].get("covers_survey", [])
        self.assertTrue(survey)  # 修复前无标签 MP4 封面会漏登记

    def test_probe_incremental(self):
        mp4 = os.path.join(self.tmp, "a.mp4")
        subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i",
                        "color=c=red:s=160x120:d=1", "-c:v", "libx264", mp4],
                       check=True)
        self._probe_pipeline()
        jsonl = os.path.join(self.work, "probe_results.jsonl")
        with open(jsonl, encoding="utf-8") as fh:
            first = sum(1 for _ in fh)
        # 第二次跑：增量续跑，不应重探
        r = run_script("probe_all.py", self.work)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(jsonl, encoding="utf-8") as fh:
            second = sum(1 for _ in fh)
        self.assertEqual(first, second)

    def test_verify_non_mkv_skip(self):
        mp4 = os.path.join(self.tmp, "a.mp4")
        subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i",
                        "color=c=red:s=160x120:d=1", "-c:v", "libx264", mp4],
                       check=True)
        copy = os.path.join(self.tmp, "b.mp4")
        import shutil
        shutil.copy2(mp4, copy)
        r = run_script("verify_lossless.py", mp4, copy)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("跳过", r.stdout)


if __name__ == "__main__":
    unittest.main()
