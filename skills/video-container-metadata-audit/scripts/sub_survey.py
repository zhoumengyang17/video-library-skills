#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""字幕轨普查：基于 probe_results.jsonl 把每条字幕轨分为
text（可抽取文本：subrip/ass/ssa/mov_text/webvtt）、
pgs（蓝光位图字幕 hdmv_pgs_subtitle，需 OCR，本技能默认不扫）、other。

用法:
    python3 sub_survey.py [工作目录]

读取:
    <工作目录>/probe_results.jsonl
输出:
    <工作目录>/sub_survey.json
      {文件路径: [{idx, lang, codec, kind, title, container}]}
    container 取自文件扩展名；mov_text/webvtt 虽归 text，但其抽取路径与
    MKV 内 S_TEXT 轨不同（见 sub_text_audit.py）。
"""
import collections
import json
import os
import sys

# ffprobe codec_name -> 文本字幕；hdmv_pgs_subtitle 归 pgs；其余归 other
TEXT_CODECS = {"subrip", "ass", "ssa", "mov_text", "webvtt"}
PGS_CODECS = {"hdmv_pgs_subtitle"}


def classify(codec_name):
    cn = (codec_name or "").lower()
    if cn in TEXT_CODECS:
        return "text"
    if cn in PGS_CODECS:
        return "pgs"
    return "other"


def main():
    workdir = sys.argv[1] if len(sys.argv) > 1 else "."
    in_file = os.path.join(workdir, "probe_results.jsonl")
    out_file = os.path.join(workdir, "sub_survey.json")

    codec_counter = collections.Counter()
    per_file = {}
    files_text, files_pgs = set(), set()

    for line in open(in_file, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        if "error" in r:
            continue
        container = os.path.splitext(r["path"])[1].lower().lstrip(".")
        subs = [s for s in r.get("streams", []) if s.get("codec_type") == "subtitle"]
        lst = []
        for s in subs:
            cn = s.get("codec_name") or "?"
            kind = classify(cn)
            codec_counter[cn] += 1
            if kind == "text":
                files_text.add(r["path"])
            elif kind == "pgs":
                files_pgs.add(r["path"])
            lst.append({"idx": s.get("index"), "lang": s.get("language"),
                        "codec": cn, "kind": kind, "title": s.get("title"),
                        "container": container})
        if lst:
            per_file[r["path"]] = lst

    json.dump(per_file, open(out_file, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    print("字幕轨 codec 分布:")
    for k, v in codec_counter.most_common():
        print("  %-22s %d" % (k, v))
    text_tracks = sum(v for k, v in codec_counter.items() if k.lower() in TEXT_CODECS)
    pgs_tracks = codec_counter.get("hdmv_pgs_subtitle", 0)
    print("\n文本字幕轨: %d   PGS 位图轨: %d   其他: %d"
          % (text_tracks, pgs_tracks,
             sum(codec_counter.values()) - text_tracks - pgs_tracks))
    print("含文本字幕的文件: %d   含 PGS 位图字幕的文件: %d"
          % (len(files_text), len(files_pgs)))
    print("已写入: %s" % out_file)
    print("下一步: python3 sub_text_audit.py %s（PGS 如需审计需另行 OCR）" % workdir)


if __name__ == "__main__":
    main()
