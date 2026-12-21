#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""Step 5：批量抽取 attached_pic 形态的内嵌封面（MP4/MOV 常见）。

attached_pic 是 disposition.attached_pic=1 的视频流，与 MKV 图片附件
（用 extract_covers.py 抽取）封装形态不同，本脚本用 ffmpeg 抽单帧。

用法:
    python3 extract_attached_pics.py [工作目录] [--only <清单.json>] [--limit N]

读取:
    <工作目录>/probe_results.jsonl
    --only 可选：只抽清单内路径（findings.json 中 _meta.covers_to_check 导出的
    [{"path":...}] 数组）
输出:
    <工作目录>/attached_pics/<安全名>__<流index>.<ext>
    <工作目录>/attached_pics_manifest.json（含 md5，同图可归并）
抽出的图片必须用 Read 实际查看，文件名只是嫌疑，画面实锤才算 A 类。
大 REMUX 封面流可能在文件尾部，单文件 timeout 30 分钟，默认串行避免抢 I/O。
"""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _toolbox import tools, run, safe_name, long_path, ensure_unique_path  # noqa: E402

FFM = tools(["ffmpeg"])["ffmpeg"]
TIMEOUT = 1800


def md5_of(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 16), b""):
            h.update(block)
    return h.hexdigest()


def cover_ext(stream):
    fn = (stream.get("extra_tags") or {}).get("filename", "")
    ext = os.path.splitext(fn)[1].lower()
    if ext in (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"):
        return ext
    return ".jpg"


def main():
    workdir = "."
    only_file, limit = None, None
    rest = list(sys.argv[1:])
    if rest and not rest[0].startswith("--"):
        workdir = rest.pop(0)
    while rest:
        a = rest.pop(0)
        if a == "--only":
            only_file = rest.pop(0)
        elif a == "--limit":
            limit = int(rest.pop(0))
        else:
            raise ValueError("未知参数: %s" % a)

    only_paths = None
    if only_file:
        data = json.load(open(only_file, encoding="utf-8"))
        only_paths = {x["path"] for x in data}

    targets = []
    for line in open(os.path.join(workdir, "probe_results.jsonl"), encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        if "error" in r:
            continue
        if only_paths is not None and r["path"] not in only_paths:
            continue
        for s in r.get("streams", []):
            if s.get("attached_pic") or (s.get("disposition") or {}).get("attached_pic"):
                targets.append((r["path"], s))
    if limit is not None:
        targets = targets[:limit]

    out_dir = os.path.join(workdir, "attached_pics")
    os.makedirs(out_dir, exist_ok=True)
    manifest = []
    for i, (path, s) in enumerate(targets, 1):
        idx = s.get("index")
        ext = cover_ext(s)
        fname = "%s__%s%s" % (safe_name(path, 50), idx, ext)
        outp = ensure_unique_path(out_dir, fname, path)
        if not os.path.exists(outp):
            rc, _, err = run([FFM, "-y", "-v", "error", "-nostdin",
                              "-i", long_path(path),
                              "-map", "0:%s" % idx, "-frames:v", "1", outp],
                             timeout=TIMEOUT)
            if rc != 0 or not os.path.exists(outp):
                print("[%d/%d] 抽取失败 %s: %s"
                      % (i, len(targets), os.path.basename(path), err[-200:]))
                continue
        fn = (s.get("extra_tags") or {}).get("filename")
        manifest.append({"path": path, "file": os.path.basename(path),
                        "stream_index": idx, "att_name": fn,
                        "md5": md5_of(outp), "local": os.path.basename(outp)})
        print("[%d/%d] %s" % (i, len(targets), os.path.basename(path)[:70]))

    json.dump(manifest, open(os.path.join(workdir, "attached_pics_manifest.json"),
                             "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("目标封面流 %d 个，成功 %d 张；manifest: attached_pics_manifest.json"
          % (len(targets), len(manifest)))


if __name__ == "__main__":
    main()
