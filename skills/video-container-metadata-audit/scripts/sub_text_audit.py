#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""扩展阶段 · 文本字幕轨宽口径审计。

扫描"文本字幕轨"（ASS/SRT/SSA/mov_text/webvtt），位图 PGS 不在本脚本范围。

抽取策略：
  - MKV 小文件（<阈值 GB，默认 25）：mkvextract 全量抽出，流复制不解码；
  - MKV 大文件：ffmpeg 抽片头 120s + 片尾 900s（引流卡固定在片尾、频道广告
    常在片头），日志 coverage 标记为 headtail，中段未覆盖；
  - 非 MKV 容器（MP4 等）：一律走 ffmpeg。按 codec 选择输出：
      ass/ssa/subrip/webvtt 可流复制到同格式外部文件；
      mov_text 无法流复制为文本，转码为 srt（transcoded=True，仅用于审计读取，
      不用于无损清理）。
  - 任何抽取命令 rc!=0 立即抛错，禁止 0 字节文件静默漏检。

输出 sub_audit_log.jsonl 逐行落盘、可断点续跑。宽口径 A 只是候选，
必须用强签名（sub_clean.py manifest）收敛，误报词表见
references/subtitle-audit-and-cleanup.md。

用法:
    python3 sub_text_audit.py [工作目录] [--max-gb 25] [--head 120] [--tail 900]
"""
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _toolbox import tools, run, json_cmd, safe_name, long_path, ensure_unique_path  # noqa: E402

TOOL = tools(["ffmpeg", "mkvmerge", "mkvextract"])
FFM, MM, MX = TOOL["ffmpeg"], TOOL["mkvmerge"], TOOL["mkvextract"]

# ---- 宽口径词表（捞候选用，宁宽勿漏；收敛判定见 _toolbox.is_subtitle_ad）----
AD_KW = ["qq", "扣扣", "群号", "群號", "微信", "公众号", "公眾號", "二维码", "二維碼",
         "扫码", "掃碼", "关注", "關注", "订阅", "訂閱", "频道", "頻道", "telegram",
         "纸飞机", "紙飛機", "百度云", "百度雲", "网盘", "網盤", "蓝奏", "藍奏", "磁力",
         "网址", "網址", "网站", "網站", "官网", "官網", "http", "www", "t.me", "加群",
         "获取更多", "獲取更多", "老k", "lapum", "微博", "weibo", "扫一扫", "掃一掃",
         "更多影视", "更多影視", "影片封装", "影片封裝", "个性签名", "個性簽名",
         "总链接", "總鏈接", "资源", "資源"]
CREDIT_KW = ["字幕组", "字幕組", "字幕制作", "压制", "壓制", "时间轴", "時間軸",
             "后期", "後期", "监制", "監製", "片源", "转载", "轉載", "仅供学习", "僅供學習",
             "字幕由", "翻译：", "翻譯：", "校对：", "校對：", "特效：", "出品", "发布者",
             "發佈者", "翻译", "后期制作"]
ASS_TAG_RE = re.compile(r"\{[^}]*\}")

# codec -> (外部文件扩展名, ffmpeg 模式 copy/转码目标, 解析器)
OUTPUT_SPEC = {
    "ass": (".ass", "copy", "ass"),
    "ssa": (".ass", "copy", "ass"),
    "subrip": (".srt", "copy", "srt"),
    "webvtt": (".vtt", "copy", "vtt"),
    "mov_text": (".srt", "srt", "srt"),     # 转码，仅审计用
}


def classify(text):
    low = text.lower()
    for k in AD_KW:
        if k in low:
            return "A"
    for k in CREDIT_KW:
        if k.lower() in low:
            return "B"
    return None


def strip_ass(text):
    return ASS_TAG_RE.sub("", text)


def scan_content(path, codec, seg):
    """解析抽出的字幕文件，按宽口径返回候选。"""
    out = []
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError("字幕抽取产物缺失或为空: %s" % path)
    last_tm = ""
    for ln in open(path, encoding="utf-8", errors="replace"):
        text, tm = None, ""
        if codec == "ass":
            if ln.startswith("Dialogue:"):
                p = ln.split(",", 9)
                if len(p) > 9:
                    tm = p[1] + "~" + p[2]
                    text = strip_ass(p[9]).strip()
        else:
            stripped = ln.strip()
            # VTT 头/注释/设置行跳过（NOTE 块的后续行若含关键词会被扫，
            # 但最终由强签名收敛，风险可控）
            if stripped == "WEBVTT" or stripped.startswith(("NOTE", "Kind:", "Region:")):
                continue
            if ln[:1].isdigit() and "-->" in ln:
                tm = ln.split("-->")[0].strip()
                last_tm = tm
            elif stripped and not stripped.isdigit():
                text = stripped
                tm = last_tm
        if text:
            cat = classify(text)
            if cat:
                out.append({"t": tm, "cat": cat, "seg": seg, "text": text[:200]})
    return out


def ffmpeg_extract(path, tracks, out_dir, seg, start=0.0, length=None):
    """ffmpeg 抽取（可全段或指定区间），按 codec 选择 copy/转码；rc 校验。"""
    args = [FFM, "-v", "error", "-nostdin", "-y", "-ss", "%.2f" % start]
    if length is not None:
        args += ["-t", "%d" % length]
    args += ["-i", long_path(path)]
    outs = []
    for s in tracks:
        spec = OUTPUT_SPEC.get(s["codec"])
        if spec is None:
            continue
        ext, mode, parser = spec
        fname = "%s_%s_i%d%s" % (safe_name(path, 50), seg, s["idx"], ext)
        outp = ensure_unique_path(out_dir, fname, path)
        args += ["-map", "0:%d" % s["idx"], "-c:s", mode, outp]
        outs.append((s, outp, parser, mode))
    rc, _, err = run(args, timeout=3600)
    if rc != 0:
        raise RuntimeError("ffmpeg 字幕抽取失败 rc=%d: %s" % (rc, err[-400:]))
    res = []
    for s, outp, parser, mode in outs:
        for h in scan_content(outp, parser, seg):
            res.append({"idx": s["idx"], "lang": s.get("lang"), "codec": s["codec"],
                        "title": s.get("title"), "transcoded": mode != "copy", **h})
    return res


def ffmpeg_headtail(path, tracks, dur, out_dir, head, tail):
    """片头 + 片尾两段；dur 无效时直接报错，不允许无 -t 全片抽取。"""
    if not dur or dur <= 0:
        raise RuntimeError("时长探测无效，无法定位片头片尾，请先核对 ffprobe 结果")
    res = []
    res += ffmpeg_extract(path, tracks, out_dir, "head", 0.0, head)
    res += ffmpeg_extract(path, tracks, out_dir, "tail", max(0.0, dur - tail), tail)
    return res


def mkv_full(path, tracks, out_dir):
    """mkvextract 全量抽出 MKV 文本轨。"""
    j = json_cmd([MM, "-J", long_path(path)])
    mm = {}
    for t in j.get("tracks", []):
        cid = t.get("properties", {}).get("codec_id", "")
        if cid.startswith("S_TEXT"):
            mm[t["id"]] = {"cid": cid,
                           "ext": ".ass" if "ASS" in cid else ".srt",
                           "parser": "ass" if "ASS" in cid else "srt",
                           "lang": t.get("properties", {}).get("language"),
                           "title": t.get("properties", {}).get("track_name")}
    args = [MX, long_path(path), "tracks"]
    outs = []
    for mid, info in mm.items():
        fname = "%s_full_m%d%s" % (safe_name(path, 50), mid, info["ext"])
        outp = ensure_unique_path(out_dir, fname, path)
        args.append("%d:%s" % (mid, outp))
        outs.append((mid, info, outp))
    rc, _, err = run(args, timeout=3600)
    if rc != 0:
        raise RuntimeError("mkvextract 失败 rc=%d: %s" % (rc, err[-400:]))
    res = []
    for mid, info, outp in outs:
        for h in scan_content(outp, info["parser"], "full"):
            res.append({"mid": mid, "lang": info["lang"], "codec": info["parser"],
                        "title": info["title"], "transcoded": False, **h})
    return res


def main():
    workdir = "."
    max_gb, head, tail = 25, 120, 900
    args = sys.argv[1:]
    while args:
        a = args.pop(0)
        if a in ("--max-gb", "--head", "--tail"):
            v = float(args.pop(0))
            if a == "--max-gb":
                max_gb = v
            elif a == "--head":
                head = int(v)
            else:
                tail = int(v)
        else:
            workdir = a

    out_dir = os.path.join(workdir, "subs_audit")
    os.makedirs(out_dir, exist_ok=True)
    log_file = os.path.join(workdir, "sub_audit_log.jsonl")

    survey = json.load(open(os.path.join(workdir, "sub_survey.json"), encoding="utf-8"))
    dur = {}
    probe = os.path.join(workdir, "probe_results.jsonl")
    if os.path.exists(probe):
        for line in open(probe, encoding="utf-8"):
            line = line.strip()
            if line:
                r = json.loads(line)
                dur[r["path"]] = r.get("duration") or 0

    done = set()
    if os.path.exists(log_file):
        for line in open(log_file, encoding="utf-8"):
            line = line.strip()
            if line:
                try:
                    rec = json.loads(line)
                    if rec.get("ok"):
                        done.add(rec["path"])
                except Exception:
                    pass

    items = []
    for path, subs in survey.items():
        tr = [s for s in subs if s["kind"] == "text"]
        if tr:
            container = os.path.splitext(path)[1].lower()
            size_gb = os.path.getsize(long_path(path)) / 1e9
            items.append((path, tr, container, size_gb))
    items.sort(key=lambda x: x[3])

    t0 = time.time()
    n_a_files = 0
    with open(log_file, "a", encoding="utf-8") as logf:
        for i, (path, tracks, container, size_gb) in enumerate(items, 1):
            if path in done:
                continue
            try:
                if container == ".mkv" and size_gb < max_gb:
                    hits, coverage = mkv_full(path, tracks, out_dir), "full"
                elif container == ".mkv":
                    hits, coverage = (ffmpeg_headtail(path, tracks, dur.get(path, 0),
                                                      out_dir, head, tail), "headtail")
                elif size_gb < max_gb:
                    hits, coverage = (ffmpeg_extract(path, tracks, out_dir, "full",
                                                     0.0, None), "full")
                else:
                    hits, coverage = (ffmpeg_headtail(path, tracks, dur.get(path, 0),
                                                      out_dir, head, tail), "headtail")
            except Exception as e:
                logf.write(json.dumps({"path": path, "ok": False,
                                      "err": str(e)[:200]}, ensure_ascii=False) + "\n")
                logf.flush()
                print("[%d/%d] FAIL %s %s"
                      % (i, len(items), os.path.basename(path)[:42], str(e)[:60]))
                continue
            A = [h for h in hits if h["cat"] == "A"]
            B = [h for h in hits if h["cat"] == "B"]
            transcoded = any(h.get("transcoded") for h in hits)
            if A:
                n_a_files += 1
            logf.write(json.dumps({"path": path, "ok": True,
                                   "file": os.path.basename(path),
                                   "gb": round(size_gb, 1), "container": container,
                                   "coverage": coverage, "transcoded": transcoded,
                                   "A": A, "B": B}, ensure_ascii=False) + "\n")
            logf.flush()
            print("[%d/%d] %-8s %5.1fGB 候选A=%d 署名B=%d  %s"
                  % (i, len(items), coverage, size_gb, len(A), len(B),
                     os.path.basename(path)[:42]))

    print("\n完成：文本轨文件 %d 个，宽口径含候选A的 %d 个，用时 %.1f 分钟"
          % (len(items), n_a_files, (time.time() - t0) / 60))
    print("下一步：python3 sub_clean.py manifest（强签名收敛真广告清单）")


if __name__ == "__main__":
    main()
