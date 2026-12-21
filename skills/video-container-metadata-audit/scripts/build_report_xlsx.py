#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Step 6：生成多 Sheet 审计总表 xlsx。

用法:
    python3 build_report_xlsx.py [工作目录]

读取:
    video_paths.json / probe_results.jsonl / findings.json
    可选：sub_survey.json / sub_audit_log.jsonl / clean_manifest.json /
          cleanup_log.jsonl / sub_clean_log.jsonl
输出:
    <工作目录>/视频元数据审计总表.xlsx
Sheet:
    说明 / A_引流推广 / B_无关URL / B_无关署名 / C_官方信息 / 文件名标记 /
    光盘镜像 / 异常文件 / 全量源数据总表；
    存在字幕审计日志时自动生成"字幕审计"，存在任一清理日志时自动生成"清理记录"。
依赖:
    openpyxl  (pip install openpyxl)
"""
import json
import os
import sys
from datetime import datetime

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
except ImportError:
    print('缺少 openpyxl，请先运行: python -m pip install openpyxl')
    sys.exit(1)

HEAD_FILL = PatternFill('solid', fgColor='D9E1F2')
FILL_A = PatternFill('solid', fgColor='FCE4E4')
FILL_B = PatternFill('solid', fgColor='FFF2CC')
FILL_C = PatternFill('solid', fgColor='E2EFDA')
FILL_X = PatternFill('solid', fgColor='E7E6E6')
BOLD = Font(bold=True)

FIND_COLS = ['文件路径', '文件名', '扩展名', '大小(MB)', '所在层级', '字段/位置', '命中内容', '判定说明']
ANOM_COLS = ['文件路径', '文件名', '扩展名', '大小(字节)', '大小(MB)', '异常类型', '判定依据']
DISC_COLS = ['文件路径', '文件名', '扩展名', '大小(字节)', '大小(MB)', '说明']
ALL_COLS = ['序号', '文件路径', '文件名', '扩展名', '大小(MB)', '容器格式', '时长(秒)', '码率(bps)',
            '容器title', 'copyright', 'comment', 'description', 'encoder', '其他容器标签',
            '视频流数', '音频流数', '字幕流数', '附件数', '内嵌封面', '章节数', '章节标题']
SUB_COLS = ['文件路径', '文件名', '大小(GB)', '容器', '覆盖范围', '文本轨数', 'PGS轨数',
            '候选A条数', '署名B条数', '真广告轨', '广告样本', '处置建议']
CLEAN_COLS = ['文件路径', '文件名', '处置方式', '删除数', '整轨丢弃', '轨道数(前→后)',
              '时长', '对账结果', '备份路径', '完成时间']

KNOWN_TAG_KEYS = ('title', 'copyright', 'comment', 'description', 'encoder')


def load_json(workdir, name):
    p = os.path.join(workdir, name)
    if not os.path.exists(p):
        return None
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def read_jsonl(workdir, name):
    p = os.path.join(workdir, name)
    if not os.path.exists(p):
        return []
    rows = []
    with open(p, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def style_header(ws, ncols):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=1, column=c)
        cell.font = BOLD
        cell.fill = HEAD_FILL
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = '%s1:%s%d' % (
        get_column_letter(1), get_column_letter(ncols), ws.max_row)


def set_widths(ws, widths):
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def write_find_sheet(ws, rows, fill):
    ws.append(FIND_COLS)
    for r in rows:
        p = r.get('path', '')
        ws.append([p, os.path.basename(p), r.get('ext'), r.get('size_mb'),
                   r.get('layer'), r.get('field'), r.get('content'), r.get('reason')])
    style_header(ws, len(FIND_COLS))
    set_widths(ws, [55, 32, 8, 10, 14, 26, 45, 36])
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.fill = fill


def cover_name(rec):
    streams = rec.get('streams', [])
    for s in streams:
        if s.get('attached_pic') and (s.get('extra_tags') or {}).get('filename'):
            return s['extra_tags']['filename']
    for s in streams:
        if s.get('codec_type') == 'attachment':
            mt = (s.get('extra_tags') or {}).get('mimetype', '')
            fn = (s.get('extra_tags') or {}).get('filename', '')
            if str(mt).startswith('image/') and fn:
                return fn
    return ''


def main():
    workdir = sys.argv[1] if len(sys.argv) > 1 else '.'
    paths = load_json(workdir, 'video_paths.json')
    findings = load_json(workdir, 'findings.json')

    probes = {}
    for rec in read_jsonl(workdir, 'probe_results.jsonl'):
        probes[rec['path']] = rec

    wb = Workbook()

    # 1. 说明
    ws = wb.active
    ws.title = '说明'
    def uniq(cat):
        return len({x['path'] for x in findings.get(cat, [])})
    info = [
        ['视频封装层元数据审计总表'],
        ['扫描根目录', paths.get('root')],
        ['生成时间', datetime.now().strftime('%Y-%m-%d %H:%M')],
        ['枚举文件总数', paths.get('count')],
        ['其中视频文件', paths.get('video_count')],
        ['其中光盘镜像', paths.get('disc_count')],
        [''],
        ['分类', '涉及文件数（去重）', '说明'],
        ['A 封装层内引流推广', uniq('A_promo'), 'QQ/群/公众号/频道二维码/资源站域名等'],
        ['B 封装层内无关 URL', uniq('B_url'), '平台/转码服务/工具软件署名网址'],
        ['B 封装层内无关署名', uniq('B_credit'), '录制组/字幕组/压制组/乱码/引流性章节'],
        ['C 官方信息（非广告）', uniq('C_official'), '与节目相关的官方链接，需人工复核'],
        ['文件名推广标记', uniq('filename'), '非封装层，文件名中的推广/来源标记'],
        ['光盘镜像', uniq('disc_image'), '.iso 镜像，需挂载使用，非损坏'],
        ['异常文件', uniq('anomaly'), '0字节/专有封装/无法识别，需人工确认'],
        [''],
        ['范围说明', '本报告覆盖容器标签、轨道标题、章节、附件与内嵌封面（封面结论以实际'
                     '抽图为准）；不含正片画面广告/水印；PGS 位图字幕未 OCR；'
                     'headtail 覆盖的文件中段未扫，详见字幕审计 Sheet。'],
    ]
    for r in info:
        ws.append(r)
    ws['A1'].font = Font(bold=True, size=14)
    set_widths(ws, [24, 16, 60])

    # 2-6. 分类 Sheet
    write_find_sheet(wb.create_sheet('A_引流推广'), findings.get('A_promo', []), FILL_A)
    write_find_sheet(wb.create_sheet('B_无关URL'), findings.get('B_url', []), FILL_B)
    write_find_sheet(wb.create_sheet('B_无关署名'), findings.get('B_credit', []), FILL_B)
    write_find_sheet(wb.create_sheet('C_官方信息'), findings.get('C_official', []), FILL_C)
    write_find_sheet(wb.create_sheet('文件名标记'), findings.get('filename', []), FILL_B)

    # 7. 光盘镜像
    ws = wb.create_sheet('光盘镜像')
    ws.append(DISC_COLS)
    for r in findings.get('disc_image', []):
        p = r.get('path', '')
        ws.append([p, os.path.basename(p), r.get('ext'), r.get('size'),
                   r.get('size_mb'), r.get('reason')])
    style_header(ws, len(DISC_COLS))
    set_widths(ws, [55, 34, 8, 16, 10, 50])

    # 8. 异常文件
    ws = wb.create_sheet('异常文件')
    ws.append(ANOM_COLS)
    for r in findings.get('anomaly', []):
        p = r.get('path', '')
        ws.append([p, os.path.basename(p), r.get('ext'), r.get('size'),
                   r.get('size_mb'), r.get('anomaly_type'), r.get('reason')])
    style_header(ws, len(ANOM_COLS))
    set_widths(ws, [55, 34, 8, 16, 10, 16, 50])
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.fill = FILL_X

    # 9. 全量源数据总表（含镜像，行数 == 枚举总数）
    ws = wb.create_sheet('全量源数据总表')
    ws.append(ALL_COLS)
    for idx, item in enumerate(paths['files'], 1):
        p = item['path']
        size_ok = item.get('size', -1)
        size_mb = round(item['size'] / 1024 / 1024, 2) if size_ok >= 0 else None
        rec = probes.get(p)
        if item.get('kind') == 'disc_image':
            ws.append([idx, p, os.path.basename(p), item.get('ext'), size_mb,
                       '光盘镜像'] + [''] * (len(ALL_COLS) - 6))
            continue
        if rec is None or 'error' in rec:
            ws.append([idx, p, os.path.basename(p), item.get('ext'), size_mb,
                       '无法识别'] + [''] * (len(ALL_COLS) - 6))
            continue
        tags = rec.get('format_tags') or {}
        tag_lower = {str(k).lower(): v for k, v in tags.items()}
        other = '\n'.join('%s=%s' % (k, v) for k, v in tags.items()
                          if k.lower() not in KNOWN_TAG_KEYS)
        streams = rec.get('streams', [])
        n_v = sum(1 for s in streams
                  if s.get('codec_type') == 'video' and not s.get('attached_pic'))
        n_a = sum(1 for s in streams if s.get('codec_type') == 'audio')
        n_s = sum(1 for s in streams if s.get('codec_type') == 'subtitle')
        n_att = sum(1 for s in streams if s.get('codec_type') == 'attachment')
        chaps = rec.get('chapters', [])
        chap_titles = ' | '.join(c.get('title') or '' for c in chaps if c.get('title'))
        ws.append([
            idx, p, os.path.basename(p), item.get('ext'), size_mb,
            rec.get('format_name'), rec.get('duration'), rec.get('bit_rate'),
            tag_lower.get('title'), tag_lower.get('copyright'),
            tag_lower.get('comment'), tag_lower.get('description'),
            tag_lower.get('encoder'), other,
            n_v, n_a, n_s, n_att, cover_name(rec), len(chaps),
            chap_titles[:32000],
        ])
    style_header(ws, len(ALL_COLS))
    set_widths(ws, [6, 55, 34, 8, 10, 14, 10, 12, 30, 14, 24, 28, 30, 36,
                    8, 8, 8, 8, 22, 8, 40])

    # 10. 字幕审计（日志存在时自动生成）
    sub_audit = read_jsonl(workdir, 'sub_audit_log.jsonl')
    survey = load_json(workdir, 'sub_survey.json') or {}
    manifest = load_json(workdir, 'clean_manifest.json') or {}
    if sub_audit:
        ws = wb.create_sheet('字幕审计')
        ws.append(SUB_COLS)
        pgs_count = {}
        text_count = {}
        for path, tracks in survey.items():
            pgs_count[path] = sum(1 for t in tracks if t['kind'] == 'pgs')
            text_count[path] = sum(1 for t in tracks if t['kind'] == 'text')
        for r in sub_audit:
            path = r['path']
            A, B = r.get('A', []), r.get('B', [])
            bad = (manifest.get(path) or {}).get('bad_tracks', {})
            samples = '; '.join(x['text'][:60] for x in A[:3])
            advice = '整轨删除' if bad and all(v == 1 for v in bad.values()) \
                and len(bad) == text_count.get(path) else (
                '事件级清理' if bad else '保留/复核')
            ws.append([path, r.get('file'), r.get('gb'), r.get('container'),
                       r.get('coverage') + ('(转码)' if r.get('transcoded') else ''),
                       text_count.get(path, 0), pgs_count.get(path, 0),
                       len(A), len(B), json.dumps(bad, ensure_ascii=False),
                       samples, advice])
        style_header(ws, len(SUB_COLS))
        set_widths(ws, [55, 28, 9, 8, 12, 10, 9, 10, 10, 22, 45, 12])

    # 11. 清理记录（任一清理日志存在时自动生成）
    clean_log = read_jsonl(workdir, 'cleanup_log.jsonl')
    sub_clean_log = read_jsonl(workdir, 'sub_clean_log.jsonl')
    if clean_log or sub_clean_log:
        ws = wb.create_sheet('清理记录')
        ws.append(CLEAN_COLS)
        for r in clean_log:
            before, after = r.get('before', {}), r.get('after', {})
            ws.append([
                r.get('path'), os.path.basename(r.get('path', '')),
                '容器层:' + str(r.get('mode')),
                len(r.get('deleted_attach_ids', [])), '',
                '%d/%d/%d -> %d/%d/%d' % (
                    before.get('main_v', 0), before.get('audio', 0),
                    before.get('sub', 0), after.get('main_v', 0),
                    after.get('audio', 0), after.get('sub', 0)),
                '%.2f -> %.2f' % (before.get('duration', 0),
                                   after.get('duration', 0)),
                '通过' if r.get('ok') else '未通过',
                r.get('backup') or '', '',
            ])
        for r in sub_clean_log:
            ws.append([
                r.get('path'), os.path.basename(r.get('path', '')),
                '字幕层:事件级清理',
                json.dumps(r.get('removed', {}), ensure_ascii=False),
                json.dumps(r.get('dropped', []), ensure_ascii=False),
                '%d -> %d' % (r.get('orig_ntracks', 0), r.get('ntracks', 0)),
                '', '通过' if r.get('ok') else '未通过',
                r.get('backup') or '',
                '已替换' if r.get('finalized') else '未替换',
            ])
        style_header(ws, len(CLEAN_COLS))
        set_widths(ws, [55, 30, 18, 22, 18, 18, 18, 10, 45, 10])

    out = os.path.join(workdir, '视频元数据审计总表.xlsx')
    wb.save(out)

    # 回读自检
    from openpyxl import load_workbook
    wb2 = load_workbook(out, read_only=True)
    total_rows = wb2['全量源数据总表'].max_row - 1
    print('已生成: %s' % out)
    print('全量源数据总表数据行: %d（枚举文件数 %d）' % (total_rows, paths.get('count')))
    if total_rows != paths.get('count'):
        print('!! 行数不一致，需要排查')
        sys.exit(2)
    for name in wb2.sheetnames:
        if name != '说明':
            print('  %s: %d 行' % (name, wb2[name].max_row - 1))
    print('自检通过：全量行数与枚举数一致。')


if __name__ == '__main__':
    main()
