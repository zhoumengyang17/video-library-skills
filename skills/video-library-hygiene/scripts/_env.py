# -*- coding: utf-8 -*-
r"""Portability helpers for the reference scripts in this directory.

No third-party dependencies. External tools are located via, in order:
  1. explicit environment variable (FFMPEG_PATH / FFPROBE_PATH / MKVMERGE_PATH / ...)
  2. PATH
  3. common install locations (Windows Program Files, WinGet Packages/Links, *nix bin dirs)

Library folders are never hardcoded. Set these environment variables before
running scripts that operate on a media library:

  VIDEO_LIBRARY_ROOT          main library root (required by most scripts)
  VIDEO_LIBRARY_BACKUP_ROOT   optional read-only backup root
  VIDEO_CLEAN_STAGING         staging directory for cross-drive remux (required by batch_clean_xdrive.py)

Examples (PowerShell):
  $env:VIDEO_LIBRARY_ROOT = 'D:\VideoLibrary'
  $env:FFMPEG_PATH = 'D:\Tools\ffmpeg\bin\ffmpeg.exe'
  python .\enumerate_v5.py
"""
import os
import shutil


def _program_files_dirs():
    seen = []
    for key in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432"):
        value = os.environ.get(key)
        if value and value not in seen:
            seen.append(value)
    return seen


def _iter_winget_package_files(name):
    """Yield candidate executables inside WinGet package folders (bounded scan)."""
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        return
    links = os.path.join(local, "Microsoft", "WinGet", "Links")
    yield os.path.join(links, name)
    if name.lower().endswith(".exe"):
        yield os.path.join(links, name)
    else:
        yield os.path.join(links, name + ".exe")
    packages = os.path.join(local, "Microsoft", "WinGet", "Packages")
    if not os.path.isdir(packages):
        return
    needle = "ffmpeg" if name.startswith(("ffmpeg", "ffprobe")) else name.split(".")[0].lower()
    try:
        entries = list(os.scandir(packages))
    except OSError:
        return
    for entry in entries:
        if needle not in entry.name.lower() or not entry.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(entry.path):
            rel_depth = dirpath[len(entry.path):].count(os.sep)
            if rel_depth >= 4:
                dirnames[:] = []
            for filename in filenames:
                if filename.lower() == name.lower() or filename.lower() == (name + ".exe").lower():
                    yield os.path.join(dirpath, filename)


def find_tool(name, env_var=None):
    """Return an absolute executable path for *name*, or None if not found."""
    env_var = env_var or (name.replace("-", "_").upper() + "_PATH")
    configured = os.environ.get(env_var)
    if configured:
        if os.path.isfile(configured):
            return os.path.abspath(configured)
        resolved = shutil.which(configured)
        if resolved:
            return resolved

    exe = name if os.name != "nt" or name.lower().endswith(".exe") else name + ".exe"
    for candidate in (name, exe):
        resolved = shutil.which(candidate)
        if resolved:
            return resolved

    direct_candidates = []
    if name.startswith(("ffmpeg", "ffprobe")):
        for base in _program_files_dirs():
            direct_candidates.append(os.path.join(base, "ffmpeg", "bin"))
        direct_candidates += ["/usr/bin", "/usr/local/bin", "/opt/homebrew/bin"]
        direct_candidates += list(_iter_winget_package_files(name))
    elif name.startswith("mkv"):
        for base in _program_files_dirs():
            direct_candidates.append(os.path.join(base, "MKVToolNix"))
        direct_candidates += ["/usr/bin", "/usr/local/bin", "/opt/homebrew/bin"]

    for candidate in direct_candidates:
        if os.path.isfile(candidate) and os.path.basename(candidate).lower() == exe.lower():
            return candidate
        if os.path.isdir(candidate):
            for filename in (name, exe):
                path = os.path.join(candidate, filename)
                if os.path.isfile(path):
                    return path
    return None


def tool(name, env_var=None):
    """Like find_tool(), but exit with a clear hint when the tool is missing."""
    path = find_tool(name, env_var)
    if path:
        return path
    env_var = env_var or (name.replace("-", "_").upper() + "_PATH")
    raise SystemExit(
        f"缺少外部工具 {name!r}。请安装并在 PATH 中可用，或设置环境变量 {env_var} "
        f"指向可执行文件（例如 PowerShell: $env:{env_var}='D:\\Tools\\{name}.exe'）。"
    )


def env_dir(var="VIDEO_LIBRARY_ROOT", required=True):
    """Read a directory path from an environment variable (never hardcoded)."""
    value = os.environ.get(var)
    if not value:
        if required:
            raise SystemExit(
                f"请设置环境变量 {var} 指向目录（例如 PowerShell: $env:{var}='D:\\VideoLibrary'；"
                f"bash: export {var}=/media/library）。"
            )
        return None
    value = os.path.abspath(os.path.expanduser(value))
    if required and not os.path.isdir(value):
        raise SystemExit(f"环境变量 {var} 指向的目录不存在: {value}")
    return value.rstrip("\\/")


def long_path(path):
    """Add the Windows extended-length prefix when needed; no-op elsewhere."""
    if not path:
        return path
    if os.name == "nt":
        path = os.path.abspath(path)
        if path.startswith(("\\\\?\\", "\\\\.\\")):
            return path
        if path.startswith("\\\\"):
            return "\\\\?\\UNC\\" + path[2:]
        return "\\\\?\\" + path
    return path