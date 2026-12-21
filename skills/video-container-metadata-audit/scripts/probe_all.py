#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""Step 3：对枚举到的文件并行运行 ffprobe，结果写 JSONL。

用法:
    python3 probe_all.py [工作目录] [--workers N] [--force]

读取:
    <工作目录>/video_paths.json
输出:
    <工作目录>/probe_results.jsonl   每行一个精简记录；失败行带结构化 error_detail

特性:
    - 默认 worker 数 = min(12, CPU 逻辑核数)，可用 --workers 覆盖；
    - 单文件 timeout 120 秒；普通路径失败自动加 \\?\ 前缀重试；
    - 失败保留原因（timeout / nonzero_rc / empty_output / json_error / os_error）、
      返回码与 stderr 尾部，不再统一压成无信息的 probe_failed；
    - 只读容器头（-show_format/-show_streams/-show_chapters），不解码不扫全片；
    - 默认增量续跑：已在 JSONL 中的路径直接跳过；--force 覆盖重扫。
"""
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _toolbox import is_windows, long_path  # noqa: E402

DEFAULT_WORKERS = 12
TIMEOUT = 120
FFPROBE = 'ffprobe'
FFPROBE_ARGS = ['-v', 'quiet', '-print_format', 'json',
                '-show_format', '-show_streams', '-show_chapters']


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def simplify(data, path, size):
    """把 ffprobe 完整 JSON 精简为审计所需字段；disposition 完整保留。"""
    fmt = data.get('format', {}) or {}
    ftags = fmt.get('tags', {}) or {}
    streams = []
    for s in data.get('streams', []):
        tags = s.get('tags', {}) or {}
        disp = s.get('disposition', {}) or {}
        rec = {
            'index': s.get('index'),
            'codec_type': s.get('codec_type'),
            'codec_name': s.get('codec_name'),
            'language': tags.get('language'),
            'title': tags.get('title'),
            'disposition': dict(disp),
            'attached_pic': bool(disp.get('attached_pic')),
        }
        extra = {k: v for k, v in tags.items() if k not in ('language', 'title')}
        if extra:
            rec['extra_tags'] = extra
        streams.append(rec)
    chapters = []
    for pos, c in enumerate(data.get('chapters', [])):
        chapters.append({'id': c.get('id'), 'pos': pos,
                        'title': (c.get('tags') or {}).get('title')})
    return {
        'path': path,
        'size': size,
        'kind': 'video',
        'format_name': fmt.get('format_name'),
        'duration': _num(fmt.get('duration')),
        'bit_rate': _num(fmt.get('bit_rate')),
        'format_tags': ftags,
        'streams': streams,
        'chapters': chapters,
    }


def _run_ffprobe(target):
    """返回 (data, error_detail)。"""
    try:
        r = subprocess.run([FFPROBE] + FFPROBE_ARGS + [target],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, {'reason': 'timeout', 'timeout_s': TIMEOUT}
    except OSError as e:
        return None, {'reason': 'os_error', 'stderr_tail': str(e)[-200:]}
    err_tail = r.stderr.decode('utf-8', 'replace')[-300:]
    if r.returncode != 0:
        return None, {'reason': 'nonzero_rc', 'returncode': r.returncode,
                      'stderr_tail': err_tail}
    if not r.stdout:
        return None, {'reason': 'empty_output', 'returncode': r.returncode,
                      'stderr_tail': err_tail}
    try:
        return json.loads(r.stdout.decode('utf-8', 'replace')), None
    except json.JSONDecodeError as e:
        return None, {'reason': 'json_error', 'stderr_tail': str(e)}


def probe_one(item):
    """worker 顶层函数（必须可 pickle）。item: {path,size,kind}。"""
    path, size = item['path'], item.get('size', -1)
    kind = item.get('kind', 'video')

    data, detail = _run_ffprobe(path)
    if data is None and is_windows():
        lp = long_path(path)
        if lp != path:
            data, detail2 = _run_ffprobe(lp)
            if data is None:
                detail = detail2
                detail['tried_long_path'] = True
    if data is None:
        return {'path': path, 'size': size, 'kind': kind,
                'error': 'probe_failed', 'error_detail': detail}
    rec = simplify(data, path, size)
    rec['kind'] = kind
    return rec


def parse_args(argv):
    workdir = '.'
    workers = None
    force = False
    rest = list(argv)
    if rest and not rest[0].startswith('--'):
        workdir = rest.pop(0)
    while rest:
        a = rest.pop(0)
        if a == '--workers':
            workers = int(rest.pop(0))
        elif a == '--force':
            force = True
        elif a == '--resume':
            force = False
        else:
            raise ValueError('未知参数: %s' % a)
    return workdir, workers, force


def main():
    workdir, workers, force = parse_args(sys.argv[1:])
    paths_file = os.path.join(workdir, 'video_paths.json')
    out_file = os.path.join(workdir, 'probe_results.jsonl')
    with open(paths_file, 'r', encoding='utf-8') as f:
        payload = json.load(f)

    if not shutil.which(FFPROBE):
        print('未找到 ffprobe，请先安装 ffmpeg/ffprobe 并加入 PATH。')
        sys.exit(1)

    # 增量续跑：回收已有结果
    existing = {}
    if os.path.exists(out_file) and not force:
        with open(out_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    old = json.loads(line)
                    existing[old['path']] = old
    items = [it for it in payload['files'] if it['path'] not in existing]

    if workers is None:
        workers = min(DEFAULT_WORKERS, os.cpu_count() or DEFAULT_WORKERS)
    workers = max(1, workers)

    done, failed = 0, 0
    t0 = time.time()
    total_new = len(items)
    total_all = len(payload['files'])
    mode = 'w' if force else 'a'
    with open(out_file, mode, encoding='utf-8') as out, \
            ProcessPoolExecutor(max_workers=workers) as ex:
        futures = {ex.submit(probe_one, it): it for it in items}
        for fut in as_completed(futures):
            rec = fut.result()
            if 'error' in rec:
                failed += 1
            out.write(json.dumps(rec, ensure_ascii=False) + '\n')
            done += 1
            if done % 500 == 0 or done == total_new:
                out.flush()
                elapsed = time.time() - t0
                eta = elapsed / done * (total_new - done) if done else 0
                print('进度 %d/%d（库总量 %d，已有 %d） 本轮失败 %d  剩余 %.0fs'
                      % (done, total_new, total_all, len(existing), failed, eta))

    print('本轮探测 %d 个、失败 %d；累计结果 %d 个，耗时 %.0f 秒'
          % (done, failed, len(existing) + done, time.time() - t0))
    print('已写入: %s' % out_file)


if __name__ == '__main__':
    main()
