#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""共享工具库：路径辅助、统一正则与强签名、外部工具探测、子进程执行。

被 scripts/ 下全部脚本复用，规则：
  - 所有外部命令一律 stdin=subprocess.DEVNULL —— mkvmerge/mkvextract 在未给 -y
    或遇到覆盖提示时会等待标准输入，继承父进程 stdin 会表现为"假死"；
  - 正则与强签名只在本文件维护一份，禁止在各脚本内另写副本。
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys


# ========== 路径辅助 ==========

def is_windows():
    return os.name == "nt" or sys.platform.startswith("win")


def long_path(p):
    r"""Windows 下为绝对路径加 \\?\ 前缀绕过 MAX_PATH(260)；其他平台原样返回。

    不能用 os.path.abspath：它在 Windows 上会丢弃路径末尾的空格/点，使
    "目录名 " 这类路径加前缀后反而指向不存在的位置（普通路径又会被 Win32
    规范化掉空格）。改用 normpath：对已是绝对路径的输入只做规范化，
    并保留末尾空格。
    """
    if is_windows() and os.path.isabs(p) and not p.startswith("\\\\?\\"):
        return "\\\\?\\" + os.path.normpath(p)
    return p


def display_path(p):
    r"""去掉 \\?\ 前缀，得到报告中可读的路径。"""
    return p[4:] if p.startswith("\\\\?\\") else p


def safe_name(p, limit=60):
    """把 basename 压缩成可做文件名的安全串（Python 3 的 \\w 含中文，中文保留）。

    先把 \\ 统一为 / 再取 basename，避免同一 Windows 路径在 Linux/macOS 上
    把整条路径当成文件名（两个平台的输出应保持一致）。
    """
    base = os.path.basename(str(p).replace("\\", "/"))
    return re.sub(r"[^\w\-]+", "_", base)[:limit]


def ensure_unique_path(target_dir, filename, source_key=None):
    """返回不与现有文件冲突的输出路径。

    同名文件已存在但来源不同（典型：safe_name 截断后重名）时，追加来源路径的
    短 hash，防止后写覆盖先写、证据张冠李戴。
    """
    cand = os.path.join(target_dir, filename)
    if not os.path.exists(cand):
        return cand
    digest = hashlib.md5((source_key or filename).encode("utf-8")).hexdigest()[:8]
    stem, ext = os.path.splitext(filename)
    return os.path.join(target_dir, "%s_%s%s" % (stem, digest, ext))


# ========== 统一正则（全技能唯一副本） ==========

# QQ 号 / QQ 群（要求 5-12 位数字，避免普通数字误命中）
QQ_RE = re.compile(r"(q群[\s:：]*\d{5,12}|qq(?:群|号)?[\s:：]*\d{5,12})", re.I)

# 微信 / 公众号（含谐音"公总号"与 wx 号）
WECHAT_RE = re.compile(
    r"(微信|公众号|公总号|wechat|wx[\s:：]*[a-z0-9_-]{4,})", re.I)

# 域名 TLD 统一清单（合并各脚本历史上出现过的全部后缀）
_URL_TLDS = (
    "com|cn|net|org|io|cc|me|tv|info|xyz|top|club|site|shop|store|"
    "online|vip|gov|edu|app|link|live"
)
URL_RE = re.compile(
    r"(https?://|www\.|"
    r"[a-z0-9][a-z0-9-]{0,30}\.(?:" + _URL_TLDS + r")"
    # 边界含空白、中文与中文标点（U+3000-303F、U+FF00-FFEF）
    r"(?:[:/\s\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]|$))", re.I)

# 编码损坏 / mojibake 标记：锟斤拷、连续替换字符 U+FFFD、UTF-8 字节被按
# Latin-1 解释形成的高位拉丁序列（两个以上）
GARBLED_RE = re.compile(
    r"(锟斤拷|\uFFFD{2,}|(?:[À-ÿ][\x80-\xBF]){2,})"
)

# 字幕轨 disposition 旗标（重封装时需逐项回填，对账时需逐项比对）
DISPOSITION_FLAGS = (
    "default", "forced", "hearing_impaired", "visual_impaired",
    "descriptions", "original", "commentary",
)


# ========== 字幕广告强签名（全技能唯一副本） ==========

# 词面来自真实片库案例；扩充时只加"联系方式 / 发布组署名"类，勿加剧情常用词。
SUBTITLE_AD_PATTERNS = [
    "195383233",                  # 老K 片尾卡 QQ 号
    "更多影视信息",
    "更多影視資訊",
    "lapum",
    "canal telegram",
    re.compile(r"封装[：:\s]*老\s*[kｋ]", re.I),
    re.compile(r"影片封[裝装][：:\s]*老\s*[kｋ]", re.I),
    re.compile(r"t\.me/\S+", re.I),
]


def is_subtitle_ad(text):
    """命中强签名即认定为引流广告；剧情台词/虚构媒体名不在此列。"""
    low = str(text).lower()
    for p in SUBTITLE_AD_PATTERNS:
        if isinstance(p, re.Pattern):
            if p.search(str(text)):
                return True
        elif p in low:
            return True
    return False


# ========== 外部工具探测 ==========

# 常见安装位置（Windows），按优先级追加；PATH 命中优先于这些兜底路径
_WIN_DIRS = [
    r"C:\Program Files\MKVToolNix",
    r"C:\Program Files (x86)\MKVToolNix",
    r"C:\ffmpeg\bin",
    r"C:\Program Files\ffmpeg\bin",
]

_cache = {}


def _candidate_dirs():
    dirs = []
    env_path = os.environ.get("PATH", "")
    dirs.extend([d for d in env_path.split(os.pathsep) if d])
    dirs.extend(_WIN_DIRS)
    return dirs


def _search_file_in_roots(exe):
    """PATH 与固定目录都没命中时，在有限深度内扫描常见安装根目录（WinGet 包目录等）。

    只剪枝浅层、不做全盘遍历；命中即返回。
    """
    roots = []
    local_app = os.environ.get("LOCALAPPDATA", "")
    winget = os.path.join(local_app, "Microsoft", "WinGet", "Packages")
    if os.path.isdir(winget):
        roots.append(winget)
    for d in (r"C:\FFmpeg", r"C:\Program Files\FFmpeg",
              r"C:\Program Files (x86)\FFmpeg"):
        if os.path.isdir(d):
            roots.append(d)
    max_depth = 6
    for root in roots:
        for depth, (dirpath, dirs, files) in enumerate(os.walk(root)):
            if exe in files:
                return os.path.join(dirpath, exe)
            if depth >= max_depth:
                dirs[:] = []
            else:
                dirs[:] = [d for d in dirs if not d.startswith((".", "node_modules"))]
    return None


def find_tool(name):
    """先查 PATH，再查常见安装目录，最后在 WinGet 包目录等浅层扫描；返回路径或 None。"""
    if name in _cache:
        return _cache[name]
    found = shutil.which(name)
    if found:
        _cache[name] = found
        return found
    exe = name + (".exe" if is_windows() else "")
    for d in _candidate_dirs():
        cand = os.path.join(d, exe)
        if os.path.isfile(cand):
            _cache[name] = cand
            return cand
    hit = _search_file_in_roots(exe)
    if hit:
        _cache[name] = hit
        return hit
    _cache[name] = None
    return None


# 工具名 -> （探测名, 用途说明, 缺失时的安装提示）
TOOLS = {
    "ffprobe": ("ffprobe", "只读容器头 / 流指纹 / 包数对账",
                "安装 ffmpeg（winget install Gyan.FFmpeg 或官网下载）并把 bin 加入 PATH"),
    "ffmpeg": ("ffmpeg", "抽帧、片头片尾字幕段抽取",
               "安装 ffmpeg（winget install Gyan.FFmpeg 或官网下载）并把 bin 加入 PATH"),
    "mkvmerge": ("mkvmerge", "轨道表 JSON / 流复制重封装",
                 "安装 MKVToolNix（https://mkvtoolnix.download/），默认目录 C:\\Program Files\\MKVToolNix"),
    "mkvextract": ("mkvextract", "抽取字幕轨 / 附件封面 / 标签",
                   "安装 MKVToolNix（https://mkvtoolnix.download/）"),
    "mkvpropedit": ("mkvpropedit", "原位删除封面附件 / 容器 title（不重封装）",
                    "安装 MKVToolNix（https://mkvtoolnix.download/）"),
}


def tools(names):
    """返回 {逻辑名: 完整路径}；缺失的先打印安装提示并 sys.exit(1)。"""
    result = {}
    missing = []
    for n in names:
        exe, purpose, hint = TOOLS.get(n, (n, "", ""))
        p = find_tool(exe)
        if not p:
            missing.append((exe, purpose, hint))
        else:
            result[n] = p
    if missing:
        print("缺少必需工具：")
        for exe, purpose, hint in missing:
            print("  - %s（%s）" % (exe, purpose))
            if hint:
                print("      安装提示：%s" % hint)
        sys.exit(1)
    return result


# ========== 子进程执行 ==========

def run(cmd, timeout=7200, binary=False):
    """统一执行器：stdin 重定向到 DEVNULL，避免等待输入假死。

    binary=False 时 stdout/stderr 按 UTF-8 replace 解码返回字符串；
    binary=True 时返回原始 bytes。
    返回 (returncode, stdout, stderr)。
    """
    p = subprocess.run(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
    )
    if binary:
        return p.returncode, p.stdout, p.stderr
    return (p.returncode,
            p.stdout.decode("utf-8", "replace"),
            p.stderr.decode("utf-8", "replace"))


def json_cmd(cmd, timeout=120):
    """执行并解析 stdout JSON；失败抛带 stderr 尾部信息的 RuntimeError。"""
    rc, out, err = run(cmd, timeout=timeout)
    if rc != 0 or not out.strip():
        raise RuntimeError("命令失败 rc=%d: %s" % (rc, err[-400:]))
    import json
    return json.loads(out)
