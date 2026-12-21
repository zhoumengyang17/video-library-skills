#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_toolbox 统一正则、强签名与路径工具的冒烟测试（不依赖外部程序）。

运行：
    python -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import unittest

SCRIPTS = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "scripts"))
sys.path.insert(0, SCRIPTS)

import _toolbox as tb  # noqa: E402


class TestQQ(unittest.TestCase):
    def test_hits(self):
        for s in ("QQ 195383233", "qq号:12345678", "q群 888888",
                  "Q群：12345678901"):
            with self.subTest(s=s):
                self.assertIsNotNone(tb.QQ_RE.search(s))

    def test_misses(self):
        # 不足 5 位的数字、普通年份不应命中
        for s in ("编号1234", "195383233",  # 单独裸号不在 QQ_RE 范围，由强签名处理
                  "2024年"):
            with self.subTest(s=s):
                self.assertIsNone(tb.QQ_RE.search(s))


class TestWechat(unittest.TestCase):
    def test_hits(self):
        for s in ("公众号：小谧蜂", "加微信abc", "公总号测试",
                  "wx:abcd1234", "wechat_foo"):
            with self.subTest(s=s):
                self.assertIsNotNone(tb.WECHAT_RE.search(s))

    def test_misses(self):
        for s in ("wx abc", "公众场合"):
            with self.subTest(s=s):
                self.assertIsNone(tb.WECHAT_RE.search(s))


class TestURL(unittest.TestCase):
    def test_hits(self):
        for s in ("访问 www.example.com", "https://a.b.cn/path",
                  "site.example.club。", "v.qq.com", "t.me/foo"):
            with self.subTest(s=s):
                self.assertIsNotNone(tb.URL_RE.search(s))

    def test_misses(self):
        # 历史误报案例：码率标记、英文单词、残缺域名
        for s in ("@448kbps", "Made in Japan", "pan. 开头无后续",
                  "example", "a.b.cdef"):
            with self.subTest(s=s):
                self.assertIsNone(tb.URL_RE.search(s))


class TestGarbled(unittest.TestCase):
    def test_hits(self):
        for s in ("标题锟斤拷结尾", "\ufffd\ufffd\ufffd"):
            with self.subTest(s=s):
                self.assertIsNotNone(tb.GARBLED_RE.search(s))

    def test_misses(self):
        for s in ("正常中文标题", "café"):
            with self.subTest(s=s):
                self.assertIsNone(tb.GARBLED_RE.search(s))


class TestSubtitleAd(unittest.TestCase):
    def test_strong_hits(self):
        for s in ("更多影视信息 关注QQ", "QQ 195383233",
                  "t.me/somechannel", "封装：老K", "影片封裝:老ｋ",
                  "CANAL TELEGRAM now", "lapum group"):
            with self.subTest(s=s):
                self.assertTrue(tb.is_subtitle_ad(s))

    def test_dialogue_misses(self):
        # 剧情台词 / 技术性"制作特辑"不得被强签名误判
        for s in ("这是制作特辑的内容", "我们一起去看电影吧",
                  "字幕翻译：张三", "本段无广告"):
            with self.subTest(s=s):
                self.assertFalse(tb.is_subtitle_ad(s))


class TestDisposition(unittest.TestCase):
    def test_seven_flags(self):
        self.assertEqual(len(tb.DISPOSITION_FLAGS), 7)
        self.assertIn("commentary", tb.DISPOSITION_FLAGS)


class TestEnsureUniquePath(unittest.TestCase):
    def test_collision_gets_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p1 = tb.ensure_unique_path(d, "a.mp4", "source1")
            open(p1, "w").close()
            p2 = tb.ensure_unique_path(d, "a.mp4", "source2")
            self.assertNotEqual(p1, p2)
            self.assertTrue(os.path.basename(p2).startswith("a_"))
            self.assertTrue(p2.endswith(".mp4"))

    def test_no_collision(self):
        with tempfile.TemporaryDirectory() as d:
            p = tb.ensure_unique_path(d, "b.mp4", "x")
            self.assertEqual(p, os.path.join(d, "b.mp4"))


class TestSafeName(unittest.TestCase):
    def test_basic(self):
        for p in (r"C:\目录\电影 名.mkv", "/目录/电影 名.mkv"):
            with self.subTest(path=p):
                n = tb.safe_name(p)
                self.assertNotIn(" ", n)
                self.assertTrue(n.startswith("电影_名"), n)


if __name__ == "__main__":
    unittest.main()
