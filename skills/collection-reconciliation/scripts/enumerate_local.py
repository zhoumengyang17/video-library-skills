# -*- coding: utf-8 -*-
r"""枚举本地盘/文件夹的视频，输出清单 JSON（对账的输入之一）。

用法：
  python enumerate_local.py G: --out g_inventory.json
  python enumerate_local.py "G:\某文件夹" --out x.json
Windows 自动加 \\?\ 长路径前缀，排除回收站与系统卷信息目录。
"""
import argparse
import json
import os
import re
import sys

VIDEO_EXT = {".mkv", ".mp4", ".m4v", ".ts", ".m2ts", ".avi", ".mov",
             ".wmv", ".flv", ".webm", ".mpg", ".mpeg", ".iso", ".rm",
             ".rmvb", ".vob"}
SKIP_DIRS = {"$RECYCLE.BIN", "System Volume Information"}


def normalize_root(p):
    p = os.path.abspath(p)
    if re.fullmatch(r"[A-Za-z]:", p):  # 盘符根补尾部反斜杠
        p += os.sep
    return p


def long_path(p):
    p = normalize_root(p)
    if os.name == "nt" and os.path.isabs(p) and not p.startswith("\\\\?\\"):
        return "\\\\?\\" + p
    return p


def enumerate_root(root):
    root = long_path(root)
    items = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for f in fns:
            ext = os.path.splitext(f)[1].lower()
            if ext not in VIDEO_EXT:
                continue
            full = os.path.join(dp, f)
            # 用父目录名 + 文件名，帮助无片名文件（如 2025_HD....mp4）归并
            parent = os.path.basename(os.path.dirname(full))
            try:
                size = os.path.getsize(full)
            except OSError:
                size = None
            items.append({
                "name": f,
                "hint": parent,
                "path": full.replace("\\\\?\\", ""),
                "size": size,
            })
    return items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    items = enumerate_root(a.root)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
    print("enumerated %d videos -> %s" % (len(items), a.out))


if __name__ == "__main__":
    sys.exit(main())
