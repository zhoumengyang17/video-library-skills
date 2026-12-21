#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Step 1：枚举根目录下所有视频文件与光盘镜像（跨平台，处理 Windows 长路径）。

用法:
    python3 enumerate_videos.py <根目录> [工作目录]

输出:
    <工作目录>/video_paths.json
      {"root":..., "video_count":..., "disc_count":..., "count":...,
       "files":[{path,size,ext,kind}, ...]}
    kind = "video"（视频文件）或 "disc_image"（.iso 镜像，非视频，需挂载使用）
并打印扩展名分布。
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _toolbox import long_path, display_path  # noqa: E402

# 视频扩展名白名单（小写、带点）
VIDEO_EXTS = {
    '.mkv', '.mp4', '.m4v', '.ts', '.m2ts', '.mts', '.avi', '.mov', '.wmv',
    '.flv', '.webm', '.mpg', '.mpeg', '.vob', '.ogv', '.rmvb', '.rm', '.asf',
    '.f4v', '.3gp', '.mxf', '.divx',
}
# 光盘镜像单独成组：它不是视频文件，ffprobe 通常无法直接识别
DISC_EXTS = {'.iso'}


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    root = os.path.abspath(sys.argv[1])
    workdir = sys.argv[2] if len(sys.argv) > 2 else '.'
    os.makedirs(workdir, exist_ok=True)

    if not os.path.isdir(root):
        print('根目录不存在: %s' % root)
        sys.exit(1)

    files = []
    ext_counter = Counter()
    skipped_other = 0
    for dirpath, _dirnames, filenames in os.walk(long_path(root)):
        for fn in filenames:
            ext = os.path.splitext(fn)[1].lower()
            if ext in VIDEO_EXTS:
                kind = 'video'
            elif ext in DISC_EXTS:
                kind = 'disc_image'
            else:
                skipped_other += 1
                continue
            full = os.path.join(dirpath, fn)
            try:
                size = os.path.getsize(full)
            except OSError:
                size = -1
            files.append({'path': display_path(full), 'size': size,
                          'ext': ext, 'kind': kind})
            ext_counter[ext] += 1

    files.sort(key=lambda x: x['path'].lower())
    n_video = sum(1 for x in files if x['kind'] == 'video')
    n_disc = sum(1 for x in files if x['kind'] == 'disc_image')
    out = os.path.join(workdir, 'video_paths.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump({'root': root, 'video_count': n_video, 'disc_count': n_disc,
                   'count': len(files), 'files': files},
                  f, ensure_ascii=False, indent=1)

    print('视频文件: %d 个；光盘镜像: %d 个（另有非视频文件 %d 个已跳过）'
          % (n_video, n_disc, skipped_other))
    for ext, c in ext_counter.most_common():
        print('  %-6s %d' % (ext, c))
    print('已写入: %s' % out)


if __name__ == '__main__':
    main()
