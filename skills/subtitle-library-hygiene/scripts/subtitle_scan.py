#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
字幕库扫描与健康检查。

用法:
  python subtitle_scan.py <目标目录> [--mkvmerge "路径\\mkvmerge.exe"] [--json out.json]

枚举目标目录下的视频与字幕，逐个检查字幕编码、格式、时间轴、语言，
并判断字幕与正片的归属（同目录 + 文件名匹配）。输出人类可读报告，
可选同时写 JSON。
"""
import os, re, sys, json, argparse, subprocess

VIDEO_EXT = {".mkv", ".mp4", ".avi", ".mov", ".m2ts", ".ts", ".wmv", ".iso", ".webm"}
SUB_EXT = {".srt", ".ass", ".ssa", ".vtt", ".sub"}

# 简体/繁体特征字（启发式，命中越多越确定）
SC = set("这国说们会对为现发时间问题过还进让种吗给岁几东长车书头门问闻")
TC = set("這國說們會對為現發時間問題過還進讓種嗎給歲幾東長車書頭門問聞")

def long_path(p):
    """Windows 长路径前缀；不经过 abspath，避免规范化末尾空格/点。"""
    if os.name == "nt" and not p.startswith("\\\\?\\"):
        return "\\\\?\\" + os.path.normpath(p)
    return p

def detect_encoding(raw):
    if raw[:3] == b"\xef\xbb\xbf": return "utf-8-sig", "UTF-8 BOM"
    if raw[:2] == b"\xff\xfe": return "utf-16-le", "UTF-16LE BOM"
    if raw[:2] == b"\xfe\xff": return "utf-16-be", "UTF-16BE BOM"
    for c in ("utf-8", "gbk", "big5"):
        try:
            raw.decode(c, "strict"); return c, ""
        except UnicodeDecodeError:
            pass
    return None, "无法严格解码"

def to_ms_srt(h, m, s, ms):
    # 非标准 srt 毫秒可能只有 1-2 位，右补零到 3 位（如 .04 = 40ms）
    return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(str(ms).ljust(3, "0"))

def parse_srt(txt):
    tc = re.compile(r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*"
                    r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})")
    n = bad = overlap = 0; prev_end = -1; first = None; last = None
    for m in tc.finditer(txt):
        st = to_ms_srt(*m.groups()[:4]); en = to_ms_srt(*m.groups()[4:])
        n += 1
        if st >= en: bad += 1
        if prev_end >= 0 and st < prev_end: overlap += 1
        prev_end = en
        if first is None: first = st
        last = en if last is None else max(last, en)
    return n, bad, overlap, first, last

def parse_ass(txt):
    n = bad = 0; first = None; last = None
    def tms(v):
        parts = v.strip().split(":")
        if len(parts) == 3:
            h, m, rest = parts
            return (int(h) * 3600 + int(m) * 60 + float(rest)) * 1000
        return None
    for line in txt.splitlines():
        if re.match(r"\s*Dialogue:", line):
            f = line.split(",", 9)
            if len(f) >= 3:
                st, en = tms(f[1]), tms(f[2]); n += 1
                if st is None or en is None or st >= en: bad += 1
                first = st if first is None else min(first, st)
                last = en if last is None else max(last, en)
    return n, bad, 0, first, last

def detect_language(txt):
    plain = re.sub(r"\{[^}]*\}", "", txt)
    has_latin = bool(re.search(r"[A-Za-z]", plain))
    cjk = re.findall(r"[一-鿿]", plain)
    s = sum(1 for ch in cjk if ch in SC); t = sum(1 for ch in cjk if ch in TC)
    zh = "简" if s >= t else "繁"
    if cjk and has_latin: return zh + "+英双语"
    if cjk: return zh + "中"
    if has_latin: return "英文"
    return "未知"

def hms(x):
    if x is None: return "-"
    return "%d:%02d:%06.3f" % (int(x)//3600000, int(x % 3600000)//60000, (x % 60000)/1000)

def video_duration(path, mkvmerge):
    if not mkvmerge or not os.path.exists(mkvmerge): return None
    try:
        r = subprocess.run([mkvmerge, "-J", path], capture_output=True, timeout=60)
        j = json.loads(r.stdout.decode("utf-8", "replace"))
        return j["container"]["properties"]["duration"] / 1e6
    except Exception:
        return None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target"); ap.add_argument("--mkvmerge")
    ap.add_argument("--json", dest="json_out")
    a = ap.parse_args()

    videos, subs = [], []
    root = long_path(a.target)
    for dp, dns, fns in os.walk(root):
        for f in fns:
            ext = os.path.splitext(f)[1].lower()
            full = os.path.join(dp, f)
            if ext in VIDEO_EXT: videos.append(full)
            elif ext in SUB_EXT: subs.append(full)

    vbase = {os.path.splitext(os.path.basename(v))[0]: v for v in videos}
    records = []
    for sp in subs:
        raw = open(sp, "rb").read()
        enc, note = detect_encoding(raw)
        txt = raw.decode(enc, "replace") if enc else ""
        ext = os.path.splitext(sp)[1].lower()
        if ext == ".srt": n, bad, ov, first, last = parse_srt(txt)
        elif ext in (".ass", ".ssa"): n, bad, ov, first, last = parse_ass(txt)
        else: n = bad = ov = 0; first = last = None
        stem = os.path.splitext(os.path.basename(sp))[0]
        matched_video = None
        for vname, vpath in vbase.items():
            if os.path.dirname(vpath) == os.path.dirname(sp) and (
                    stem == vname or stem.startswith(vname) or vname.startswith(stem)):
                matched_video = vpath; break
        dur = video_duration(matched_video, a.mkvmerge) if matched_video else None
        over = (last is not None and dur is not None and last > dur + 2000)
        records.append({
            "file": sp.replace("\\\\?\\", ""), "encoding": enc, "encoding_note": note,
            "entries": n, "bad": bad, "overlaps": ov,
            "start": hms(first), "end": hms(last),
            "language": detect_language(txt),
            "matched_video": matched_video.replace("\\\\?\\", "") if matched_video else None,
            "video_duration": hms(dur), "timeline_exceeds_video": over,
            "healthy": enc is not None and n > 0 and bad == 0,
        })

    lines = ["字幕扫描报告: %s" % a.target,
             "视频 %d 个，字幕 %d 个" % (len(videos), len(subs)), ""]
    for r in records:
        lines.append("· %s" % r["file"])
        lines.append("  编码=%s%s 语言=%s 条数=%d 异常=%d 重叠=%d" % (
            r["encoding"], ("("+r["encoding_note"]+")") if r["encoding_note"] else "",
            r["language"], r["entries"], r["bad"], r["overlaps"]))
        lines.append("  时间轴 %s ~ %s；匹配正片=%s；健康=%s" % (
            r["start"], r["end"], r["matched_video"], r["healthy"]))
    report = "\n".join(lines)
    if a.json_out:
        json.dump({"videos": len(videos), "subtitles": records},
                  open(a.json_out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(report)

if __name__ == "__main__":
    main()
