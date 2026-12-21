---
name: video-container-metadata-audit
license: MIT
description: >-
  Batch-audit the container-layer content and metadata of video files
  (mkv/mp4/ts/m2ts/flv/avi/rmvb/mov etc.): find source marks unrelated to the
  feature, ripper/fansub-group credits, referral content (QQ numbers/groups,
  official accounts, URLs, QR codes), abnormal tracks and attachments, and
  output a full source-data workbook; optionally audit and losslessly clean
  subtitle-track text ads (mkvpropedit removes cover credits, mkvmerge
  stream-copy deletes ad events without re-encoding). Use when the user asks to
  check container tags, chapters, track titles, embedded covers or attachments
  of videos in a library, enumerate content-unrelated/promo/embedded information
  inside videos, audit or remove referral end cards and ads in subtitle tracks,
  or list metadata for all video files. Keywords: video metadata, container
  layer, ffprobe, container tags, referral ads, release group, fansub group,
  embedded cover, chapters, subtitle ads, lossless cleanup, mkvmerge,
  mkvpropedit.
compatibility: >-
  Python 3.10+ with ffprobe and MKVToolNix (mkvmerge, mkvextract,
  mkvpropedit) on PATH; openpyxl for the xlsx workbook (pip install -r
  requirements.txt).
---

# Video Container Metadata Audit

Scan a video directory end to end, enumerate container-level metadata for every video file and disc image, list "source/credit marks unrelated to the feature" and "referral/promo content" file by file and location by location, and deliver a filterable full workbook.

## 1. Task boundary (state clearly before starting)

The container layer includes, and only includes, the following (readable directly by ffprobe):

| Level | Content | How to check |
|---|---|---|
| Container tags | format tags: title, copyright, comment, description, encoder, creator, muxer, custom keys | `-show_format` |
| Track tags | title, language, custom keys of each video/audio/subtitle stream | `-show_streams` |
| Chapters | chapter title | `-show_chapters` |
| Attachments | MKV attachment (fonts are normal; images/others need verification) | `-show_streams` where codec_type=attachment |
| Embedded covers | mjpeg/png video stream with disposition=attached_pic (**may be replaced with an ad image — must extract and verify**) | `-show_streams` + ffmpeg frame extraction |

**Optional extensions (enable when the user asks to "check inside subtitles too / clean the ads", see `references/subtitle-audit-and-cleanup.md`)**:
- **Text inside text subtitle tracks** (ASS/SRT/SSA/mov_text/webvtt): extract text and scan for referral cards line by line, then delete events losslessly via stream-copy remux;
- **Container-layer cleanup**: mkvpropedit removes suspicious cover attachments and container title credits in place.

**Always out of scope (state the boundary in the report; never imply it was checked)**:
- Text inside PGS bitmap subtitles (`hdmv_pgs_subtitle`): needs OCR;
- Ads/watermarks/QR codes inside the picture: needs frame sampling + OCR / QR detection;
- External .srt/.ass/.nfo: not a video container — negotiate separately when the user asks for "the whole media library".

Filenames are not part of the container layer, but filename referral marks are extremely common and must be tallied and tabulated separately — never mixed into container-layer findings.

The complete capability and limitations (container support matrix, residual boundaries) are defined by `references/capability-boundary.md`; report conclusions must not exceed its declared scope.

## 2. Standard workflow (six main steps + two optional extension stages)

### Step 1 Enumerate all videos and disc images

Use `scripts/enumerate_videos.py <root> [workdir]` directly; do not use PowerShell `Get-ChildItem -Recurse` (on Chinese Windows it reports "could not find part of the path" on long paths, see `references/pitfalls-and-handoff.md`).

- Enumeration uses Python `os.walk`; on Windows prefix the root with `\\?\` for long paths (not on Linux/macOS);
- `VIDEO_EXTS` has 23 video extensions: mkv/mp4/m4v/ts/m2ts/mts/avi/mov/wmv/flv/webm/mpg/mpeg/vob/ogv/rmvb/rm/asf/f4v/3gp/mxf/divx;
- `.iso` is no longer counted as video; mark it separately with `DISC_EXTS` as `kind=disc_image`; every record carries `kind=video/disc_image`;
- Output `video_paths.json` (with `video_count`, `disc_count`, `count`) and the extension distribution; **report the total file count before deciding the scan strategy**.

### Step 2 Stratified sample probe, decide the judgement pattern

Do not go straight to a full scan or keyword matching. Use `scripts/sample_probe.py [workdir] [--n 25]` for automatic stratified sampling:
- Round-robin across "(extension, top-level directory)" groups so different containers and top-level areas are all represented;
- Run a **complete, unfiltered** ffprobe on every sample; output `sample_probe/` and `sample_summary.json`;
- Inspect which tag keys, stream titles and chapter names actually occur per container; separate "technical fields" (encoder=libebml/Lavf/HandBrake, creation_time, BPS, DURATION, _STATISTICS_*, etc. are not ads) from "content-unrelated fields";
- Form the library-specific judgement pattern before the full probe.

### Step 3 Full parallel ffprobe

Run `scripts/probe_all.py [workdir] [--workers N] [--force]` (reads `video_paths.json`):
- Command: `ffprobe -v quiet -print_format json -show_format -show_streams -show_chapters <file>`;
- Uses `ProcessPoolExecutor`, default workers `min(12, logical CPU count)`, overridable with `--workers`; per-file timeout 120s;
- On normal-path failure (most likely a >260-char long path) automatically retry with the `\\?\` prefix; failed rows carry `tried_long_path`;
- Results are written line by line as **JSONL**; **incremental by default**: paths already in the JSONL are skipped, `--force` rescans everything;
- Failed rows keep structured `error_detail`: `reason` distinguishes timeout/nonzero_rc/empty_output/json_error/os_error, with returncode and stderr_tail — no more collapsing everything into an uninformative probe_failed;
- The simplify step keeps disposition completely; chapters carry both `id` and array position `pos`;
- Reads container headers only — no decoding, no full-file scan.

### Step 4 Layered analysis

Run `scripts/classify_findings.py [workdir]`; rules and keyword library in `references/triage-rules.md`. Scan five layers, none may be omitted:
1. all container tag key-values;
2. track title / language / extra_tags (`mimetype`, `filename` may appear in a video stream's extra_tags, not only in attachments);
3. chapter titles (QQ numbers are often placed in chapter names; locate by array `pos`, keep `id` too);
4. attachments and embedded covers (**register the full `covers_survey` list at stream level, not relying on extra_tags**; suspicious filenames go to `covers_to_check`, see Step 5);
5. filenames (regex-extract promo segments inside 【】, [], ［］; classify separately, not counted as container layer).

Seven fixed classes: **A referral/promo inside the container layer / B unrelated URL inside the container layer / B unrelated credit inside the container layer / C content-related official info / filename class / disc image / abnormal file**.

- **Keep class C** to avoid misclassifying official links as ads (e.g. olympics.com programme pages in Olympic files);
- Credits are split into strong credit `CREDIT_STRONG_RE` (pattern is itself a credit) and context pattern `CREDIT_CTX_RE` (ID + action word, flagged for review), solving false positives where an action word comes first ("making-of / editing art");
- Garbled text `GARBLED_RE` (锟斤拷, consecutive U+FFFD, high-bit Latin mojibake) goes to B_credit; fixes the historical zero-detection;
- Abnormality is judged by suffix chain `suffix_chain` instead of substring matching.

### Step 5 Evidence verification (cannot be skipped)

Two cover forms each have a dedicated script; extracted images must actually be viewed with Read — only visual confirmation makes a class A hit:
- **attached_pic video stream** (common in MP4/MOV, `disposition.attached_pic=1`): use `scripts/extract_attached_pics.py [workdir] [--only list.json] [--limit N]`; ffmpeg extracts a single frame, computes md5, outputs `attached_pics/` and a manifest; serial by default to avoid disk I/O contention on hard drives; a large REMUX cover stream may sit at the end of the file, per-file timeout 30 minutes;
- **MKV image attachments** (`codec_type=attachment`, image/*): use `scripts/extract_covers.py [workdir]` (mkvextract extracts attachments, md5 computed and deduped automatically) — do not use the ffmpeg path;
- All output paths go through `ensure_unique_path` so `safe_name` truncation cannot cause duplicate names and mismatched evidence;
- For files ffprobe "cannot recognize", combine `error_detail`, file size and suffix chain to determine the real form: 0-byte empty file, `.iso.mp4` (renamed Blu-ray ISO — should be renamed back to .iso and mounted), `.qsv` (iQIYI proprietary container); only for >20GB files with no suffix evidence, mark "needs manual confirmation" and do not change the extension directly.

### Step 6 Generate and deliver the workbook

Run `scripts/build_report_xlsx.py [workdir]` to generate a multi-sheet Excel (structure in `references/deliverable-spec.md`):
- Base sheets: Notes / A_Referral / B_UnrelatedURL / B_UnrelatedCredit / C_OfficialInfo / FilenameMarks / **DiscImage** / AbnormalFiles / FullSourceData;
- When a subtitle audit log exists, a "SubtitleAudit" sheet is generated automatically; when any cleanup log exists, a "CleanupLog" sheet is generated automatically (no manual assembly);
- Before delivery, read back with openpyxl and assert the "FullSourceData" row count == `count` in `video_paths.json` (including disc images);
- Deliver per the `sheet` skill: if the user has not forbidden online sheets, cd to the xlsx directory, `lark-cli sheets +workbook-import --file ./xxx.xlsx` to import into Lark / Feishu, then `+workbook-info` to read back and verify row counts of each sheet; deliver the local xlsx as an offline copy as well;
- The reply body must give: classification stats (file count per class), class A file-by-file list, class B summary by pattern, abnormal-file list, and boundary notes.

### Step 7 (optional) Subtitle text audit

Only when the user asks to check inside subtitles; full rules in `references/subtitle-audit-and-cleanup.md`.

1. `scripts/filter_system_dirs.py [workdir]` (optional): first drop old copies inside `$Recycle.Bin` and `System Volume Information` (atomic rewrite; warns about ordering if the probe already exists);
2. `scripts/sub_survey.py [workdir]`: split subtitle tracks into text (scannable) / PGS (bitmap, skipped), each with a `container` field;
3. `scripts/sub_text_audit.py [workdir] [--max-gb 25] [--head 120] [--tail 900]`:
   - Small MKV: full mkvextract extraction; large MKV: ffmpeg extracts the first 120s + last 900s, log `coverage=headtail` marks the middle as uncovered;
   - Non-MKV via ffmpeg: ass/ssa/subrip/webvtt stream-copied in the same format; **mov_text cannot be stream-copied — transcode to srt and mark `transcoded=True` (for audit reading only, not for lossless cleanup)**;
   - Any rc≠0 or empty output raises immediately — no silent misses from 0-byte files; wide-net candidates for A and credit B are written to `sub_audit_log.jsonl`;
4. **Strong-signature convergence**: wide-net candidates ≠ ads. `sub_clean.py manifest` uses `_toolbox.is_subtitle_ad` strong signatures (long QQ numbers, `封装：老K`, `lapum/canal telegram/t.me`) to filter the real ad list; fictional media names, dialogue lines and fansub credits are all kept (false-positive word list in `references/triage-rules.md` section 7). Non-MKV files are warned in the manifest as not eligible for lossless cleanup.

### Step 8 (optional) Lossless cleanup and reconciliation

Run after the user confirms the list; **never re-encode audio/video**.

| Target | Script | Method |
|---|---|---|
| Suspicious cover image attachments, container title credits | `scripts/clean_container_tags.py [workdir] [list.json] --backup/--no-backup` | MKV only; mkvpropedit edits in place, no remux; without a list it is a DRY RUN; confirm backup choice before executing; check equal free space before backing up |
| Ad events inside subtitle tracks | `scripts/sub_clean.py [workdir] manifest / one / batch / replace` | MKV only; mkvmerge stream-copy remux; ASS deletes Dialogue lines, SRT deletes blocks and renumbers; tracks that become empty are dropped entirely |

- **All seven disposition flags written back**: default/forced/hearing_impaired/visual_impaired/descriptions/original/commentary; track-level tags are extracted via mkvextract and written back by TrackUID using `--tags` — no longer only language/title/default/forced;
- **Backup notes (two paths)**: `sub_clean` does "back up original then replace" (same-volume rename, no extra space, refuses to overwrite an existing backup); `clean_container_tags` edits in place via mkvpropedit, and **the script asks before executing whether to back up** — "yes" copies the original to the backup root first (default `<source drive>:\_容器清理备份`, keeping relative directory structure), "no" edits without backup; in a non-interactive environment (stdin unavailable) the script makes no change, exits and prompts for `--backup/--no-backup`, so the orchestrator asks the user first and then calls with the flag;
- Reconcile each file with `scripts/verify_lossless.py <original> <output> [--packets] [--no-events]`: **streams are matched by fingerprint alignment (no more hard zip alignment)**; compare duration, stream fingerprints including disposition, (optional) per-stream packet counts, subtitle event count, residual ads = 0; non-MKV skips event reconciliation automatically and says so;
- Back up originals to the backup root (keeping relative directory structure); the user decides to delete backups after confirming playback per file;
- The delivered Excel automatically gains "SubtitleAudit" and "CleanupLog" sheets (rules in `references/deliverable-spec.md` section 8).

## 3. Classification at a glance (details in references/triage-rules.md)

- **A Referral/promo (inside the container layer)**: QQ numbers, QQ groups, channel QR codes or resource-site domains directly in covers/chapters/track titles.
- **B Unrelated URL/source**: platform marks (iqiyi.com etc.), transcoding services (aliyun Media Transcoding), tool-software credit URLs (MP4Box/FormatFactory/redcheek).
- **B Unrelated credit**: recording-group / fansub-group / ripper IDs (HDCTV, Bilibili XCoder, XX 字幕组, XX 制作, release group suffix), garbled marks, promo chapter names.
- **C Official info (not ads)**: official page links corresponding to the programme.
- **Filename class**: official accounts, Baidu cloud links, URLs, Weibo credits — **not part of the container layer**.
- **Disc image**: .iso needs mounting, not damage.
- **Abnormal file**: 0-byte, proprietary container, unrecognizable — needs manual confirmation.

## 4. Dependencies, tests and script index

### 4.1 External programs and Python dependencies

- External executables: ffmpeg/ffprobe (required for the main flow), MKVToolNix (mkvmerge/mkvextract/mkvpropedit, needed only for MKV extensions); `_toolbox` auto-detects them on PATH and common install directories, prints install hints and exits if missing;
- Python library dependencies in `requirements.txt`: only `build_report_xlsx.py` needs `openpyxl`; all other scripts use the standard library only; install with `python -m pip install -r requirements.txt`.

### 4.2 Smoke tests

unittest-based smoke tests under `tests/`, run:

```
python -m unittest discover -s tests -v
```

- `test_regex.py`: unified regexes, strong signatures, garbled text, path helpers (including historical false-positive counter-examples like @448kbps, Japan, pan.);
- `test_e2e.py`: end-to-end on an ffmpeg-synthesized MP4 (mov_text transcode, cover survey, incremental probe, non-MKV reconciliation skip); auto-skipped when ffmpeg is missing;
- `test_mkv.py`: MKV event-level cleanup; auto-skipped when MKVToolNix is missing (tests never install software on their own).

### 4.3 Script index

| Script | Purpose | Input → Output |
|---|---|---|
| `scripts/enumerate_videos.py` | Enumerate videos and disc images (with long-path handling) | root, workdir → `video_paths.json` |
| `scripts/sample_probe.py` | Stratified sample full ffprobe | → `sample_probe/`, `sample_summary.json` |
| `scripts/probe_all.py` | Parallel ffprobe (incremental, configurable workers) | → `probe_results.jsonl` |
| `scripts/classify_findings.py` | Five-layer seven-class classification scan | → `findings.json` + printed stats |
| `scripts/extract_attached_pics.py` | Extract attached_pic covers + md5 | → `attached_pics/`, manifest |
| `scripts/extract_covers.py` | Extract MKV image-attachment covers + md5 | → `covers/`, `covers_manifest.json` |
| `scripts/filter_system_dirs.py` | Drop old copies in Recycle Bin / system dirs | atomic rewrite of `video_paths.json` + log |
| `scripts/sub_survey.py` | Subtitle track survey: text vs PGS | → `sub_survey.json` |
| `scripts/sub_text_audit.py` | Wide-net text subtitle scan | → `sub_audit_log.jsonl` |
| `scripts/sub_clean.py` | Subtitle event-level stream-copy cleanup + backup/replace | four modes: `manifest/one/batch/replace` |
| `scripts/clean_container_tags.py` | mkvpropedit in-place cover/title removal | DRY RUN plan; execute → `cleanup_log.jsonl` |
| `scripts/verify_lossless.py` | Original vs output lossless reconciliation | exit code 0 = pass |
| `scripts/build_report_xlsx.py` | Generate the multi-sheet workbook (incl. optional sheets) | → `视频元数据审计总表.xlsx` |
| `scripts/_toolbox.py` | Path helpers, unified regexes, strong signatures, tool detection and runner | imported by the scripts above |

All intermediate artifacts land in the workdir; any step can be re-run on its own.

## 5. Reference documents

- `references/capability-boundary.md`: capability boundary statement — support matrix, per-container support, residual boundaries and report template; **conclusions must not exceed its declared scope**.
- `references/triage-rules.md`: full classification rules, keyword library, real hit cases, misjudgement boundaries (incl. section 7 subtitle text judgement) — **must read before writing classification logic**.
- `references/pitfalls-and-handoff.md`: real audit pitfalls + extension-stage calling pitfalls — **must read when running on Windows or when hitting errors**.
- `references/deliverable-spec.md`: Excel sheet structure, field semantics, Lark delivery and read-back verification checklist (incl. the two optional sheets SubtitleAudit / CleanupLog).
- `references/subtitle-audit-and-cleanup.md`: full flow of subtitle text audit and lossless cleanup, strong signatures and false-positive list, division of the two cleanup routes, reconciliation and backup rules — **must read before Steps 7/8**.