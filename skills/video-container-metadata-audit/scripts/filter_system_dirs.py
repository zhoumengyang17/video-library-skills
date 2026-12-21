#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""枚举后过滤：剔除回收站 / 系统卷信息目录里的历史文件。

用法:
    python3 filter_system_dirs.py [工作目录]

读取:
    <工作目录>/video_paths.json
原地改写 video_paths.json（先写临时文件再 os.replace 原子替换），被剔除项另存
system_dirs_excluded.json 留痕。
时序提示：本步骤应在 probe_all.py 之前运行。若 probe_results.jsonl 已存在，
脚本会警告——旧探测结果仍含系统目录条目，需带 --force 重新探测，并重新生成
sub_survey 等下游产物。
"""
import json
import os
import sys
from collections import Counter

EXCLUDED_PARTS = ("$recycle.bin", "system volume information",
                  "$windows.~bt", "$windows.~ws")


def atomic_write_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def main():
    workdir = sys.argv[1] if len(sys.argv) > 1 else "."
    paths_file = os.path.join(workdir, "video_paths.json")
    with open(paths_file, encoding="utf-8") as f:
        data = json.load(f)

    keep, drop = [], []
    for f in data["files"]:
        parts = [x.lower() for x in f["path"].replace("\\", "/").split("/")]
        if any(x in parts for x in EXCLUDED_PARTS):
            drop.append(f)
        else:
            keep.append(f)

    keep.sort(key=lambda x: x["path"].lower())
    data["files"] = keep
    data["count"] = len(keep)
    data["video_count"] = sum(1 for x in keep if x.get("kind", "video") == "video")
    data["disc_count"] = sum(1 for x in keep if x.get("kind") == "disc_image")
    atomic_write_json(paths_file, data)
    atomic_write_json(os.path.join(workdir, "system_dirs_excluded.json"),
                      {"excluded_count": len(drop), "files": drop})

    print("剔除目录: %s" % "、".join(EXCLUDED_PARTS))
    print("在库文件(保留): %d" % len(keep))
    print("剔除(回收站/系统): %d" % len(drop))
    print("扩展名分布:", dict(Counter(f["ext"] for f in keep).most_common()))
    total_gib = sum(f["size"] for f in keep if f.get("size", -1) > 0) / 1073741824
    print("在库总大小(GiB): %.1f" % total_gib)

    probe = os.path.join(workdir, "probe_results.jsonl")
    if os.path.exists(probe):
        print("!! 警告：probe_results.jsonl 已存在且生成于过滤之前，其中仍含系统"
              "目录条目；请运行 probe_all.py %s --force 重新探测，并重跑下游分析"
              % workdir)


if __name__ == "__main__":
    main()
