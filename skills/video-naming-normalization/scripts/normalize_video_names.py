#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
视频/字幕文件与文件夹命名规范化。

用法:
  python normalize_video_names.py <目标目录>                 # dry-run，仅预览文件
  python normalize_video_names.py <目标目录> -Apply          # 执行文件改名
  python normalize_video_names.py <目标目录> -Apply -IncludeFolders   # 同时改文件夹

规范成 中文名.English.Name.年份；只改名字，不动内容。
token 级有序扫描找技术切点，保留续集编号与字幕语言变体。
"""
import os, re, sys, json, argparse
from collections import defaultdict

VIDEO_EXT = {".mkv",".mp4",".avi",".mov",".wmv",".flv",".ts",".m4v",
             ".mpg",".mpeg",".rmvb",".rm",".webm",".m2ts",".iso",".vob"}
SUB_EXT = {".srt",".ass",".ssa",".vtt",".sub",".sup",".idx"}
SKIP_EXT = {".jpg",".jpeg",".png",".gif",".bmp",".nfo"}

RES = r"480p|720p|1080p|2160p|4k|uhd|8k|2160p4k"
BIT = r"8-?bit|10-?bit|12-?bit"
SRC = r"blurayremux|bluray|bdremux|bdrip|dvdrip|hdtv|hdrip|web-?dl|webdl|webrip|web|itunes|amzn|hmax|remux"
CODEC = r"x264|x265|h264|h265|hevc|avc|v1|v2"
AUDIO = r"dts-?hd|dts|truehd|true-?hd|atmos|eac3|e-?ac3|ac3|ddp?5|dd2|aac|flac|lpcm|5\.1|7\.1"
MULTI = r"n\.audio|naudio|multi"
GROUP = r"mnhd-frds|rarbg|x264-abm|abm|cmct|btdx8|yify|chs-eng|eng-bt4k|repack?|proper|fl|short|extras|3d|half-sbs|完整版|合集"
STRONG = re.compile(r"^(%s|%s|%s|%s|%s|%s)$" % (RES, BIT, SRC, CODEC, AUDIO, MULTI), re.I)
TECH = re.compile(r"^(%s|%s|%s|%s|%s|%s|%s)$" % (RES, BIT, SRC, CODEC, AUDIO, MULTI, GROUP), re.I)
GROUP_RE = re.compile(r"^(%s)$" % GROUP, re.I)
LANG_RE = re.compile(r"^(chs|cht|eng|english|gb|big5|zh-cn|zh-tw)$", re.I)
YEAR_RE = re.compile(r"^(19\d{2}|20[0-3]\d)$")

def long_path(p):
    if os.name == "nt" and not p.startswith("\\\\?\\"):
        return "\\\\?\\" + os.path.normpath(p)
    return p

def new_name(old_name, is_sub):
    stem, ext = os.path.splitext(old_name)
    tokens = stem.split(".")
    # 坑3：合并 DD5 + 1 / 1(1)
    merged = []; i = 0
    while i < len(tokens):
        if re.match(r"^ddp?5$", tokens[i], re.I) and i + 1 < len(tokens) \
                and re.match(r"^1(\(1\))?$", tokens[i + 1]):
            merged.append(tokens[i] + ".1"); i += 2
        else:
            merged.append(tokens[i]); i += 1
    tokens = merged
    cut_pattern = STRONG if is_sub else TECH
    cut = -1
    for i, t in enumerate(tokens):
        if cut_pattern.match(t):
            cut = i; break
    end = cut if cut >= 0 else len(tokens)
    head = []; variant = ""; lang_idx = -1
    for i in range(end):
        t = tokens[i]
        if YEAR_RE.match(t):
            head.append(t); continue
        if is_sub and LANG_RE.match(t):
            if lang_idx < 0: lang_idx = i; variant = t
            continue
        if is_sub and GROUP_RE.match(t):
            continue
        head.append(t)  # 坑1：其余裸数字（续集编号）保留
    # 语言变体后紧跟发布组，作为变体后缀
    if is_sub and lang_idx >= 0 and lang_idx + 1 < len(tokens) and GROUP_RE.match(tokens[lang_idx + 1]):
        variant += "." + tokens[lang_idx + 1]
    # 坑2：语言变体在技术段之后
    if is_sub and not variant and cut >= 0:
        for i in range(cut + 1, len(tokens)):
            if LANG_RE.match(tokens[i]):
                variant = tokens[i]
                if i + 1 < len(tokens) and GROUP_RE.match(tokens[i + 1]):
                    variant += "." + tokens[i + 1]
                break
    result = ".".join(head)
    if variant: result += "." + variant
    return (result + ext) if result else None

def collect_files(root):
    files = []
    for dp, dns, fns in os.walk(root):
        for f in fns:
            ext = os.path.splitext(f)[1].lower()
            if ext in SKIP_EXT: continue
            if ext in VIDEO_EXT or ext in SUB_EXT:
                files.append(os.path.join(dp, f))
    return files

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target"); ap.add_argument("-Apply", action="store_true")
    ap.add_argument("-IncludeFolders", action="store_true")
    ap.add_argument("--json", dest="json_out")
    a = ap.parse_args()
    root = long_path(a.target)

    plan = []
    for full in collect_files(root):
        is_sub = os.path.splitext(full)[1].lower() in SUB_EXT
        nn = new_name(os.path.basename(full), is_sub)
        if nn is None:
            plan.append({"old": full, "new": None, "status": "EMPTY"}); continue
        newp = os.path.join(os.path.dirname(full), nn)
        if newp == full:
            plan.append({"old": full, "new": newp, "status": "SAME"})
        elif os.path.exists(newp):
            plan.append({"old": full, "new": newp, "status": "TARGET_EXISTS"})
        else:
            plan.append({"old": full, "new": newp, "status": "PENDING"})

    # DUP_TARGET：多个源映射到同一新名
    tgt = defaultdict(set)
    for r in plan:
        if r["status"] == "PENDING": tgt[r["new"]].add(r["old"])
    for r in plan:
        if r["status"] == "PENDING" and len(tgt[r["new"]]) > 1:
            r["status"] = "DUP_TARGET"
        elif r["status"] == "PENDING" and not os.path.exists(r["old"]):
            r["status"] = "OLD_MISSING"
        elif r["status"] == "PENDING":
            r["status"] = "OK"

    renamed_dirs = []
    if a.Apply:
        for r in plan:
            if r["status"] == "OK":
                os.rename(r["old"], r["new"])
                r["status"] = "RENAMED" if os.path.exists(r["new"]) else "FAIL"
        if a.IncludeFolders:
            dirs = [long_path(os.path.join(dp, d)) for dp, dn, _ in os.walk(root) for d in dn]
            for dpath in sorted(dirs, key=len, reverse=True):
                try:
                    has_vid = any(os.path.splitext(x)[1].lower() in VIDEO_EXT
                                  for x in os.listdir(dpath) if os.path.isfile(os.path.join(dpath, x)))
                except OSError:
                    continue
                if not has_vid: continue
                nn = new_name(os.path.basename(dpath) + ".mkv", False)
                if not nn: continue
                nn = re.sub(r"\.mkv$", "", nn)
                if nn and nn != os.path.basename(dpath):
                    np = os.path.join(os.path.dirname(dpath), nn)
                    if not os.path.exists(np):
                        os.rename(dpath, np); renamed_dirs.append(
                            (os.path.basename(dpath), nn))

    lines = ["命名规范化（%s）模式: %s" % (a.target, "APPLY" if a.Apply else "DRY-RUN"), ""]
    for r in plan:
        if r["status"] != "SAME":
            lines.append("[%s] %s -> %s" % (r["status"],
                os.path.basename(r["old"]), os.path.basename(r["new"]) if r["new"] else None))
    for old, new in renamed_dirs:
        lines.append("[文件夹] %s -> %s" % (old, new))
    summary = defaultdict(int)
    for r in plan: summary[r["status"]] += 1
    lines.append(""); lines.append("汇总: " + json.dumps(dict(summary), ensure_ascii=False))
    if a.json_out:
        json.dump(plan, open(a.json_out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n".join(lines))

if __name__ == "__main__":
    main()
