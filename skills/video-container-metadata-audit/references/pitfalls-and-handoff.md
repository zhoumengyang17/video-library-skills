# Handover Notes: Full Pitfall Log from a 14665-File Video Library Audit

This is the "handover file" of a real task, recording in chronological order all attempts, failure scenes, verbatim errors, solution paths and final conclusions. Read this first on similar tasks to avoid the pitfalls already hit.

> Task: audit `D:\VideoLibrary` — all "container-layer content and metadata unrelated to the video content or promotional", and list source data for all files.
> Environment: local Windows, PowerShell 5, Python 3.13, ffprobe 9.0.2 (gyan.dev build), 12-way parallel.
> Results: 14665 video files, full scan in 413 seconds; found container-layer referral 34, unrelated URLs 130, unrelated credits deduped by file 1256 (1264 sheet rows), abnormal files 6; plus thousands of filename promo marks. These are historical library numbers; new tasks trust the current read-back.

---

## 1. The final working path (do this if starting over)

1. `enumerate_videos.py` (Python `os.walk` + Windows `\\?\` long paths) → `video_paths.json`; 23 video extensions and .iso images separated
2. `sample_probe.py` stratified sampling with full ffprobe; inspect tag keys/stream titles/chapters to establish patterns
3. `probe_all.py` parallel ffprobe (default `min(12,cpu)` workers, `--workers` configurable, incremental by default, `--force` overrides), long-path retry on failure, structured `error_detail`, results to JSONL
4. `classify_findings.py` five-layer seven-class scan (incl. full cover survey covers_survey) → findings.json
5. `extract_attached_pics.py` / `extract_covers.py` extract covers and actually view with Read (run large files in background)
6. `build_report_xlsx.py` generate the multi-sheet xlsx (9 base + 2 optional) → openpyxl read-back row assertion → lark-cli import to Lark → +workbook-info read-back
7. After changes run `python -m unittest discover -s tests` smoke regression

## 2. Timeline and the full pitfall story

### Stage 0: enumeration — three consecutive failures

**Attempt 1: `Get-ChildItem -Recurse | Format-Table`**
- Result: tens of thousands of lines truncated by the platform, and errors on deep directories:
  `Get-ChildItem : 未能找到路径"D:\VideoLibrary\动画&动漫\洛洛历险记(2009)"的一部分。 DirectoryNotFoundException`
- This is the **Windows 260-character long path limit**: deep paths with long filenames (full-season episodes + release naming) are skipped by `Get-ChildItem`, causing incomplete enumeration (fatal: missed files).

**Attempt 2: download the truncated output**
- The platform suggested downloading the full result with curl; running `curl -L 'https://...' -o file` in PowerShell errored:
  `Invoke-WebRequest : 找不到与参数名称"L"匹配的参数`
- **Pitfall: PowerShell's `curl` is an alias for `Invoke-WebRequest`, not real curl**. Fix: use `curl.exe`.
- Downloaded 2.5MB of raw output, but robocopy/Format-Table output still had encoding issues (see Attempt 4); this path was not worth finishing.

**Attempt 3: `Get-ChildItem | Out-File` still reported long-path errors**, and the output file had 0 lines.

**Attempt 4: `robocopy <src> <dummy> /L /S /FP` enumeration**
- robocopy handles long paths (`/L` list only, `/XJ` skip junctions); listed 16281 lines; note this is robocopy's **output line count (incl. directory entries, summary lines), not just files** — different semantics from the 15602 files Python enumerated, do not compare directly;
- But the output is **OEM code page (GBK/936)**; after `Out-File -Encoding utf8` all Chinese was mojibake; PowerShell's capture of native stdout encoding is unreliable.

**Final solution: Python enumeration**
```python
import os
for root, dirs, files in os.walk("\\\\?\\" + ROOT):  # Windows long-path prefix
    ...
```
- Python 3.6+ handles Unicode correctly on Windows; the `\\?\` prefix bypasses MAX_PATH;
- Count extension distribution (mp4 9769 / mkv 4713 / ts 128 / flv 52 / avi 2 / rmvb 1, plus jpg/nfo/srt/ass etc. non-video); filter 14665 videos by extension whitelist.

**Lesson**: enumerate large numbers of deep-directory files on Windows with Python + `\\?\` directly — don't retry PowerShell cmdlets.

### Stage 1: sample probe — decided all later judgements

- Random samples from root movies + each extension, full `ffprobe -show_format -show_streams -show_chapters`.
- The value of sampling (proved crucial afterwards):
  - FLV has `creator=http://www.iqiyi.com` (platform mark);
  - RMVB has `HomeWeb=http://redcheek.net`, `Email=rick@redcheek.net` (tool author info);
  - MKV chapters contain `影片将尽，留住精彩` (platform retention line);
  - Stream titles contain `国语·杜比环绕声@448kbps` (the @ is bitrate — **avoided a later bare-@ misjudgement**);
  - `泰坦尼克号.mkv` has unreadable format (later proved 0 bytes);
  - Custom codenames like `_STATISTICS_WRITING_APP=mkvmerge ... ('OurTV Media Platform')`.
- **Lesson**: applying keywords without sampling misses patterns (chapter QQ numbers, cover QR codes) and causes misjudgements (@448kbps).

### Stage 2: full scan — parallel, long-path retry, JSONL

- First version single-process estimated 0.1–0.3s per file → >1 hour for 14665; changed to **12-process ProcessPoolExecutor, measured 413 seconds (~7 min)**.
- Key implementation:
  - Each worker runs ffprobe, timeout=120s, `-v quiet` for JSON only;
  - After normal-path failure retry once with the `\\?\` prefix (some very long paths only open with it);
  - Results appended line by line to JSONL via `as_completed`, printing progress and ETA every 500;
  - Slim records (format: format_name/duration/bit_rate/tags; stream: codec_type/name, language, title, disposition, attachment name, extra tags) to keep the result file small.
- **Pitfall: ffprobe returned empty format for 6 files** — don't retry as tool failure forever; record as "unrecognizable" for Stage 4 judgement with size/suffix (see Stage 5).

### Stage 3: analysis — took four rounds to cover everything

**Round 1: tag key distribution + URL regex**
- Count all format tag key occurrences: title 935, copyright 933, comment 720, description 55, creator 52, email/homeweb 1 each.
- URL regex (http|www|domain suffixes) pulled 132 files; deduped values include iqiyi, aliyun, MP4Box, yydshd, redcheek, olympics.
- **Pitfall: key case is inconsistent**. `movie/encoder` counted 77 but exact-key lookup returned 0 — the real key is `MOVIE/ENCODER`/`Muxer`; all tag lookups must be case-insensitive.

**Round 2: distinct values of title/copyright/comment/description**
- `copyright=HDCTV` (720) + `comment=HDCTV original works.` (720) appear in pairs;
- `description=Packed by Bilibili XCoder v2.0.2` (54);
- Titles are mostly normal film names (Naruto, Frozen Planet), but also release-group suffixes `-FGT`, `by.Wall-E@beAst`, `[CR]`, `-年糕`.

**Round 3: stream titles, extra_tags, attachments, abnormal tracks**
- Stream titles dug out all producer credits: `Xeon晚生` (138 pairs), `BDrip By 晨曦@CXRAW` (102), `DBD字幕组制作` (61), `黑暗路基艾尔制作` (52), `台配国语（花田剪辑）` (68).
- **Pitfall: cover images are not in attachment streams**. First counting JPEG attachments by `codec_type=attachment` returned empty, yet extra_tags had 667 `mimetype=image/jpeg`. On review these are **video streams with disposition=attached_pic**, whose `filename`/`mimetype` are in their extra_tags. Check both.
- Attachment fonts ttf/otf/ttc 4400+ are normal subtitle dependencies; `image/jpeg` covers 1556 attached_pic need source-based spot checks.
- The key finding: cover filename **`年糕QQ1347486579.jpg`** (11 occurrences).

**Round 4: Chinese keywords + chapters + filenames**
- Keyword scan (公众号/微信/QQ群/关注/扫码/百度云/微博/网址 etc.) found:
  - `QQ群1077354721-年糕封装` (video-stream titles of 8 files);
  - chapter names `QQ:924282761` (21), `QQ:24282761` (1, one digit short — likely ripper typo) — **the chapter layer was missed by the first 3 rounds, found only by keyword scan**;
  - filename layer: `【更多资源关注公总号：感茨】` (1808+73), `【百度云盘下载】` (977), `微博@落拓江湖一狂人` (1832), `[www.susu09.com]` (103), `【bbs.yanxx.com】` (52), `【公众号：小谧蜂】` (32).
- Misjudgement records:
  - Bare `@` hit 906 files, almost all `@448kbps` bitrate marks — excluded after whitelisting;
  - `pan.` hit `...Birth.of.Japan...` (Japan, not a cloud drive);
  - "关注" hit the plot chapter name `祺贵人搬进碎玉轩 以博皇帝关注` (甄嬛传, plot not ad) — short Chinese words need context, never judge on the word alone.

### Stage 4: evidence verification — extract and confirm

- Filename `年糕QQ1347486579.jpg` alone is not a conclusion; must extract.
- Command: `ffmpeg -y -v quiet -i <mkv> -map 0:4 -frames:v 1 out.jpg`
- **Pitfall: for large REMUX (4K Blu-ray remux, tens of GB) the cover stream is at the end of the file**, ffmpeg sequential scan takes minutes; the 15s foreground timeout auto-moves it to background — poll and wait, don't assume failure.
- Extracted 3 images to compare:
  - 年糕 cover (怪物 E06) = **Tencent QQ channel QR ad**: "年糕的频道 A / 频道号 pd53024004 / 扫一扫二维码加入频道";
  - Batman trilogy covers = same QR code (3 files confirmed);
  - Control samples (三只狼, 猛禽小队) = normal posters/opening frames.
- Conclusion: embedded covers of 11 files were replaced with the same channel ad image.

### Stage 5: characterizing unrecognizable files

For the 6 files where ffprobe returned empty, don't just mark "damaged":

| File | Size | Basis |
|---|---|---|
| 泰坦尼克号.mkv | **0 bytes** | empty file |
| 环太平洋 ×2 | 89GB / 92GB | suffix `.iso.mp4`, filename mentions UHD Blu-ray, CMCT/CHDBits — a **Blu-ray ISO with changed extension**; rename back to `.iso` and mount |
| 猪猪侠 ×3 | 220–274MB | one name contains `.qsv.flv.mp4`; suspected **iQIYI QSV proprietary container** or remux leftover |

### Stage 6: delivery — openpyxl, Lark, read-back

- **Pitfall: openpyxl missing** in the environment → `ModuleNotFoundError: No module named 'openpyxl'` → `python -m pip install openpyxl`.
- At that time an 8-sheet workbook was generated (**current structure is 9 base sheets + 2 optional sheets, with "DiscImage" added, see deliverable-spec.md**). The old full table was 14665 rows × 21 columns with filters, frozen header, class colors.
- Read back with openpyxl to verify each sheet's row count and sampled content (old full table 14666 rows incl. header).
- **Lark import (Windows)**: must first `cd` to the xlsx directory and use a relative path `lark-cli sheets +workbook-import --file "./xxx.xlsx"`; absolute paths are rejected (lark-cli only accepts CWD-relative paths).
- After import, `+workbook-info` read-back; the 1264 rows on B_UnrelatedCredit are **sheet rows (one file with multiple hits occupies multiple rows)**, different from the 1256 by-file dedupe — not a contradiction.
- Local xlsx (1.79MB) delivered as an offline copy; the body carries an ECharts class-stat chart + class A file-by-file list.

## 3. Environment and tool pitfall quick reference

| Symptom / error | Cause | Fix |
|---|---|---|
| `Invoke-WebRequest: 找不到参数 L` | PowerShell curl is an alias | use `curl.exe` |
| `Get-ChildItem: 未能找到路径…的一部分` | path over 260 chars | Python `os.walk("\\\\?\\"+path)`, or robocopy |
| robocopy Chinese mojibake | output is GBK/OEM code page | don't rely on its output; enumerate in Python |
| tag key lookup returns empty | case inconsistent (ENCODER/Muxer) | case-insensitive lookup everywhere |
| cover count 0 but extra_tags has image/jpeg | covers are video streams attached_pic, not attachment | check codec_type=attachment and disposition=attached_pic both |
| bare @ misjudges 900+ | `@448kbps` bitrate mark | contact regex requires QQ/number/email context |
| `pan.` false-hits Japan | regex too wide | cloud-drive words need full domain context |
| ffmpeg cover extraction foreground timeout | cover stream at tail of large REMUX, sequential scan slow | run in background + poll |
| `ModuleNotFoundError: openpyxl` | not installed | `python -m pip install openpyxl` |
| lark-cli `--file` rejects absolute path | only accepts CWD-relative | cd to the file's directory, use `./xxx.xlsx` |
| running mkvmerge in PowerShell says unrecognized | MKVToolNix in `C:\Program Files\MKVToolNix`, not on PATH | full path, or detect via `_toolbox.find_tool` |
| `mkvmerge -y` reports invalid sync option rc=2 | -y is --sync, not overwrite confirm | pre-delete output, never pass -y/--yes, stdin=DEVNULL |
| mov_text stream-copy to .srt reports Unsupported codec | mov_text cannot copy to srt | transcode to srt with transcoded flag; rc/empty-output checks |
| seven-flag parameter names differ from assumptions | e.g. default is really `--default-track-flag` | trust `mkvmerge --help`, see 7.1 item 12 |
| tool output truncated | result too long | write local files (JSONL/UTF-8), then Read/Grep in chunks |
| PowerShell pipeline file output mojibake | PS5 defaults to UTF-16/BOM, re-encoding | always write files with Python `open(encoding='utf-8')` |
| don't chain with `&&` on Chinese Windows | PS syntax/encoding issues | write a .py script, or split into separate calls |

## 4. Performance baseline (historical, incl. large files on hard drives; order of magnitude only)

> Measured on the old library with 12 processes. The current default worker count is `min(12, logical CPU count)` and `--workers` is adjustable, incremental by default; actual timing depends on the current library.

- Enumerating 15602 files (Python file count, incl. non-video): seconds;
- Full ffprobe on 14665 videos: **413 seconds** (average 28/s; large REMUX drags the tail — first 3500 ~50s, last 3000 ~150s);
- Classification analysis: seconds;
- Extracting 3 REMUX covers: ~1–3 minutes each (depends on file size and cover stream position);
- Generating the xlsx: ~10 seconds; Lark import (1.79MB): ~30 seconds.

## 5. Explicit boundaries and possible extensions

Covered this time: container tags, stream tags, chapters, attachments, embedded covers (spot-confirmed), filename marks.
**Explicitly not covered** (must be stated in the report; never imply everything was checked):
1. **Ads inside text subtitle tracks**: now covered by the extension stage (sub_survey.py → sub_text_audit.py → sub_clean.py, see `subtitle-audit-and-cleanup.md`); **PGS bitmap subtitles still need OCR — not covered**.
2. **Ads/watermarks/QR codes inside the picture**: need frame sampling + OCR/QR detection — costly, a separate task, not covered.
3. **External subtitles .srt/.ass and .nfo files**: not video containers, but in the same directories; if the user wants a "whole media library" audit, include them (nfo often carries source-site info).
4. `ffprobe -show_packets`-level hidden data streams (unusual data streams): no abnormal codec_type found this time (only video/audio/subtitle/attachment); scan if suspicious.

## 6. Delivery quality red lines (self-check list)

- [ ] Enumerated files, successful scans and failures reconcile; every failed file is characterized;
- [ ] Full table row count == enumerated videos (read-back assertion, not just file existence);
- [ ] Every class A entry points to a concrete file + concrete location + raw text; image evidence must be actually extracted;
- [ ] Cover/filename evidence and container-layer conclusions kept in separate ledgers;
- [ ] Class C kept (official links not judged as ads), with false-positive exclusion examples shown (@448kbps, plot chapter names);
- [ ] Report states uncovered scope (subtitle text, picture content);
- [ ] Lark read-back row counts after import; local xlsx opens with working filter/freeze/header.

---

## 7. Extension-stage pitfalls (subtitle text audit + lossless cleanup, from a 35-REMUX real task)

### 7.1 mkvmerge / mkvextract calls

1. **[CORRECTED] mkvmerge has no `-y` overwrite confirmation; `-y` is the short form of `--sync`**: the old doc's "the command must carry -y" was a wrong conclusion — measured `mkvmerge -y ...` reports "invalid sync option" rc=2, and this version has no `--yes` either. The correct approach: **pre-delete any same-name output file before running** (the script uses `ensure_unique_path`/explicit delete) so no overwrite prompt ever appears; and the unified runner `run()` fixes `stdin=subprocess.DEVNULL`, not inheriting parent stdin. This way it neither hangs at the overwrite prompt nor misuses -y.
2. **codec_id location**: in `mkvmerge -J` it is at `tracks[].properties.codec_id`; top-level `codec_id` is None; `S_TEXT/ASS`, `S_TEXT/SSA`, `S_TEXT/UTF8` are text tracks — skip the rest (PGS etc.).
3. **Output track ids are renumbered after remux**: after deleting/replacing tracks the output track ids renumber from 0; verification must align to the original tracks by `--track-order` **position**, not by original id, otherwise it falsely reports "track anomaly".
4. **Slow track extraction on large REMUX is normal**: with sparse cue indexes mkvextract scans the whole file sequentially (several minutes for tens of GB of 4K); running several ffmpeg/mkvextract in parallel on a hard drive causes I/O contention and "looks frozen" — finish stale background tasks first before resuming; write progress to JSONL for checkpoint resume.
5. **Don't confuse the tools**: `mkvpropedit` edits container metadata in place (cover attachments, container title) without remux or touching streams — fast; `mkvmerge` stream-copy remux is for subtitle event-level edits, reads+writes the whole file — slow. Prefer mkvpropedit for container credits.

### 7.2 Units and size reconciliation

6. **GiB / GB misreading**: PowerShell `/1GB` is 2^30 (GiB), list sizes use `/1e9` (decimal GB); deleting a few text subtitle lines shrinks the output by only a few KB, and remux headers introduce small byte differences too. **Small size changes ≠ lost streams**; hard evidence is `ffprobe -count_packets` per-stream packet equality + same duration + same stream fingerprints (verify_lossless.py).
7. **Exclude system directories first**: `$Recycle.Bin`, `System Volume Information` hold old versions/deleted copies; mixing them in causes "auditing recycle-bin files" and inflated sizes; drop with filter_system_dirs.py and keep a trace in system_dirs_excluded.json.

### 7.3 Subtitle text judgement and cleaning

8. **Wide word lists cannot be a deletion list**: wide words like "频道/资源/老/关注/网址" hit dialogue and fictional media names; must converge with strong signatures (long QQ numbers, `封装：老K`, `lapum/canal telegram/t.me`). Kept classes: fictional sites in the film (TheDailyBugle.net), dialogue ("change the station"), fansub credits (翻译/校对/时间轴/后期/片源).
9. **ASS cleaning deletes only `Dialogue:` lines**, keeping `[Script Info]`, `[V4+ Styles]`, the `[Events]` header and styles; a `\N` line break inside one Dialogue is one event, matched as the whole text.
10. **SRT must be renumbered after cleaning**; split blocks by blank lines, decide block boundaries by index line + timeline line + text lines.
11. **Whole-track deletion condition**: event count is 0 after cleaning (the whole track is only ads, e.g. the forced-default Telegram SRT); tracks with feature subtitles only delete ad events, never the whole track.
12. **All seven flags + track-level tags written back**: when remuxing replacement tracks, besides `--language / --track-name`, write back the seven disposition flags item by item; exact parameter names per `mkvmerge --help` (default is not --default-track):

    | Flag | mkvmerge parameter | -J JSON attribute |
    |---|---|---|
    | default | `--default-track-flag` | default_track |
    | forced | `--forced-display-flag` | forced_track |
    | hearing_impaired | `--hearing-impaired-flag` | flag_hearing_impaired |
    | visual_impaired | `--visual-impaired-flag` | flag_visual_impaired |
    | descriptions | `--text-descriptions-flag` | flag_text_descriptions |
    | original | `--original-flag` | flag_original |
    | commentary | `--commentary-flag` | flag_commentary |

    When a flag is unset the field may be absent in -J; read it as missing. Track-level tags are extracted via mkvextract, split by TrackUID with ElementTree, and written back with `--tags`.
13. **Python stdout double-wrapping error**: if a module wraps `sys.stdout` in a TextIOWrapper at import time, the calling module must not wrap it a second time, otherwise after the underlying buffer closes, printing raises `I/O operation on closed file`.

### 7.4 Backup and safety net

14. The backup root keeps the original relative directory structure; same-volume `move` is a rename — instant, no extra space; refuse to overwrite an existing backup (preventing a second cleanup from overwriting a clean output); keep backups until the user confirms playback per file; rollback = move the backup back over the output.
15. Write JSONL records before and after each cleanup (deleted events, dropped tracks, track count before/after, duration, backup path); the delivered Excel "CleanupLog" sheet cites them directly — never write numbers from memory afterwards.