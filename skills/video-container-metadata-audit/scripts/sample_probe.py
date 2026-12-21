#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Step 2：分层抽样跑完整 ffprobe，为判定模式建立提供依据。

用法:
    python3 sample_probe.py [工作目录] [--n 25]

读取:
    <工作目录>/video_paths.json
输出:
    <工作目录>/sample_probe/<序号>_<安全名>.json   完整未精简 ffprobe 结果
    <工作目录>/sample_summary.json                 样本索引与 tag 键/流/章节摘要
抽样规则:
    按 (扩展名, 根下第一级目录) 分组后 round-robin 抽取，保证不同容器与不同
    顶层区域都有样本；探测失败的样本照样记录并在摘要中标注。
"""
import json
import os
import subprocess
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _toolbox import tools, safe_name, long_path, ensure_unique_path  # noqa: E402

FFP = tools(["ffprobe"])["ffprobe"]
FFPROBE_ARGS = ['-v', 'quiet', '-print_format', 'json',
                '-show_format', '-show_streams', '-show_chapters']
TIMEOUT = 300


def top_level_dir(path, root):
    rel = os.path.relpath(path, root)
    parts = rel.split(os.sep)
    return parts[0] if len(parts) > 1 else '(根目录)'


def stratified_sample(files, root, n):
    groups = defaultdict(list)
    for f in files:
        groups[(f['ext'], top_level_dir(f['path'], root))].append(f)
    # 组内排序保证可复现
    for g in groups.values():
        g.sort(key=lambda x: x['path'].lower())
    picked, seen = [], set()
    keys = sorted(groups)
    while len(picked) < n and keys:
        for key in keys[:]:
            g = groups[key]
            if not g:
                keys.remove(key)
                continue
            f = g.pop(0)
            if f['path'] not in seen:
                picked.append(f)
                seen.add(f['path'])
            if len(picked) >= n:
                break
    return picked


def main():
    workdir = '.'
    n = 25
    rest = list(sys.argv[1:])
    if rest and not rest[0].startswith('--'):
        workdir = rest.pop(0)
    while rest:
        a = rest.pop(0)
        if a == '--n':
            n = int(rest.pop(0))
        else:
            raise ValueError('未知参数: %s' % a)

    with open(os.path.join(workdir, 'video_paths.json'), 'r', encoding='utf-8') as f:
        payload = json.load(f)
    root = payload['root']
    files = [x for x in payload['files'] if x.get('kind', 'video') == 'video']
    n = min(n, len(files))
    samples = stratified_sample(files, root, n)

    out_dir = os.path.join(workdir, 'sample_probe')
    os.makedirs(out_dir, exist_ok=True)
    summary = []
    tag_keys = defaultdict(int)
    for i, item in enumerate(samples, 1):
        path = item['path']
        fname = '%d_%s.json' % (i, safe_name(path, 50))
        outp = ensure_unique_path(out_dir, fname, path)
        entry = {'path': path, 'ext': item['ext'], 'local': os.path.basename(outp)}
        try:
            r = subprocess.run([FFP] + FFPROBE_ARGS + [long_path(path)],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               timeout=TIMEOUT)
            if r.returncode != 0 or not r.stdout:
                entry['ok'] = False
                entry['stderr_tail'] = r.stderr.decode('utf-8', 'replace')[-200:]
            else:
                data = json.loads(r.stdout.decode('utf-8', 'replace'))
                with open(outp, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=1)
                ftags = (data.get('format', {}) or {}).get('tags', {}) or {}
                for k in ftags:
                    tag_keys[k] += 1
                entry.update({
                    'ok': True,
                    'format_name': (data.get('format', {}) or {}).get('format_name'),
                    'format_tag_keys': sorted(ftags.keys()),
                    'n_streams': len(data.get('streams', [])),
                    'n_chapters': len(data.get('chapters', [])),
                })
        except subprocess.TimeoutExpired:
            entry['ok'] = False
            entry['stderr_tail'] = 'timeout %ds' % TIMEOUT
        summary.append(entry)

    with open(os.path.join(workdir, 'sample_summary.json'), 'w', encoding='utf-8') as f:
        json.dump({'n': n, 'samples': summary,
                   'format_tag_key_counts': dict(tag_keys)},
                  f, ensure_ascii=False, indent=1)

    ok_n = sum(1 for x in summary if x.get('ok'))
    print('抽样 %d 个，成功 %d 个；完整结果在 sample_probe/，摘要 sample_summary.json'
          % (n, ok_n))
    print('容器 tag 键出现次数:')
    for k, c in sorted(tag_keys.items(), key=lambda x: -x[1]):
        print('  %-24s %d' % (k, c))
    print('下一步：人工查看样本中的 tag 键、流标题、章节命名，确认本库判定模式后跑 probe_all.py')


if __name__ == '__main__':
    main()
