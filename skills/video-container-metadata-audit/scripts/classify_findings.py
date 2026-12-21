#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Step 4：对 probe_results.jsonl 做五层分类扫描。

用法:
    python3 classify_findings.py [工作目录]

五层: 容器标签 / 轨道标题与 extra_tags / 章节标题 / 附件与内嵌封面 / 文件名。
输出:
    <工作目录>/findings.json
并打印各分类文件数（按文件去重）。

分类:
    A_promo      封装层内引流推广（QQ/群/公众号/频道/二维码/资源站域名等）
    B_url        封装层内无关 URL（平台/转码服务/工具软件署名网址）
    B_credit     封装层内无关署名（录制组/字幕组/压制组/乱码/引流性章节）
    C_official   与节目相关的官方链接（非广告，需人工复核）
    filename     文件名推广标记（非封装层，单独成账）
    disc_image   .iso 光盘镜像（非视频、非损坏，需挂载使用）
    anomaly      无法识别/0 字节/专有封装
封面文件名命中强信号时记 A_promo 并写入 covers_to_check；全部封面同时进入
covers_survey 全量清单，普通文件名封面需按可疑目录人工抽查（脚本不自动定性）。
"""
import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _toolbox import (  # noqa: E402
    QQ_RE, WECHAT_RE, URL_RE, GARBLED_RE,
)

# ---------- 词库与正则 ----------
PROMO_WORDS = ['扫码', '扫一扫', '二维码', '加群', '加入频道', '频道号', '腾讯频道',
               '更多资源', '获取更多', '更多影片', '更多电影', '更多精彩', '关注公众',
               '百度云', '百度网盘', '阿里云盘', '蓝奏', '夸克网盘', 't.me', 'telegram',
               'discord', '淘宝', '闲鱼', '打赏', '赞助', '关注频道']
PROMO_RE = re.compile('|'.join(re.escape(w) for w in PROMO_WORDS), re.I)

# 强署名：模式本身即署名，无需语境
CREDIT_STRONG_RE = re.compile(
    r'(字幕组|录制组|rip\s?by|encoded?\.?\s?by|packed\s?by|'
    r'release group|original works|muxer|muxing)', re.I)
# 弱署名：要求 ID/名称在前、动作词在词尾（如 花田剪辑、年糕封装、tkzc制作），
# 避免"制作特辑/剪辑艺术"这类动作词在前的正常片名误判；命中仍需人工复核
CREDIT_CTX_RE = re.compile(
    r'[A-Za-z0-9@.\u4e00-\u9fa5]{1,12}(?:制作|剪辑|压制|封装|录制)', re.I)

# 章节里明确的平台引流/留人短语
CHAPTER_PROMO_RE = re.compile(
    r'(影片将尽|留住精彩|更多精彩|扫码|二维码|片尾.{0,4}(?:关注|引流|广告))')
# 容器 title 末尾压制组后缀
TITLE_SUFFIX_RE = re.compile(
    r'(?:^|[\s.\-])(by\.[A-Za-z0-9@.]+)|(?:-([A-Z]{2,12}|[A-Za-z]*[A-Z][A-Za-z0-9]{2,11}))\s*$|'
    r'^\s*\[(CR|NF|HMAX|AMZN|DSNP)\]', re.I)
# 官方链接字段名
OFFICIAL_KEY_RE = re.compile(r'(show\s*link|official|官网)', re.I)
# 碟片/分集编号词与画质/编码标记，不判压制组
DISC_WORDS = {'disc', 'disk', 'cd', 'part', 'ep', 'sp', 'op', 'vol', 'volume',
              'chapter', 'ch', 'disc1', 'cd1', 'cd2'}
QUALITY_TOKENS = {'hdtv', 'remux', 'bluray', 'web', 'hdr', 'dvd',
                  'brrip', 'hdrip', 'webrip', 'x264', 'x265', 'h264', 'h265',
                  '10bit', '8bit', 'atmos', 'truehd', 'dts', 'ddp', 'dtshd',
                  'hevc', 'avc', '4k', 'uhd', 'sdr', 'dolby'}
TOKEN_RE = re.compile(r'[A-Za-z0-9]+')

# 文件名层（微博允许下划线；网盘要求完整域名上下文，避免 Japan 误命中）
FILENAME_PATTERNS = [
    (re.compile(r'【更多资源关注公[总众]号[：:]([^】]*)】'), '文件名_公众号'),
    (re.compile(r'【公众号[：:]([^】]*)】'), '文件名_公众号'),
    (re.compile(r'【百度云盘下载】'), '文件名_百度云'),
    (re.compile(r'\[(www\.[^\]]+)\]', re.I), '文件名_网址'),
    (re.compile(r'【(bbs\.[^】]+)】', re.I), '文件名_网址'),
    (re.compile(r'微博@([^\s。\[\]【】]+)'), '文件名_微博'),
    (re.compile(r'\[更多请\s*[：:]([^\]]+)\]'), '文件名_引流'),
]

FONT_MIME = ('font/', 'application/x-truetype-font', 'application/vnd.ms-opentype',
             'application/x-font', 'application/font')
GB = 1024 ** 3
STREAM_LAYERS = {'video': '视频流标题', 'audio': '音轨标题', 'subtitle': '字幕流标题'}


def mb(size):
    return round(size / 1024 / 1024, 2) if isinstance(size, (int, float)) and size >= 0 else None


def suffix_chain(base):
    """返回 basename 的全部小写后缀链，如 a.qsv.flv.mp4 -> ['qsv','flv','mp4']。"""
    chain = []
    stem = base
    while True:
        stem, ext = os.path.splitext(stem)
        if not ext:
            break
        chain.append(ext[1:].lower())
    return chain


def classify():
    workdir = sys.argv[1] if len(sys.argv) > 1 else '.'
    in_file = os.path.join(workdir, 'probe_results.jsonl')
    out_file = os.path.join(workdir, 'findings.json')

    cats = ['A_promo', 'B_url', 'B_credit', 'C_official', 'filename',
            'disc_image', 'anomaly']
    findings = {c: [] for c in cats}
    covers_to_check, covers_survey = [], []

    def add(cat, rec, layer, field, content, reason):
        findings[cat].append({
            'path': rec.get('path'), 'ext': os.path.splitext(rec.get('path', ''))[1].lower(),
            'size_mb': mb(rec.get('size')), 'layer': layer, 'field': field,
            'content': content, 'reason': reason,
        })

    def strong_promo(text):
        """强引流信号: QQ/微信/公众号/频道二维码/网盘等。返回命中词或 None。"""
        for rx in (QQ_RE, WECHAT_RE, PROMO_RE):
            m = rx.search(text)
            if m:
                return m.group(0).strip()
        return None

    def scan_text(rec, layer, field, text, is_chapter=False):
        """通用文本分类（容器标签/流标题/章节）。"""
        if text is None:
            return
        text = str(text)
        if not text.strip():
            return
        sp = strong_promo(text)
        if sp:
            add('A_promo', rec, layer, field, text.strip(), '含强引流信息: %s' % sp)
            return
        if URL_RE.search(text):
            if OFFICIAL_KEY_RE.search(str(field)):
                add('C_official', rec, layer, field, text.strip(), '官方节目链接字段，需人工复核')
            elif layer in ('章节标题', '视频流标题', '音轨标题', '字幕流标题', '内嵌封面', '附件'):
                add('A_promo', rec, layer, field, text.strip(), '章节/轨道/封面/附件位置出现域名，属引流位')
            else:
                add('B_url', rec, layer, field, text.strip(), '容器标签中的平台/工具/服务 URL')
            return
        if GARBLED_RE.search(text):
            add('B_credit', rec, layer, field, text.strip(), '编码损坏/mojibake 来源标记')
            return
        if is_chapter and CHAPTER_PROMO_RE.search(text):
            add('B_credit', rec, layer, field, text.strip(), '平台片尾引流/留人章节语')
            return
        if CREDIT_STRONG_RE.search(text):
            add('B_credit', rec, layer, field, text.strip(), '录制/字幕/压制强署名')
            return
        if CREDIT_CTX_RE.search(text):
            add('B_credit', rec, layer, field, text.strip(), 'ID+署名语境模式，需人工复核')
            return
        # 容器 title 末尾的压制组后缀（排除 Disc1/CD2 等编号词）
        if layer == '容器标签' and str(field).lower() == 'title':
            m = TITLE_SUFFIX_RE.search(text)
            if m:
                tm = TOKEN_RE.search(m.group(0).lstrip(' .-'))
                token = tm.group(0).lower() if tm else ''
                if token and token not in DISC_WORDS and token not in QUALITY_TOKENS:
                    add('B_credit', rec, layer, field, text.strip(),
                        'title 含压制组/发布组后缀')

    # ---------- 逐文件扫描 ----------
    n = 0
    for line in open(in_file, 'r', encoding='utf-8'):
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        n += 1
        path = rec.get('path', '')
        base = os.path.basename(path)

        # 光盘镜像：单独成类，不算损坏
        if rec.get('kind') == 'disc_image':
            findings['disc_image'].append({
                'path': path, 'ext': os.path.splitext(path)[1].lower(),
                'size': rec.get('size'), 'size_mb': mb(rec.get('size')),
                'reason': '光盘镜像，需挂载使用，ffprobe 不直接识别属正常现象',
            })
            continue

        # 异常文件（按后缀链判断，避免子串误命中）
        if 'error' in rec or not rec.get('format_name'):
            size = rec.get('size', -1)
            chain = suffix_chain(base)
            if size == 0:
                kind = '0字节空文件'
                why = '文件大小为 0，且 ffprobe 无法读取'
            elif 'iso' in chain:
                kind = 'ISO镜像改名'
                why = '后缀链含 iso 且 ffprobe 无法识别，疑似 ISO 改名（建议改回 .iso 挂载验证）'
            elif 'qsv' in chain:
                kind = '专有封装无法识别'
                why = '后缀链含 qsv，疑似爱奇艺 QSV 专有封装或转封装残留'
            elif isinstance(size, (int, float)) and size > 20 * GB:
                kind = '无法识别/损坏'
                why = '文件 >20GB 且 ffprobe 无法识别，疑似 ISO 改名但需人工确认，勿直接改后缀'
            else:
                kind = '无法识别/损坏'
                why = 'ffprobe 无法读取 format，需人工确认（失败原因见 error_detail）'
            findings['anomaly'].append({
                'path': path, 'ext': os.path.splitext(path)[1].lower(),
                'size': size, 'size_mb': mb(size), 'anomaly_type': kind, 'reason': why,
            })
            continue

        # 第 1 层：容器标签
        for k, v in (rec.get('format_tags') or {}).items():
            scan_text(rec, '容器标签', k, v)

        # 第 2/4 层：轨道标题、extra_tags；附件与内嵌封面
        for s in rec.get('streams', []):
            ctype = s.get('codec_type')
            layer = STREAM_LAYERS.get(ctype, '轨道%s' % ctype)
            extra = s.get('extra_tags') or {}

            is_attach = ctype == 'attachment'
            is_cover_pic = ctype == 'video' and (s.get('attached_pic') or
                                                 (s.get('disposition') or {}).get('attached_pic'))
            if is_attach or is_cover_pic:
                # 在流层面先登记，不依赖 extra_tags（MP4 attached_pic 通常没有
                # filename/mimetype 标签；MKV 附件才有）
                fn = str(extra.get('filename', ''))
                mt = str(extra.get('mimetype', extra.get('content_type', '')))
                is_font = any(mt.lower().startswith(m) for m in FONT_MIME)
                is_image = is_cover_pic or mt.lower().startswith('image/')
                if is_font:
                    pass  # 字幕字体附件，正常依赖，豁免不登记
                elif is_image:
                    loc = '内嵌封面' if is_cover_pic else '附件'
                    sp = strong_promo(fn) or (URL_RE.search(fn) and fn)
                    covers_survey.append({
                        'path': path, 'stream_index': s.get('index'),
                        'layer': loc, 'filename': fn, 'mimetype': mt,
                        'suspect': bool(sp)})
                    if sp:
                        add('A_promo', rec, loc,
                            '%s流[%d].filename' % (ctype, s.get('index', -1)), fn,
                            '封面/附件文件名含推广信息（必须抽图核验）')
                        covers_to_check.append({
                            'path': path, 'stream_index': s.get('index'),
                            'filename': fn, 'reason': str(sp)})
                else:
                    # 非字体非图片附件（如 octet-stream）：可疑，登记待查
                    covers_survey.append({
                        'path': path, 'stream_index': s.get('index'),
                        'layer': '附件', 'filename': fn, 'mimetype': mt,
                        'suspect': True})

            # 流标题与其余 extra_tags 照常扫描（封面流的 title 也可能含广告）
            scan_text(rec, layer, '%s流[%d].title' % (ctype, s.get('index', -1)), s.get('title'))
            for k, v in extra.items():
                if (is_attach or is_cover_pic) and str(k).lower() in (
                        'mimetype', 'content_type', 'filename'):
                    continue
                scan_text(rec, layer, '%s流[%d].%s' % (ctype, s.get('index', -1), k), v)

        # 第 3 层：章节标题（用数组 pos 定位，id 一并保留）
        for pos, ch in enumerate(rec.get('chapters', [])):
            scan_text(rec, '章节标题',
                      'chapters[pos=%d,id=%s].title' % (pos, ch.get('id')),
                      ch.get('title'), is_chapter=True)

        # 第 5 层：文件名（单独成账）
        for rx, label in FILENAME_PATTERNS:
            m = rx.search(base)
            if m:
                findings['filename'].append({
                    'path': path, 'ext': os.path.splitext(path)[1].lower(),
                    'size_mb': mb(rec.get('size')), 'layer': '文件名',
                    'field': label, 'content': m.group(0),
                    'reason': '文件名中的推广/来源标记（非封装层）',
                })

    # ---------- 输出与统计 ----------
    result = dict(findings)
    result['_meta'] = {
        'scanned': n,
        'covers_to_check': covers_to_check,
        'covers_survey': covers_survey,
    }
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=1)

    print('扫描记录数: %d' % n)
    for c in cats:
        files = {x['path'] for x in findings[c]}
        print('%-12s 命中记录 %5d 条，涉及文件 %5d 个' % (c, len(findings[c]), len(files)))
    print('强信号待抽图封面: %d 个；封面全量普查: %d 条（含普通文件名，需按可疑目录抽查）'
          % (len(covers_to_check), len(covers_survey)))
    pat = Counter(x['content'] for x in findings['A_promo'])
    print('\nA 类高频命中:')
    for v, c in pat.most_common(15):
        print('  %4d  %s' % (c, v[:80]))
    print('\n已写入: %s' % out_file)


if __name__ == '__main__':
    classify()
