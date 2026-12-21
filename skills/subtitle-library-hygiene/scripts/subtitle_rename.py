#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
字幕规范命名（与正片同名 + 语言变体）。

用法:
  python subtitle_rename.py <目标目录>            # dry-run，仅预览
  python subtitle_rename.py <目标目录> -Apply     # 执行改名

规则: 新名 = 正片主名.语言变体.扩展名；先做冲突检测，再执行。
不删除任何文件，只改字幕文件名；无匹配正片的孤儿字幕跳过并报告。
"""
import os, re, sys, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import subtitle_scan as ss

VIDEO_EXT = ss.VIDEO_EXT; SUB_EXT = ss.SUB_EXT
VARIANT = {"简中": "简中", "繁中": "繁中", "英文": "英文",
           "简+英双语": "简英", "繁+英双语": "繁英"}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target"); ap.add_argument("-Apply", action="store_true")
    a = ap.parse_args()
    root = ss.long_path(a.target)

    videos, subs = [], []
    for dp, dns, fns in os.walk(root):
        for f in fns:
            ext = os.path.splitext(f)[1].lower(); full = os.path.join(dp, f)
            if ext in VIDEO_EXT: videos.append(full)
            elif ext in SUB_EXT: subs.append(full)

    plans = []
    for sp in subs:
        raw = open(sp, "rb").read()
        enc, _ = ss.detect_encoding(raw)
        txt = raw.decode(enc, "replace") if enc else ""
        lang = ss.detect_language(txt)
        stem = os.path.splitext(os.path.basename(sp))[0]
        ext = os.path.splitext(sp)[1].lower()
        matched = None
        for v in videos:
            vname = os.path.splitext(os.path.basename(v))[0]
            if os.path.dirname(v) == os.path.dirname(sp) and (
                    stem == vname or stem.startswith(vname) or vname.startswith(stem)):
                matched = v; break
        if not matched:
            plans.append({"old": sp, "new": None, "status": "UNMATCHED", "lang": lang}); continue
        vstem = os.path.splitext(os.path.basename(matched))[0]
        variant = VARIANT.get(lang)
        if not variant:
            plans.append({"old": sp, "new": None, "status": "UNKNOWN_LANG", "lang": lang}); continue
        newname = "%s.%s%s" % (vstem, variant, ext)
        plans.append({"old": sp, "new": os.path.join(os.path.dirname(sp), newname),
                      "status": "PENDING", "lang": lang})

    # 冲突检测
    newcount = {}
    for p in plans:
        if p["new"]:
            newcount[p["new"]] = newcount.get(p["new"], 0) + 1
    for p in plans:
        if p["status"] != "PENDING":
            continue
        if p["new"] == p["old"]:
            p["status"] = "SAME"
        elif not os.path.exists(p["old"]):
            p["status"] = "OLD_MISSING"
        elif newcount[p["new"]] > 1:
            p["status"] = "DUP_TARGET"
        elif os.path.exists(p["new"]):
            p["status"] = "TARGET_EXISTS"
        else:
            p["status"] = "OK"

    if a.Apply:
        for p in plans:
            if p["status"] == "OK":
                os.rename(p["old"], p["new"])
                p["status"] = "APPLIED" if os.path.exists(p["new"]) else "APPLY_FAILED"

    lines = ["字幕规范命名（%s）模式: %s" % (a.target, "APPLY" if a.Apply else "DRY-RUN"), ""]
    for p in plans:
        lines.append("[%s] %s" % (p["status"], p["old"].replace("\\\\?\\", "")))
        if p["new"]:
            lines.append("    -> " + os.path.basename(p["new"]))
    summary = {}
    for p in plans:
        summary[p["status"]] = summary.get(p["status"], 0) + 1
    lines.append(""); lines.append("汇总: " + json.dumps(summary, ensure_ascii=False))
    print("\n".join(lines))

if __name__ == "__main__":
    main()
