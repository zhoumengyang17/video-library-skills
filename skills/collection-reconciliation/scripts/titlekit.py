# -*- coding: utf-8 -*-
"""片名标准化与逻辑影片归并（纯标准库）。

对账的可靠性主要来自这里：把五花八门的文件名收敛成稳定的逻辑 key
(canonical_title, year)，再让同片多版本折叠成同一条。
"""
import re
import unicodedata

# 年份：1900-2099，优先取 4 位年份
YEAR_RE = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")

# 技术段词（小写匹配，按词边界/整词）。命中即从片名主体剥离。
TECH_WORDS = {
    # 分辨率/画质
    "4k", "2160p", "1080p", "720p", "480p", "576p", "uhd", "fhd", "qhd",
    "hd", "sd", "hdr", "hdr10", "hdr10+", "dolby", "vision", "dovi",
    "10bit", "8bit", "10", "x264", "x265", "h264", "h265", "hevc", "avc",
    "remux", "bluray", "blu", "ray", "bdrip", "brrip", "bdremux", "bdmv",
    "webdl", "web", "webrip", "hdrip", "dvdrip", "dvd", "hdcam", "ts",
    "atmos", "truehd", "dts", "dtshd", "ma", "ac3", "eac3", "aac", "flac",
    "dd5", "dd2", "5", "1", "2", "6", "7", "probe", "multi", "dual",
    "audio", "mkv", "mp4", "m2ts", "iso", "v1", "v2", "v3", "repack",
    "internal", "proper", "extended", "uncut", "imax", "open", "matte",
    "国英双语", "双语", "内封", "内嵌", "中英字幕", "中英双字", "中英",
    "双字", "简体", "繁体", "中英双语", "国粤", "国语", "粤语", "英语",
    "字幕", "收藏版", "终极藏版", "典藏", "高清", "完整版", "修复版",
    "杜比视界", "标准版", "副本", "终极版", "未分级", "加长版",
    "导演剪辑版", "公映版", "剧场版", "蓝光", "国语版", "粤语版",
}

# 含中文的技术词：中文不依赖空格分词，先做整词子串删除
CN_TECH = [w for w in TECH_WORDS if re.search(r"[\u4e00-\u9fff]", w)]

# 仅由标点/分隔符组成的字符统一替换为空格
SEP_RE = re.compile(r"[\.\-_·/\\|:：，,、\[\]【】（）()\u3000!！?？'\"#@~]+")
# 非中文、非英文字母数字的残留（保留中文与拉丁字母数字）
KEEP_RE = re.compile(r"[^\u4e00-\u9fff a-z0-9]")
SPACE_RE = re.compile(r"\s+")


def _strip_tech(text):
    """按空格切 token，剥离技术词；保留可能是片名的 token。"""
    kept = []
    for tok in text.split():
        t = tok.strip()
        if not t:
            continue
        if t in TECH_WORDS:
            continue
        # 纯分辨率/码率形式，如 3840x2160、5.1
        if re.fullmatch(r"\d{3,4}x\d{3,4}", t):
            continue
        kept.append(t)
    return " ".join(kept)


def normalize_title(raw, aliases=None):
    """把文件名/标题归一为 (canonical_title, year, review_reasons)。

    raw 优先用显式片名；网盘文件名常无片名（如 2025_HD....mp4），
    调用方应结合父目录拼出 raw 或直接传规范 title。
    """
    reasons = []
    s = unicodedata.normalize("NFKC", str(raw))
    # 去扩展名
    s = re.sub(r"\.(mkv|mp4|m4v|ts|m2ts|avi|mov|wmv|flv|webm|mpg|iso)$",
               "", s, flags=re.I)

    # 年份
    year = None
    ym = YEAR_RE.search(s)
    if ym:
        year = int(ym.group(1))
        s = s[:ym.start()] + " " + s[ym.end():]
    else:
        reasons.append("no_year")

    # 中文技术词子串剥离（中文不依赖空格分词）
    for w in CN_TECH:
        s = s.replace(w, " ")

    # 分隔符 → 空格，小写，保留中文/英文/数字
    s = SEP_RE.sub(" ", s).lower()
    s = KEEP_RE.sub(" ", s)
    s = _strip_tech(s)
    s = SPACE_RE.sub(" ", s).strip()

    if not s:
        reasons.append("empty_title")

    # 别名归并（键同样归一后比较）
    if aliases:
        key0 = SPACE_RE.sub("", s)  # 去空格做宽松匹配
        for alias, canon in aliases.items():
            a = SPACE_RE.sub("", alias.lower())
            if a and (a == key0 or a in key0 or key0 in a):
                s = canon
                break

    if len(s) <= 2:
        reasons.append("short_title")
    return s, year, reasons


def logic_key(raw, aliases=None):
    """返回 (key, meta)；key 用于集合比对，meta 携带复核信息。"""
    title, year, reasons = normalize_title(raw, aliases)
    key = "%s|%s" % (title, year if year else "????")
    return key, {"title": title, "year": year, "review": reasons}
