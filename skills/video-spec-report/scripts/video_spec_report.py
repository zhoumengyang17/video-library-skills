#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
读取视频规格并生成结构化 txt 报告。

用法:
  python video_spec_report.py <文件或目录> [--mkvmerge "路径\\mkvmerge.exe"]
                       [--out 报告.txt] [--json 探测.json]

用 mkvmerge -J 探测（默认自动在 PATH 与常见目录查找），逐个视频输出：
分维度表 + 音轨/字幕明细 + 内嵌字体 + 客观特点归纳，写入 txt。
"""
import os, sys, json, argparse, subprocess, datetime

VIDEO_EXT = {".mkv",".mp4",".avi",".mov",".m2ts",".ts",".wmv",".webm",
             ".m4v",".mpg",".mpeg",".rmvb",".vob",".flv"}

def long_path(p):
    if os.name == "nt" and not p.startswith("\\\\?\\"):
        return "\\\\?\\" + os.path.normpath(p)
    return p

def find_mkvmerge(given):
    cands = [given] if given else []
    cands += ["mkvmerge", r"C:\Program Files\MKVToolNix\mkvmerge.exe",
              r"C:\Program Files (x86)\MKVToolNix\mkvmerge.exe"]
    for c in cands:
        if c and os.path.exists(c):
            return c
    return cands[-1] if cands else "mkvmerge"

def hms(sec):
    return "%d:%02d:%06.3f" % (int(sec//3600), int((sec % 3600)//60), sec % 60)

def hdr_desc(v):
    ct = v.get("color_transfer_characteristics"); cp = v.get("color_primaries")
    parts = []
    if cp == 9: parts.append("BT.2020 广色域")
    if ct == 16: parts.append("PQ（HDR10/杜比视界）")
    if v.get("dovi"): parts.append("含杜比视界 RPU")
    return " + ".join(parts) if parts else "—（SDR/无标记）"

def codec_short(c):
    return {"SubStationAlpha": "ASS 文本", "HDMV PGS": "PGS 图形",
            "SRT": "SRT 文本", "VobSub": "VobSub 图形"}.get(c, c)

def probe(path, mkv):
    r = subprocess.run([mkv, "-J", path], capture_output=True, timeout=120)
    j = json.loads(r.stdout.decode("utf-8", "replace"))
    j["_size"] = os.path.getsize(path)
    return j

def render_one(j, idx):
    vtrack = next(t for t in j["tracks"] if t["type"] == "video")
    v = vtrack["properties"]
    auds = [t for t in j["tracks"] if t["type"] == "audio"]
    subs = [t for t in j["tracks"] if t["type"] == "subtitles"]
    fonts = [a["file_name"] for a in j.get("attachments", [])]
    dur = j["container"]["properties"]["duration"] / 1e9
    bps = v.get("tag_bps")
    if not bps and v.get("tag_number_of_bytes"):
        bps = v["tag_number_of_bytes"] * 8 / dur
    mbps = (int(bps) / 1e6) if bps else None
    n_ass = sum(1 for t in subs if t.get("codec") == "SubStationAlpha")
    n_pgs = sum(1 for t in subs if t.get("codec") == "HDMV PGS")
    chap = j["chapters"][0]["num_entries"] if j.get("chapters") else 0
    L = ["=" * 60, "%d、%s" % (idx, os.path.basename(j.get("_file", ""))), "=" * 60,
         "维度            规格", "------------    ----------------------------",
         "文件大小        %.3f GB" % (j["_size"] / 1024**3),
         "时长            %s" % hms(dur),
         "视频编码        %s" % vtrack.get("codec"),
         "视频分辨率      %s" % v.get("pixel_dimensions", v.get("display_dimensions")),
         "视频码率        %s" % ("%.2f Mbps" % mbps if mbps else "无 BPS 标签"),
         "帧数            %s" % format(int(v.get("tag_number_of_frames", 0)), ","),
         "HDR/色彩        %s" % hdr_desc(v),
         "音轨            %d 条" % len(auds),
         "字幕            %d 条（%d ASS + %d PGS）" % (len(subs), n_ass, n_pgs),
         "附件            %d 个（字体 %d）" % (len(fonts), len(fonts)),
         "章节            %d" % chap, "", "音轨明细："]
    for t in auds:
        p = t["properties"]; nm = p.get("track_name") or ""
        L.append("  · [%s] %s %s声道 「%s」" % (
            p.get("language", "und"), t.get("codec"),
            p.get("audio_channels", "?"), nm))
    L.append("字幕明细：")
    for t in subs:
        p = t["properties"]; nm = p.get("track_name") or ""
        tail = (" 「%s」" % nm) if nm else ""
        L.append("  · [%s] %s%s" % (p.get("language", "und"),
                                    codec_short(t.get("codec")), tail))
    if fonts: L.append("内嵌字体：" + "、".join(fonts))
    L.append("")
    L += summarize(vtrack, v, mbps, auds, subs, chap, dur)
    return L

def summarize(vtrack, v, mbps, auds, subs, chap, dur):
    langs = sorted({t["properties"].get("language", "und") for t in auds})
    out = ["特点归纳：",
           "  · 视频：%s，%s，%s，%s" % (
               vtrack.get("codec"), v.get("pixel_dimensions"),
               ("%.2f Mbps" % mbps) if mbps else "码率无标签", hdr_desc(v)),
           "  · 音轨 %d 条，语言：%s" % (len(auds), "/".join(langs)),
           "  · 字幕 %d 条，类型：%s" % (
               len(subs), "/".join(sorted({codec_short(t.get("codec")) for t in subs}))),
           "  · 章节 %d 个，时长 %s" % (chap, hms(dur)), ""]
    return out

def collect(target):
    if os.path.isfile(target): return [target]
    out = []
    for dp, dns, fns in os.walk(long_path(target)):
        for f in fns:
            if os.path.splitext(f)[1].lower() in VIDEO_EXT:
                out.append(os.path.join(dp, f))
    return sorted(out)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target"); ap.add_argument("--mkvmerge")
    ap.add_argument("--out"); ap.add_argument("--json", dest="json_out")
    a = ap.parse_args()
    mkv = find_mkvmerge(a.mkvmerge)
    paths = collect(long_path(a.target))
    if not paths:
        print("未找到视频文件"); sys.exit(1)

    records = []
    for p in paths:
        j = probe(p, mkv); j["_file"] = p.replace("\\\\?\\", ""); records.append(j)

    lines = ["=" * 60, "视频规格报告", "目标：%s" % a.target,
             "视频数量：%d" % len(records), "=" * 60, ""]
    for i, j in enumerate(records, 1):
        lines += render_one(j, i)
    lines += ["-" * 60, "探测工具：mkvmerge -J（MKVToolNix）",
              "报告生成日期：%s" % datetime.date.today().isoformat(), "=" * 60]
    text = "\n".join(lines)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(text)
    if a.json_out:
        json.dump(records, open(a.json_out, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    print(text)

if __name__ == "__main__":
    main()
