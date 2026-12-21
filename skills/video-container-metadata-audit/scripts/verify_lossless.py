#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""无损清理对账：原文件 vs 成品，证明视频/音频零损伤、字幕只少广告事件。

用法:
    python3 verify_lossless.py <原始文件> <成品文件> [--packets] [--no-events]

对账项:
  1. 时长差（容差 0.1s）、容器格式、各类流数量；
  2. 流按"指纹匹配"对齐（不再 zip 位置硬对齐，删除中间轨后也能正确配对）：
     视频/音频 codec、分辨率、声道、采样率、语言、标题、disposition 旗标；
  3. --packets：ffprobe -count_packets 逐流包数对齐（最强证据，大文件较慢）；
  4. 文本字幕轨事件数对比 + 成品广告残留（默认开启，--no-events 跳过；
     事件对账依赖 mkvextract，仅支持 MKV，非 MKV 自动跳过并声明）；
  5. 字节体积对照（小幅变化不等于丢流，包数对齐才是硬证据）。

退出码：存在硬性不一致时为 1，全部通过为 0。
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _toolbox import (  # noqa: E402
    tools, run, json_cmd, safe_name, long_path,
    is_subtitle_ad, DISPOSITION_FLAGS,
)

TOOL = tools(["ffprobe", "mkvmerge", "mkvextract"])
FFP, MM, MX = TOOL["ffprobe"], TOOL["mkvmerge"], TOOL["mkvextract"]


def probe(path, packets=False):
    args = [FFP, "-v", "quiet", "-print_format", "json"]
    if packets:
        args.append("-count_packets")
    args += ["-show_format", "-show_streams", long_path(path)]
    return json_cmd(args, timeout=1800)


def stream_sig(s):
    tags = s.get("tags", {}) or {}
    disp = s.get("disposition", {}) or {}
    return (
        s.get("codec_type"), s.get("codec_name"),
        s.get("width"), s.get("height"), s.get("channels"),
        s.get("sample_rate"), tags.get("language"), tags.get("title"),
        tuple((k, bool(disp.get(k))) for k in DISPOSITION_FLAGS),
    )


def align_by_signature(a, b):
    """两轮匹配：先同位置同指纹，再为剩余项在全局找同指纹。
    返回 (pairs, only_a, only_b)。"""
    pairs, used_b = [], set()
    for i, x in enumerate(a):
        if i < len(b) and stream_sig(x) == stream_sig(b[i]):
            pairs.append((i, i))
            used_b.add(i)
    for i, x in enumerate(a):
        if any(pa == i for pa, _ in pairs):
            continue
        for j, y in enumerate(b):
            if j not in used_b and stream_sig(x) == stream_sig(y):
                pairs.append((i, j))
                used_b.add(j)
                break
    only_a = [i for i in range(len(a)) if not any(pa == i for pa, _ in pairs)]
    only_b = [j for j in range(len(b)) if j not in used_b]
    return sorted(pairs, key=lambda p: p[0]), only_a, only_b


def mm_tracks(path):
    return json_cmd([MM, "-J", long_path(path)]).get("tracks", [])


def codec_ext(t):
    cid = t.get("properties", {}).get("codec_id", "")
    if cid in ("S_TEXT/SSA", "S_TEXT/ASS"):
        return "ass"
    if cid == "S_TEXT/UTF8":
        return "srt"
    return None


def count_events_and_ads(path, ext):
    raw = open(path, encoding="utf-8-sig", errors="replace").read()
    ev = ads = 0
    import re
    if ext == "ass":
        for ln in raw.splitlines():
            m = re.match(r"^Dialogue:\s?(.*)$", ln)
            if m:
                parts = m.group(1).split(",", 9)
                if len(parts) == 10:
                    ev += 1
                    if is_subtitle_ad(parts[9]):
                        ads += 1
    else:
        for b in re.split(r"\r?\n\r?\n", raw.strip()):
            bl = b.split("\n")
            if len(bl) >= 2 and "-->" in bl[1]:
                ev += 1
                if len(bl) >= 3 and is_subtitle_ad("\n".join(bl[2:])):
                    ads += 1
    return ev, ads


def main():
    args = sys.argv[1:]
    packets = "--packets" in args
    no_events = "--no-events" in args
    positional = [a for a in args if not a.startswith("--")]
    if len(positional) != 2:
        print("用法: verify_lossless.py <原始> <成品> [--packets] [--no-events]")
        sys.exit(2)
    orig, clean = positional
    fatal = []

    po, pc = probe(orig, packets), probe(clean, packets)
    fo, fc = po["format"], pc["format"]
    dur_o = float(fo.get("duration", 0) or 0)
    dur_c = float(fc.get("duration", 0) or 0)
    print("时长  原 %.3fs  新 %.3fs  差 %.3fs"
          % (dur_o, dur_c, abs(dur_o - dur_c)))
    if abs(dur_o - dur_c) > 0.1:
        fatal.append("时长差 >0.1s")
    print("容器  原 %s  新 %s" % (fo.get("format_name"), fc.get("format_name")))

    so, sc = po["streams"], pc["streams"]
    for ctype in ("video", "audio", "subtitle"):
        a = [s for s in so if s.get("codec_type") == ctype
             and not (s.get("disposition") or {}).get("attached_pic")]
        b = [s for s in sc if s.get("codec_type") == ctype
             and not (s.get("disposition") or {}).get("attached_pic")]
        pairs, only_a, only_b = align_by_signature(a, b)
        print("%-8s流 原%d 新%d（配对 %d）" % (ctype.upper(), len(a), len(b), len(pairs)))
        for i, j in pairs:
            print("  [OK] 原位置%d -> 新位置%d %s" % (i, j, stream_sig(a[i])[1]))
        if ctype in ("video", "audio"):
            if only_a or only_b:
                fatal.append("%s 流数量/指纹不一致：原独有 %d 条，新独有 %d 条"
                             % (ctype, len(only_a), len(only_b)))
        else:
            # 字幕：原独有=被删除轨（预期内需列出），新独有=异常新增，需 fatal
            for i in only_a:
                print("  [删除轨] 原位置%d %s" % (i, stream_sig(a[i])[1]))
            for j in only_b:
                fatal.append("成品出现原文件没有的字幕轨: 新位置%d" % j)

    if packets:
        print("\n-- 包数对齐（按 codec_type/codec_name 汇总）--")
        def grp(streams):
            d = {}
            for s in streams:
                k = "%s/%s" % (s.get("codec_type"), s.get("codec_name"))
                d[k] = d.get(k, 0) + int(s.get("nb_read_packets") or 0)
            return d
        go, gc = grp(so), grp(sc)
        for k in sorted(set(go) | set(gc)):
            ok = go.get(k) == gc.get(k)
            print("  %-28s %s -> %s %s"
                  % (k, go.get(k), gc.get(k), "" if ok else " <<<包数不同"))
            if not ok and k.split("/")[0] in ("video", "audio"):
                fatal.append("包数不一致: %s" % k)

    if not no_events:
        if os.path.splitext(orig)[1].lower() != ".mkv":
            print("\n-- 字幕事件对账跳过：mkvextract 仅支持 MKV，当前为 %s --"
                  % os.path.splitext(orig)[1])
        else:
            print("\n-- 文本字幕事件数 / 广告残留 --")
            td = tempfile.mkdtemp(prefix="vchk_")
            totals = {"原": [0, 0], "新": [0, 0]}
            for label, path in (("原", orig), ("新", clean)):
                for t in mm_tracks(path):
                    ext = codec_ext(t)
                    if not ext:
                        continue
                    outp = os.path.join(td, "%s_%d.%s"
                                        % (safe_name(path), t["id"], ext))
                    rc, _, err = run([MX, long_path(path), "tracks",
                                      "%d:%s" % (t["id"], outp)], timeout=3600)
                    if rc != 0:
                        fatal.append("mkvextract 失败: %s" % err[-200:])
                        continue
                    ev, ads = count_events_and_ads(outp, ext)
                    totals[label][0] += ev
                    totals[label][1] += ads
                    tag = "  <<<广告残留" if ads else ""
                    print("  [%s] 轨%d %s %s 事件=%d 广告=%d%s"
                          % (label, t["id"],
                             t.get("properties", {}).get("language"),
                             ext, ev, ads, tag))
                    if label == "新" and ads:
                        fatal.append("成品轨%d 残留广告 %d 条" % (t["id"], ads))
            ev_o, ads_o = totals["原"]
            ev_n, ads_n = totals["新"]
            expected = ev_o - ads_o + ads_n
            print("  事件数对账: 原%d(广告%d) -> 新%d(广告%d)，期望 %d"
                  % (ev_o, ads_o, ev_n, ads_n, expected))
            if ev_n != expected:
                fatal.append("字幕事件数对账不符: 新%d != 期望%d" % (ev_n, expected))

    size_o = os.path.getsize(long_path(orig))
    size_c = os.path.getsize(long_path(clean))
    print("\n体积  原 %.2f GB（十进制）  新 %.2f GB  差 %.2f GB"
          % (size_o / 1e9, size_c / 1e9, (size_c - size_o) / 1e9))

    print("\n" + ("=" * 48))
    if fatal:
        print("结果：未通过")
        for f in fatal:
            print("  ! " + f)
        sys.exit(1)
    print("结果：全部对账通过 —— 音视频流指纹一致，成品无广告残留。")


if __name__ == "__main__":
    main()
