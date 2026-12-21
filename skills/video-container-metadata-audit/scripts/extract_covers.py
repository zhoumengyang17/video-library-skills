#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""Step 5 证据抽取：抽出 MKV 全部图片附件封面，算 md5 去重分组。

字体附件（ttf/otf/ttc）自动跳过；只抽 image/*。
抽出来的图必须用 Read 实际查看：文件名带 QQ/域名只是嫌疑，画面实锤才算 A 类。

用法:
    python3 extract_covers.py [工作目录]

读取:
    <工作目录>/probe_results.jsonl（只对其中成功识别的文件跑 mkvmerge -J）
输出:
    <工作目录>/covers/<文件名安全串>__<附件id>.<ext>
    <工作目录>/covers_manifest.json（含 md5，供按 md5 归并同一张广告图）
重名保护：safe_name 截断后若与已有输出冲突且来源不同，自动追加路径短 hash。
"""
import collections
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _toolbox import tools, run, json_cmd, safe_name, long_path, ensure_unique_path  # noqa: E402

TOOL = tools(["mkvmerge", "mkvextract"])
MM, MX = TOOL["mkvmerge"], TOOL["mkvextract"]

EXT_BY_MIME = {"image/jpeg": ".jpg", "image/png": ".png",
               "image/gif": ".gif", "image/webp": ".webp", "image/bmp": ".bmp"}


def md5_of(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 16), b""):
            h.update(block)
    return h.hexdigest()


def main():
    workdir = sys.argv[1] if len(sys.argv) > 1 else "."
    out_dir = os.path.join(workdir, "covers")
    os.makedirs(out_dir, exist_ok=True)
    probe = os.path.join(workdir, "probe_results.jsonl")

    manifest = []
    files = 0
    for line in open(probe, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        if "error" in r:
            continue
        path = r["path"]
        try:
            j = json_cmd([MM, "-J", long_path(path)])
        except Exception:
            continue
        atts = j.get("attachments", [])
        imgs = [a for a in atts if str(a.get("content_type", "")).startswith("image/")]
        if not imgs:
            continue
        files += 1
        for a in imgs:
            ext = os.path.splitext(a.get("file_name", ""))[1].lower()
            if ext not in (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"):
                ext = EXT_BY_MIME.get(a.get("content_type", ""), ".img")
            fname = "%s__%d%s" % (safe_name(path), a["id"], ext)
            outp = ensure_unique_path(out_dir, fname, path)
            run([MX, long_path(path), "attachments", "%d:%s" % (a["id"], outp)], timeout=600)
            if not os.path.exists(outp):
                print("抽取失败: %s 附件id=%d" % (os.path.basename(path), a["id"]))
                continue
            manifest.append({"path": path, "file": os.path.basename(path),
                             "att_id": a["id"], "att_name": a.get("file_name"),
                             "mime": a.get("content_type"), "size": a.get("size"),
                             "md5": md5_of(outp), "local": os.path.basename(outp)})

    json.dump(manifest, open(os.path.join(workdir, "covers_manifest.json"), "w",
                             encoding="utf-8"),
              ensure_ascii=False, indent=1)

    print("含图片封面的文件: %d；抽出封面: %d 张" % (files, len(manifest)))
    groups = collections.Counter(m["md5"] for m in manifest)
    print("不同封面 md5: %d；重复最多的组:" % len(groups))
    for h, n in groups.most_common(15):
        sample = next(m for m in manifest if m["md5"] == h)
        print("  md5=%s x%d 附件名=%s 例=%s"
              % (h, n, sample["att_name"], sample["file"][:50]))


if __name__ == "__main__":
    main()
