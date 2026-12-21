# Contributing to Video Library Skills

Thanks for improving the collection! Bug reports, portability fixes, new audit patterns and documentation improvements are welcome.

## Before you start

- Read the relevant `skills/<name>/SKILL.md` and its `references/` first; keep changes consistent with the skill's workflow and safety rules.
- Open an issue for larger changes so the scope can be agreed before implementation.
- **Never include personal file paths, account names, cookies, tokens, or copyrighted media** in issues, tests, examples, screenshots or commits. Use `D:\VideoLibrary` or `/media/library` as placeholders.

## Development setup

Requirements: Python 3.10+, optionally ffmpeg/ffprobe and MKVToolNix for the external-tool smoke tests.

```bash
git clone https://github.com/zhoumengyang17/video-library-skills.git
cd video-library-skills
python -m pip install -r skills/video-container-metadata-audit/requirements.txt
```

Run the test suites:

```bash
python -m unittest discover -s skills/video-container-metadata-audit/tests -v
python -m unittest discover -s tests -v
```

The end-to-end smoke tests skip automatically when ffmpeg or MKVToolNix is not installed. CI runs both suites on Linux and Windows with Python 3.10 and 3.12.

## Design rules for skills and scripts

1. **Read-only first, dry-run before apply.** Rename/cleanup operations must preview by default and require an explicit apply flag to write changes.
2. **Lossless by default.** Stream-copy (`-c copy`, `mkvmerge`) — never silently re-encode.
3. **Portable paths.** Do not hard-code library roots, user home directories, WinGet package hashes or machine-specific tool paths. Use the `_env.py` helpers (`VIDEO_LIBRARY_ROOT`, `FFMPEG_PATH`, `MKVMERGE_PATH`, etc.) or auto-detection through `PATH` / standard locations.
4. **PowerShell encoding.** Chinese `.ps1` files must be saved as UTF-8 **with BOM** for Windows PowerShell 5.1 compatibility.
5. **Traceable results.** Tie findings to file × location × original text; leave uncertain cases for human review.
6. **Bilingual docs.** Update both `README.md` and `README.zh-CN.md` when installation, requirements or public usage change.

## Pull requests

- Keep commits focused and explain *why* in the PR description.
- Update `skills/<name>/SKILL.md` and its references when behavior changes.
- Make sure `git diff --check` is clean and no generated caches (`__pycache__`, `output/`) are staged.
- By contributing, you agree that your contribution is licensed under the MIT License.
