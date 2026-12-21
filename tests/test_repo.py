#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Repository-level checks for Video Library Skills.

Runs on Python 3.10+ with the standard library only, so CI can execute it on
Linux and Windows before/without the external ffmpeg and MKVToolNix tools.
"""
import ast
import importlib.util
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUBPROCESS_ENV = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}

EXPECTED_SKILLS = {
    "collection-reconciliation",
    "media-library-catalog",
    "subtitle-library-hygiene",
    "video-container-metadata-audit",
    "video-library-hygiene",
    "video-naming-normalization",
    "video-spec-report",
}

LEAK_PATTERNS = [
    re.compile(r"C:\\Users\\zmy", re.I),
    re.compile(r"F:\\Video Series", re.I),
    re.compile(r"G:\\VideoSeries_Backup", re.I),
    re.compile(r"E:\\VS_clean_staging", re.I),
    re.compile(r"WinGet\\Packages\\Gyan\.FFmpeg", re.I),
    re.compile(r"sandbox_runtime", re.I),
]


def read_text(path):
    return path.read_text(encoding="utf-8-sig")


class TestSkillsMetadata(unittest.TestCase):
    def test_expected_skill_directories_exist(self):
        actual = {p.name for p in (ROOT / "skills").iterdir() if p.is_dir()}
        self.assertEqual(actual, EXPECTED_SKILLS)

    def test_skill_markdown_frontmatter(self):
        for name in sorted(EXPECTED_SKILLS):
            path = ROOT / "skills" / name / "SKILL.md"
            with self.subTest(skill=name):
                self.assertTrue(path.is_file(), path)
                text = read_text(path)
                self.assertTrue(text.startswith("---\n"), "missing YAML frontmatter")
                end = text.find("\n---", 4)
                self.assertGreater(end, 0, "unterminated frontmatter")
                fm = text[4:end]
                m = re.search(r"^name:\s*(\S+)\s*$", fm, re.M)
                self.assertIsNotNone(m, "missing name field")
                self.assertEqual(m.group(1), name)
                self.assertRegex(m.group(1), r"^[a-z0-9-]+$")
                self.assertIsNotNone(re.search(r"^description:\s*\S", fm, re.M),
                                     "missing description field")
                self.assertIsNotNone(re.search(r"^license:\s*MIT\s*$", fm, re.M),
                                     "license should be MIT")

    def test_marketplace_manifest(self):
        data = json.loads(read_text(ROOT / ".claude-plugin" / "marketplace.json"))
        self.assertIn("description", data["metadata"])
        skills = data["plugins"][0]["skills"]
        self.assertEqual(len(skills), 7)
        for entry in skills:
            rel = entry.removeprefix("./")
            self.assertTrue((ROOT / rel / "SKILL.md").is_file(), entry)
        listed = {Path(p).name for p in skills}
        self.assertEqual(listed, EXPECTED_SKILLS)


class TestPortability(unittest.TestCase):
    def test_no_personal_paths_anywhere(self):
        allowed_suffix = {".py", ".ps1", ".md", ".html", ".json", ".yml", ".yaml", ".txt"}
        for path in sorted(ROOT.rglob("*")):
            if not path.is_file() or ".git" in path.parts or path.suffix.lower() not in allowed_suffix:
                continue
            if path.resolve() == Path(__file__).resolve():
                continue  # this file necessarily contains the patterns it scans for
            text = path.read_text(encoding="utf-8-sig", errors="ignore")
            for pattern in LEAK_PATTERNS:
                with self.subTest(file=str(path.relative_to(ROOT)), pattern=pattern.pattern):
                    self.assertIsNone(pattern.search(text), "personal/machine-specific path leaked")

    def test_all_python_files_parse(self):
        py_files = [p for p in ROOT.rglob("*.py") if ".git" not in p.parts]
        self.assertGreater(len(py_files), 20)
        for path in py_files:
            with self.subTest(file=str(path.relative_to(ROOT))):
                source = read_text(path)
                ast.parse(source, filename=str(path))

    def test_powershell_utf8_bom_and_explicit_root(self):
        ps1_files = [p for p in (ROOT / "skills").rglob("*.ps1")]
        self.assertGreaterEqual(len(ps1_files), 8)
        for path in ps1_files:
            with self.subTest(file=str(path.relative_to(ROOT))):
                self.assertTrue(path.read_bytes().startswith(b"\xef\xbb\xbf"),
                                "Chinese PowerShell script must be UTF-8 with BOM")
        for rel in ("skills/media-library-catalog/scripts/scan_catalog.ps1",
                    "skills/video-library-hygiene/scripts/ps/scan_catalog.ps1"):
            text = read_text(ROOT / rel)
            self.assertIn("[Parameter(Mandatory=$true)][string]$Root", text)
            self.assertNotRegex(text, r"\$Root\s*=\s*['\"]")

    def test_hygiene_scripts_use_env_helpers(self):
        scripts = ROOT / "skills" / "video-library-hygiene" / "scripts"
        env_mod = scripts / "_env.py"
        self.assertTrue(env_mod.is_file())
        src = read_text(env_mod)
        for token in ("VIDEO_LIBRARY_ROOT", "FFMPEG_PATH", "MKVMERGE_PATH", "find_tool", "env_dir"):
            self.assertIn(token, src)
        # Every script that needs external tools should import the helper.
        tool_users = [
            "clean_ads.py", "clean_ads_v5.py", "probe_all_v5.py", "verify_play.py",
            "scan_subtitles_mkv_v5.py", "grab_4k60.py", "enumerate_v5.py",
        ]
        for name in tool_users:
            text = read_text(scripts / name)
            self.assertIn("from _env import", text, name)

    def test_env_helper_behaviour(self):
        spec = importlib.util.spec_from_file_location(
            "vls_env_under_test",
            ROOT / "skills" / "video-library-hygiene" / "scripts" / "_env.py",
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        key = "VIDEO_LIBRARY_ROOT"
        old = os.environ.get(key)
        try:
            os.environ.pop(key, None)
            with self.assertRaises(SystemExit) as ctx:
                mod.env_dir(key)
            self.assertIn(key, str(ctx.exception))
            self.assertIsNone(mod.env_dir(key, required=False))

            with tempfile.TemporaryDirectory() as td:
                os.environ[key] = td
                self.assertEqual(mod.env_dir(key), os.path.abspath(td).rstrip("\\/"))
                self.assertTrue(mod.long_path(td))

            os.environ[key] = os.path.join(tempfile.gettempdir(), "vls_missing_dir_xyz")
            with self.assertRaises(SystemExit):
                mod.env_dir(key)
        finally:
            if old is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = old

        old_ff = os.environ.get("FFMPEG_PATH")
        try:
            os.environ["FFMPEG_PATH"] = sys.executable
            self.assertEqual(mod.find_tool("ffmpeg"), os.path.abspath(sys.executable))
        finally:
            if old_ff is None:
                os.environ.pop("FFMPEG_PATH", None)
            else:
                os.environ["FFMPEG_PATH"] = old_ff

        with self.assertRaises(SystemExit) as ctx:
            mod.tool("definitely_missing_vls_tool")
        self.assertIn("_PATH", str(ctx.exception))


class TestDocsAndMetadata(unittest.TestCase):
    def test_required_project_files(self):
        required = [
            "LICENSE", "README.md", "README.zh-CN.md",
            "CONTRIBUTING.md", "CODE_OF_CONDUCT.md", "SECURITY.md",
            ".github/workflows/ci.yml", ".github/pull_request_template.md",
            ".github/ISSUE_TEMPLATE/bug_report.yml",
            ".github/ISSUE_TEMPLATE/feature_request.yml",
            "docs/index.html", "docs/assets/skills-overview.png",
        ]
        for rel in required:
            with self.subTest(file=rel):
                self.assertTrue((ROOT / rel).is_file(), rel)

    def test_readme_visual_badges_links_and_docs(self):
        for rel in ("README.md", "README.zh-CN.md"):
            text = read_text(ROOT / rel)
            with self.subTest(file=rel):
                self.assertIn("docs/assets/skills-overview.png", text)
                self.assertIn("actions/workflows/ci.yml", text)
                self.assertIn("LICENSE", text)
                self.assertNotRegex(text, r"\b(?:v)?\d+\.\d+\.\d+(?:\.\d+)?\b")
                self.assertIn("https://zhoumengyang17.github.io/video-library-skills/", text)
                self.assertIn("CONTRIBUTING.md", text)
                self.assertIn("SECURITY.md", text)

    def test_docs_page_is_self_contained(self):
        html = read_text(ROOT / "docs" / "index.html")
        self.assertIn("<title>", html)
        self.assertIn("assets/skills-overview.png", html)
        self.assertNotRegex(html, r"\b(?:v)?\d+\.\d+\.\d+(?:\.\d+)?\b")
        self.assertNotRegex(html, r"<script[^>]+src=")
        self.assertNotRegex(html, r"<link[^>]+href=[\"']https?://")
        self.assertNotRegex(html, r"<img[^>]+src=[\"']https?://")
        self.assertIsNone(re.search(r"(api[_-]?key|sk-[A-Za-z0-9]{16,}|Bearer\s+[A-Za-z0-9._-]{20,})", html))
        self.assertTrue((ROOT / "docs" / "assets" / "skills-overview.png").is_file())

    def test_overview_png_dimensions(self):
        data = (ROOT / "docs" / "assets" / "skills-overview.png").read_bytes()
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        width, height = struct.unpack(">II", data[16:24])
        self.assertEqual((width, height), (1600, 900))
        self.assertGreater(len(data), 20_000)


class TestReconciliationExample(unittest.TestCase):
    def test_example_runs_and_rejects_bad_inventory(self):
        script = (ROOT / "skills" / "collection-reconciliation" / "scripts" / "reconcile.py")
        ex = ROOT / "examples" / "reconciliation"
        with tempfile.TemporaryDirectory() as td:
            report = Path(td) / "nested" / "report.json"
            text = Path(td) / "report.txt"
            proc = subprocess.run(
                [sys.executable, str(script),
                 "--baseline", str(ex / "local.json"),
                 "--candidate", str(ex / "share.json"),
                 "--report-out", str(report),
                 "--text-out", str(text)],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=SUBPROCESS_ENV, timeout=60,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(data["missing_count"], 1)
            self.assertEqual(data["covered_count"], 1)
            self.assertEqual(data["local_only_count"], 1)
            self.assertEqual(data["missing"][0]["key"], "interstellar|2014")

            bad = Path(td) / "bad.json"
            bad.write_text('{"not": "an inventory"}', encoding="utf-8")
            bad_proc = subprocess.run(
                [sys.executable, str(script),
                 "--baseline", str(bad),
                 "--candidate", str(ex / "share.json"),
                 "--report-out", str(Path(td) / "r.json"),
                 "--text-out", str(Path(td) / "r.txt")],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=SUBPROCESS_ENV, timeout=60,
            )
            self.assertEqual(bad_proc.returncode, 2)
            self.assertNotIn("Traceback", bad_proc.stderr)
            self.assertIn("必须是影片条目数组", bad_proc.stderr)


if __name__ == "__main__":
    unittest.main()