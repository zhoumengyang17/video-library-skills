#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""扩展阶段 · 字幕事件级无损清理（mkvmerge 流复制重封装，仅支持 MKV）。

定位 MKV 文本字幕轨（ASS/SRT）中的引流推广事件（Dialogue 行 / SRT 块），
只删除广告事件；视频、音频、PGS 位图字幕全部流复制，零画质损伤；清洗后
事件为 0 的轨整轨删除。

与旧版本相比：
  - 强签名统一来自 _toolbox.is_subtitle_ad；
  - 外部清洗轨回填全部七项 disposition 旗标（default/forced/hearing_impaired/
    visual_impaired/descriptions/original/commentary）与轨道级 tags，
    不再只回填语言/轨名/default/forced；
  - 非 MKV 输入直接报错（MP4 等容器无法走 mkvmerge 无损路径）。

处理流程（每部电影）:
  1. 容器校验；mkvmerge -J 取轨道表，遍历全部文本字幕轨；
  2. mkvextract 抽出轨文本 → ASS 按 Dialogue 第 10 字段匹配强签名删行；
     SRT 按空行分块删块并重新编号；
  3. 流复制重封装：未改轨道走输入 0 白名单，清洗轨作为外部输入按原位置
     用 --track-order 插回；语言、轨名、七项旗标、轨道 tags 全量回填；
  4. 输出对账：轨道数、时长、事件数、旗标、广告残留=0；
  5. 校验通过才"原文件移入备份（保留相对目录结构）→ 成品替换原名"。

用法:
  python3 sub_clean.py <工作目录> manifest
  python3 sub_clean.py <工作目录> one  <文件路径片段>
  python3 sub_clean.py <工作目录> batch [--backup-dir DIR]
  python3 sub_clean.py <工作目录> replace <文件路径片段> [--backup-dir DIR]
"""
import json
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xml.etree.ElementTree as ET  # noqa: E402
from _toolbox import (  # noqa: E402
    tools, run, json_cmd, safe_name, long_path,
    is_subtitle_ad, DISPOSITION_FLAGS,
)

# 工具探测惰性化：manifest 模式只处理审计日志、不调用外部工具，
# 不应在缺少 MKVToolNix 时被拦截。
_TOOL = None


def get_tools():
    global _TOOL
    if _TOOL is None:
        _TOOL = tools(["ffprobe", "mkvmerge", "mkvextract"])
    return _TOOL

# mkvmerge 命令行参数名（以 mkvmerge --help 实际名称为准）
FLAG_ARG = {
    "default": "--default-track-flag",
    "forced": "--forced-display-flag",
    "hearing_impaired": "--hearing-impaired-flag",
    "visual_impaired": "--visual-impaired-flag",
    "descriptions": "--text-descriptions-flag",
    "original": "--original-flag",
    "commentary": "--commentary-flag",
}
# mkvmerge -J 输出中的属性名
FLAG_PROP = {
    "default": "default_track",
    "forced": "forced_track",
    "hearing_impaired": "flag_hearing_impaired",
    "visual_impaired": "flag_visual_impaired",
    "descriptions": "flag_text_descriptions",
    "original": "flag_original",
    "commentary": "flag_commentary",
}


# ---------- 轨道 codec ----------
def track_codec(t):
    cid = t.get("properties", {}).get("codec_id") or t.get("codec_id") or ""
    if cid in ("S_TEXT/SSA", "S_TEXT/ASS"):
        return "ass"
    if cid == "S_TEXT/UTF8":
        return "srt"
    return None


def count_events(text, ext):
    if ext == "ass":
        return sum(1 for ln in text.splitlines() if re.match(r"^Dialogue:", ln))
    blocks = re.split(r"\r?\n\r?\n", text.strip())
    n = 0
    for b in blocks:
        bl = b.split("\n")
        if len(bl) >= 2 and "-->" in bl[1]:
            n += 1
    return n


# ---------- 清洗 ----------
def clean_ass(raw):
    nl = "\r\n" if "\r\n" in raw else "\n"
    kept, removed = [], []
    for ln in raw.replace("\r\n", "\n").split("\n"):
        m = re.match(r"^Dialogue:\s?(.*)$", ln)
        if m:
            parts = m.group(1).split(",", 9)
            if len(parts) == 10 and is_subtitle_ad(parts[9]):
                removed.append(parts[9])
                continue
        kept.append(ln)
    return nl.join(kept), removed


def clean_srt(raw):
    nl = "\n" if "\n" in raw else "\n"
    blocks = re.split(r"\r?\n\r?\n", raw.strip())
    kept_blocks, removed = [], []
    for b in blocks:
        bl = b.split("\n")
        if len(bl) >= 3 and re.match(r"^\d+$", bl[0].strip()) and "-->" in bl[1]:
            text = "\n".join(bl[2:])
            if is_subtitle_ad(text):
                removed.append(text)
                continue
        kept_blocks.append(b)
    out, n = [], 0
    for b in kept_blocks:
        bl = b.split("\n")
        if len(bl) >= 2 and re.match(r"^\d+$", bl[0].strip()) and "-->" in bl[1]:
            n += 1
            bl[0] = str(n)
            out.append("\n".join(bl))
        else:
            out.append(b)
    return (nl * 2).join(out) + nl, removed


def count_ad_in_file(path, ext):
    raw = open(path, encoding="utf-8-sig", errors="replace").read()
    n = 0
    if ext == "ass":
        for ln in raw.splitlines():
            m = re.match(r"^Dialogue:\s?(.*)$", ln)
            if m:
                parts = m.group(1).split(",", 9)
                if len(parts) == 10 and is_subtitle_ad(parts[9]):
                    n += 1
    else:
        for b in re.split(r"\r?\n\r?\n", raw):
            bl = b.split("\n")
            if len(bl) >= 3 and is_subtitle_ad("\n".join(bl[2:])):
                n += 1
    return n


# ---------- 轨道级 tags 拆分 ----------
def split_track_tags(src, wanted_uids, workdir):
    """mkvextract 抽出全量 tags，按 TrackUID 拆成每轨独立 XML。"""
    MX = get_tools()["mkvextract"]
    rc, out, err = run([MX, long_path(src), "tags"], timeout=600)
    if rc != 0 or not out.strip():
        return {}
    root = ET.fromstring(out)
    result = {}
    for tag in root.findall("Tag"):
        tgt = tag.find("Targets")
        uid_el = tgt.find("TrackUID") if tgt is not None else None
        if uid_el is None or uid_el.text is None:
            continue
        try:
            uid = int(uid_el.text)
        except ValueError:
            continue
        if uid not in wanted_uids:
            continue
        wrapper = ET.Element("Tags")
        wrapper.append(tag)
        p = os.path.join(workdir, "tags_uid%d.xml" % uid)
        ET.ElementTree(wrapper).write(p, encoding="utf-8", xml_declaration=True)
        result[uid] = p
    return result


# ---------- 主流程 ----------
def process(path, workdir, backup_root):
    FFP, MM, MX = (get_tools()["ffprobe"], get_tools()["mkvmerge"],
                   get_tools()["mkvextract"])
    if os.path.splitext(path)[1].lower() != ".mkv":
        raise RuntimeError(
            "无损字幕清理仅支持 MKV 容器（当前 %s）；MP4 等需另走转码方案"
            % os.path.splitext(path)[1])

    work = os.path.join(workdir, "clean_work")
    os.makedirs(work, exist_ok=True)
    info = json_cmd([MM, "-J", long_path(path)])
    tracks = info["tracks"]

    cleaned, dropped, removed_total = {}, set(), {}

    for t in tracks:
        if t.get("type") != "subtitles":
            continue
        ext = track_codec(t)
        if ext is None:
            continue  # PGS 等位图轨：跳过，原样复制
        tid = t["id"]
        rawp = os.path.join(work, "raw_%d_%s.%s" % (tid, safe_name(path, 30), ext))
        if os.path.exists(rawp):
            os.remove(rawp)
        rc, _, err = run([MX, long_path(path), "tracks", "%d:%s" % (tid, rawp)],
                         timeout=3600)
        if rc != 0 or not os.path.exists(rawp):
            raise RuntimeError("mkvextract 轨%d 失败: %s" % (tid, err[-300:]))
        raw = open(rawp, encoding="utf-8-sig", errors="replace").read()
        before_ev = count_events(raw, ext)
        if ext == "ass":
            cleaned_text, removed = clean_ass(raw)
        else:
            cleaned_text, removed = clean_srt(raw)
        if not removed:
            continue  # 该轨无广告，保持原样走白名单复制
        removed_total[tid] = len(removed)
        after_ev = count_events(cleaned_text, ext)
        if after_ev == 0:
            dropped.add(tid)
            continue
        cp = os.path.join(work, "clean_%d_%s.%s" % (tid, safe_name(path, 30), ext))
        with open(cp, "w", encoding="utf-8", newline="") as f:
            f.write(cleaned_text)
        if count_ad_in_file(cp, ext) != 0:
            raise RuntimeError("轨%d 清洗后仍检出广告" % tid)
        pr = t.get("properties", {})
        cleaned[tid] = {
            "path": cp, "ext": ext, "removed": len(removed),
            "before_ev": before_ev, "after_ev": after_ev,
            "lang": pr.get("language") or "und",
            "name": pr.get("track_name") or "",
            "uid": pr.get("uid"),
            "flags": {f: bool(pr.get(FLAG_PROP[f])) for f in DISPOSITION_FLAGS},
        }

    if not removed_total:
        raise RuntimeError("未在任何文本轨检出强签名广告（可能已是干净文件，勿重复处理）")

    # 轨道级 tags 按 TrackUID 拆分后回填
    wanted_uids = {c["uid"] for c in cleaned.values() if c.get("uid") is not None}
    tag_files = split_track_tags(path, wanted_uids, work)
    for tid, c in cleaned.items():
        c["tags_file"] = tag_files.get(c.get("uid"))

    sub_ids = [t["id"] for t in tracks if t.get("type") == "subtitles"]
    keep_subs = [i for i in sub_ids if i not in dropped and i not in cleaned]
    out_mkv = os.path.join(os.path.dirname(path), ".cleaned_%s" % os.path.basename(path))
    if os.path.exists(out_mkv):
        os.remove(out_mkv)

    # 输出文件已在上面删除，且 run() 把 stdin 接到 DEVNULL，不会触发覆盖提示，
    # 因此不传 -y（mkvmerge 中 -y 是 --sync 缩写）/--yes（该版本无此选项）。
    cmd = [MM, "-o", long_path(out_mkv)]
    if keep_subs:
        cmd += ["--subtitle-tracks", ",".join(str(i) for i in keep_subs)]
    else:
        cmd += ["--no-subtitles"]
    cmd += [long_path(path)]

    ext_fid = {}
    fid = 1
    for tid in sorted(cleaned):
        c = cleaned[tid]
        ext_fid[tid] = fid
        cmd += ["--sub-charset", "0:UTF-8", "--language", "0:%s" % c["lang"]]
        if c["name"]:
            cmd += ["--track-name", "0:%s" % c["name"]]
        for flag in DISPOSITION_FLAGS:
            cmd += [FLAG_ARG[flag], "0:%s" % ("yes" if c["flags"][flag] else "no")]
        if c.get("tags_file"):
            cmd += ["--tags", "0:%s" % c["tags_file"]]
        cmd += [c["path"]]
        fid += 1

    order = []
    for t in tracks:
        if t["id"] in dropped:
            continue
        if t["id"] in cleaned:
            order.append("%d:0" % ext_fid[t["id"]])
        else:
            order.append("0:%d" % t["id"])
    cmd += ["--track-order", ",".join(order)]

    t0 = time.time()
    rc, _, err = run(cmd, timeout=14400)
    if rc != 0 or not os.path.exists(out_mkv):
        raise RuntimeError("mkvmerge 重封装失败 rc=%d: %s" % (rc, err[-800:]))

    # ---- 输出对账 ----
    oinfo = json_cmd([MM, "-J", long_path(out_mkv)])
    ot = oinfo["tracks"]
    expected_n = len(tracks) - len(dropped)
    if len(ot) != expected_n:
        raise RuntimeError("轨道数变化 %d -> %d（期望 %d）"
                           % (len(tracks), len(ot), expected_n))

    out_pos = {}
    for pos, ref in enumerate(order):
        for tid, fidv in ext_fid.items():
            if ref == "%d:0" % fidv:
                out_pos[tid] = pos

    for tid in sorted(cleaned):
        c = cleaned[tid]
        opos = out_pos[tid]
        otrack = ot[opos]
        if track_codec(otrack) != c["ext"]:
            raise RuntimeError("输出位置%d（原轨%d）codec 不符" % (opos, tid))
        op = otrack.get("properties", {})
        if (op.get("language") or "und") != c["lang"]:
            raise RuntimeError("输出轨%d 语言丢失" % tid)
        for flag in DISPOSITION_FLAGS:
            if bool(op.get(FLAG_PROP[flag])) != c["flags"][flag]:
                raise RuntimeError("输出轨%d 旗标 %s 丢失" % (tid, flag))
        vp = os.path.join(work, "verify_%d.%s" % (tid, c["ext"]))
        if os.path.exists(vp):
            os.remove(vp)
        run([MX, long_path(out_mkv), "tracks", "%d:%s" % (otrack["id"], vp)],
            timeout=3600)
        if count_ad_in_file(vp, c["ext"]) != 0:
            raise RuntimeError("输出轨%d 仍有广告残留" % tid)
        n_out = count_events(open(vp, encoding="utf-8-sig",
                                  errors="replace").read(), c["ext"])
        if n_out != c["after_ev"]:
            raise RuntimeError("输出轨%d 事件数 %d != 期望 %d"
                               % (tid, n_out, c["after_ev"]))

    po = json_cmd([FFP, "-v", "quiet", "-print_format", "json",
                   "-show_format", long_path(path)])
    pc = json_cmd([FFP, "-v", "quiet", "-print_format", "json",
                   "-show_format", long_path(out_mkv)])
    dur_o = float(po["format"].get("duration", 0) or 0)
    dur_c = float(pc["format"].get("duration", 0) or 0)
    if abs(dur_o - dur_c) > 0.1:
        raise RuntimeError("时长变化 %.3f -> %.3f" % (dur_o, dur_c))

    return {"out_mkv": out_mkv, "removed": removed_total,
            "dropped": sorted(dropped),
            "seconds": round(time.time() - t0, 1),
            "ntracks": len(ot), "orig_ntracks": len(tracks)}


# ---------- 清单 / 日志 ----------
def audit_records(workdir):
    log = os.path.join(workdir, "sub_audit_log.jsonl")
    for line in open(log, encoding="utf-8"):
        line = line.strip()
        if line:
            yield json.loads(line)


def build_manifest(workdir):
    man = {}
    for r in audit_records(workdir):
        if not r.get("ok"):
            continue
        hits = {}
        for h in r.get("A", []):
            if not is_subtitle_ad(h["text"]):
                continue
            gid = h.get("idx", h.get("mid"))
            hits[gid] = hits.get(gid, 0) + 1
        if hits:
            man[r["path"]] = {"size": r.get("gb"),
                              "bad_tracks": {str(k): v for k, v in hits.items()}}
    out = os.path.join(workdir, "clean_manifest.json")
    json.dump(man, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    total_gb = sum((v["size"] or 0) for v in man.values())
    print("待清文件 %d 个，合计 %.0f GB，清单: %s" % (len(man), total_gb, out))
    non_mkv = []
    for p, v in sorted(man.items(), key=lambda x: (x[1]["size"] or 0)):
        print("  %6.1fGB 候选轨=%s  %s"
              % (v["size"] or 0, v["bad_tracks"], os.path.basename(p)[:60]))
        if os.path.splitext(p)[1].lower() != ".mkv":
            non_mkv.append(p)
    if non_mkv:
        print("!! 警告：以下 %d 个文件非 MKV，无法走 mkvmerge 无损清理，"
              "需人工处理或另行评估转码方案（one/batch 会自动跳过）：" % len(non_mkv))
        for p in non_mkv:
            print("   - %s" % os.path.basename(p))
    return man


def default_backup_root(path):
    drive = os.path.splitdrive(path)[0]
    return os.path.join(drive + os.sep, "_字幕广告备份")


def log_record(workdir, rec):
    with open(os.path.join(workdir, "sub_clean_log.jsonl"), "a",
              encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def finalized_paths(workdir):
    s = set()
    log = os.path.join(workdir, "sub_clean_log.jsonl")
    if os.path.exists(log):
        for line in open(log, encoding="utf-8"):
            line = line.strip()
            if line:
                r = json.loads(line)
                if r.get("finalized"):
                    s.add(r["path"])
    return s


def finalize(path, rec, backup_root):
    out_mkv = rec["out_mkv"]
    if not os.path.exists(out_mkv):
        raise RuntimeError("cleaned 输出不存在: %s" % out_mkv)
    drive = os.path.splitdrive(path)[0] + os.sep
    bak = os.path.join(backup_root, os.path.relpath(path, drive))
    os.makedirs(os.path.dirname(bak), exist_ok=True)
    if os.path.exists(bak):
        raise RuntimeError("备份已存在，跳过防覆盖: %s" % bak)
    shutil.move(long_path(path), bak)
    shutil.move(long_path(out_mkv), path)
    rec["finalized"] = True
    rec["backup"] = bak
    return bak


def parse_args(argv):
    workdir, mode, frag, backup_dir = ".", None, None, None
    rest = list(argv)
    if rest and not rest[0].startswith("--") and not os.path.isfile(rest[0]) \
            and os.path.isdir(rest[0]):
        workdir = rest.pop(0)
    if rest:
        mode = rest.pop(0)
    while rest:
        a = rest.pop(0)
        if a == "--backup-dir":
            backup_dir = rest.pop(0)
        else:
            frag = a
    return workdir, mode, frag, backup_dir


def main():
    workdir, mode, frag, backup_dir = parse_args(sys.argv[1:])
    if not mode:
        print(__doc__)
        sys.exit(1)

    if mode == "manifest":
        build_manifest(workdir)
        return

    man = json.load(open(os.path.join(workdir, "clean_manifest.json"),
                         encoding="utf-8"))

    def pick(fragment):
        if not fragment:
            return None
        return next((p for p in man if fragment.lower() in p.lower()), None)

    if mode == "one":
        path = pick(frag)
        if not path:
            print("清单中未找到片段:", frag)
            return
        res = process(path, workdir, backup_dir or default_backup_root(path))
        log_record(workdir, {"path": path, "ok": True, **res})
        print("OK(未替换) %s" % os.path.basename(path))
        print("  删除事件 %r，整轨丢弃 %s，用时 %.0fs，轨道数 %d"
              % (res["removed"], res["dropped"], res["seconds"], res["ntracks"]))

    elif mode == "replace":
        path = pick(frag)
        rec = None
        log = os.path.join(workdir, "sub_clean_log.jsonl")
        if os.path.exists(log):
            for line in open(log, encoding="utf-8"):
                line = line.strip()
                if line:
                    r = json.loads(line)
                    if r.get("path") == path and r.get("ok") and not r.get("finalized"):
                        rec = r
        if rec is None:
            print("无未替换的成功记录，先跑 one/batch。")
            return
        bak = finalize(path, rec, backup_dir or default_backup_root(path))
        log_record(workdir, rec)
        print("已替换 %s；原文件备份: %s" % (os.path.basename(path), bak))

    elif mode == "batch":
        done = finalized_paths(workdir)
        todo = sorted(((v.get("size") or 0, p)
                       for p, v in man.items() if p not in done))
        print("待处理 %d 个（已完成 %d）" % (len(todo), len(done)))
        for size, path in todo:
            try:
                res = process(path, workdir, backup_dir or default_backup_root(path))
                rec = {"path": path, "ok": True, **res}
                bak = finalize(path, rec, backup_dir or default_backup_root(path))
                log_record(workdir, rec)
                print("[完成] %5.1fGB %s 删除%r 丢弃%r %.0fs"
                      % (size, os.path.basename(path)[:44], res["removed"],
                         res["dropped"], res["seconds"]))
            except Exception as ex:
                log_record(workdir, {"path": path, "ok": False, "err": str(ex)})
                print("[FAIL] %s: %s" % (os.path.basename(path), ex))
    else:
        print("未知模式:", mode)
        print(__doc__)


if __name__ == "__main__":
    main()
