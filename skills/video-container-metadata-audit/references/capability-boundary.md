# Capability Boundary Statement

This document truthfully states **what this skill can do, cannot do, and which conclusions need manual fallback**.
Conclusions in any audit report must not exceed the coverage declared here; for objects marked "not covered / needs manual work" in this document, the report must explicitly say so and never imply they were checked.

- Basis: current script snapshot and real tests on Windows + Python 3.13 + ffmpeg 9.0.2 + MKVToolNix;
- Last updated: 2026-11-03;
- This document describes the **real capabilities after the refactor fixes**. Historical silent-miss defects are fixed; fixes are listed in section 6.

---

## 1. Coverage overview

| Audit target | Covered? | How covered and limits |
|---|---|---|
| Container format tags | covered | only ffprobe-readable fields; case-insensitive during analysis |
| Track tags (title/language/custom keys) | covered | video/audio/subtitle/attachment streams all scanned |
| Chapters | covered | chapter title text, located by array pos, id kept |
| MKV attachments | covered | fonts auto-exempted; image attachments extractable |
| Embedded cover attached_pic | covered | full `covers_survey` registration at stream level; dedicated script extracts images; manual Read confirmation required |
| Filename promo marks | covered (separate ledger) | not part of the container layer; conclusions kept separate |
| Text subtitles in MKV (ASS/SSA/SRT) | covered (extension stage) | full for small files, head+tail for large files, coverage explicitly marked |
| MP4 mov_text / WebVTT text subtitles | covered (transcode / same-format path) | see section 4; no more silent misses |
| PGS bitmap subtitles | not covered | needs OCR; count only |
| Cleanup of ads inside subtitle tracks | MKV only | stream-copy remux; output can only be MKV |
| Container tag / cover cleanup | MKV only | mkvpropedit in-place edits |
| Ads/watermarks/QR codes inside the picture | not covered | needs frame sampling + OCR/QR detection, separate task |
| External subtitles/.nfo etc. standalone files | not covered | not a video container; scope must be agreed separately |
| Hidden data streams / unusual streams | not routinely scanned | scanned only on specific suspicion |

---

## 2. Container format support matrix

### 2.1 Enumeration scope vs verification scope

`enumerate_videos.py` separates the 23 video extensions `VIDEO_EXTS` from disc images `DISC_EXTS` (.iso). Each record carries `kind=video/disc_image`; outputs `video_count`, `disc_count`, `count`. Containers verified in real use: `mp4, mkv, ts, flv, avi, rmvb`; for the remaining extensions (m2ts, mov, wmv, webm, mpg, vob, ogv, mxf, divx etc.), even if enumerated and probed, conclusions should be marked "not verified on a comparable library, needs manual spot-check".

### 2.2 About `.iso`

`.iso` is a disc image, not a video file; it goes into its own "DiscImage" sheet:

- Normal Blu-ray/DVD images usually cannot be read by ffprobe directly — **this does not mean the file is damaged**; they need mounting;
- For files where ffprobe fails and the suffix chain contains `.iso` (e.g. `.iso.mp4`), recommend renaming back to `.iso` and mounting to verify;
- For >20GB files that cannot be recognized, always mark "needs manual confirmation" — **never change the extension directly**.

### 2.3 Probe failures keep structured reasons

`probe_all.py` failure rows carry `error_detail`; `reason` distinguishes:

| reason | Meaning |
|---|---|
| `timeout` | single file exceeded 120s |
| `nonzero_rc` | ffprobe returned non-zero, with returncode, stderr_tail |
| `empty_output` | return code 0 but no stdout |
| `json_error` | output could not be parsed as JSON |
| `os_error` | process-level error (permissions/path etc.) |

Windows long-path retries carry `tried_long_path`. Therefore the standard wording for failed files in reports is **"ffprobe cannot recognize, needs manual confirmation"**, optionally citing the specific reason — never write "damaged" directly.

---

## 3. Container-layer audit boundary

### 3.1 Container layer only

The main flow reads container header info only — **no decoding, no picture scanning**. The container layer includes and only includes: container tags, track tags, chapters, attachments, embedded covers. Anything ffprobe cannot read is out of scope.

### 3.2 Technical-field exemption

Technical fields such as `encoder=libebml/Lavf/HandBrake`, `creation_time`, `BPS`, `DURATION`, `_STATISTICS_*` are not classified by default (full list in `triage-rules.md` section 6). The exemption applies to "pure tool names / technical values"; if the same field contains a URL or contact info, it still participates in judgement.

### 3.3 Full cover survey + image confirmation

- `classify_findings.py` registers all covers/image attachments into `_meta.covers_survey` at **stream level**, not relying on extra_tags existing — fixes the miss when MP4 attached_pic has no tags;
- Only covers whose filename hits strong promo signals go into `covers_to_check` and are auto-listed as class A candidates; ordinary-filename covers (cover.jpg etc.) stay in the survey and **need manual spot-checks of suspicious directories — the script does not judge automatically**;
- Extraction split: attached_pic via `extract_attached_pics.py` (ffmpeg), MKV attachments via `extract_covers.py` (mkvextract); both compute md5 dedupe and output paths go through `ensure_unique_path` to avoid name collisions; extracted images must be confirmed with Read — only an ad picture counts as class A.

### 3.4 Garbled marks covered

`GARBLED_RE` hits three kinds: 锟斤拷, consecutive U+FFFD replacement chars, high-bit Latin mojibake sequences. Hits go to B_credit as source marks, fixing the historical zero-detection of "锟斤拷 at the end". Normal Chinese and single café etc. do not false-hit.

---

## 4. Subtitle-related boundaries (key)

### 4.1 Text subtitles: extraction path chosen by codec

| Subtitle codec | Common container | Extraction path |
|---|---|---|
| ass / ssa | MKV | stream copy to .ass, auditable and cleanable |
| subrip | MKV | stream copy to .srt |
| webvtt | WebM/MP4 etc. | stream copy to .vtt (same format) |
| mov_text | MP4/MOV | **cannot stream copy — transcode to .srt, mark `transcoded=True`, for audit reading only** |

Historical defect (`-c:s copy` to .srt made ffmpeg report `Unsupported subtitles codec`, left a 0-byte file, scan read zero lines, log still said ok — a silent miss) is fixed:

- The extraction table `OUTPUT_SPEC` decides copy/transcode and target format by codec;
- Any command with rc≠0 raises immediately; empty or missing output raises immediately — no more "0 bytes + ok".

### 4.2 Coverage explicitly marked

- Small files (default <25GB) extracted in full, log `coverage=full`;
- Large files extract only the first 120s + last 900s, log `coverage=headtail`, **the middle is not covered**; conclusion wording should be "no referral found in head/tail; middle not covered";
- When duration dur≤0, raise an error directly — no fallback to a full extraction without `-t`.

### 4.3 PGS bitmap subtitles

`hdmv_pgs_subtitle` is an image track; text-scan scripts cannot read it. Only count tracks and files and state "not OCR'd" — never conclude anything about ads inside.

### 4.4 External subtitles

External `.srt/.ass/.ssa` etc. are not video containers; this skill does not read or scan them. When the user asks for "the whole media library", external subtitles and `.nfo` must be listed as a separate scope to be agreed.

---

## 5. Cleanup capability boundaries

### 5.1 Cleanup tools support MKV only

- `mkvpropedit` (in-place tag edit / attachment delete) and `mkvmerge` (stream-copy remux) only handle Matroska; there is **no lossless tool** for tag/subtitle cleanup in MP4 etc.; non-MKV input errors out directly;
- `mkvmerge` output can only be MKV. If subtitle cleanup is done on an original MP4, the output container becomes MKV and cannot keep the `.mp4` filename — confirm with the user before delivery;
- Subtitle cleanup never re-encodes audio/video (stream copy); "lossless" refers to the audio/video streams themselves.

### 5.2 All seven disposition flags + track-level tags preserved

When external cleaned tracks are re-attached, write back all seven flags (`DISPOSITION_FLAGS`): default, forced, hearing_impaired, visual_impaired, descriptions, original, commentary; track-level tags are extracted via `mkvextract tags`, split by TrackUID with ElementTree, then written back with `--tags`. Fixes the historical loss where only language/title/default/forced were written back.

### 5.3 Backup strategy and space needs

- Subtitle cleanup (`sub_clean.py`): same-volume rename backup, no extra space;
- Container cleanup (`clean_container_tags.py`): `copy2` real copy; before backup check free space with `disk_usage` ≥ original file size, error out if insufficient;
- Both backups refuse to overwrite an existing backup; backups are kept until the user confirms playback per file.

### 5.4 Post-cleanup reconciliation

`verify_lossless.py` aligns by **fingerprint matching in two passes** (same position + same fingerprint first, then global same-fingerprint search), comparing duration, stream fingerprints including disposition, (optional) packet counts, subtitle event counts, residual ads. Fixes the historical misalignment of hard zip-position alignment after middle tracks were removed. Non-MKV automatically skips event reconciliation (mkvextract supports MKV only) and states so.

---

## 6. Historical silent-failure defects and their fixes

| # | Historical defect | Fix | Current status |
|---|---|---|---|
| 1 | mov_text/WebVTT copied to .srt → 0-byte silent miss | OUTPUT_SPEC routes by codec, mov_text transcodes, rc/empty-output checks | fixed, e2e tested |
| 2 | Calling mkvextract on non-MKV errored, output missing | container check; non-MKV goes ffmpeg or errors out | fixed |
| 3 | Large file dur=0 made the tail lack `-t`, abnormal behavior | dur≤0 errors out directly | fixed |
| 4 | Ad covers with ordinary filenames not in the check list | stream-level full covers_survey | fixed (manual spot-check still required) |
| 5 | No rule for garbled chapter marks | GARBLED_RE → B_credit | fixed, unit tested |
| 6 | safe_name truncation collided, evidence mismatched | ensure_unique_path adds source hash | fixed, unit tested |
| 7 | mkvmerge misused -y (actually --sync) → rc=2 | pre-delete output, never pass -y/--yes | fixed, MKV tested |
| 8 | Failures collapsed into uninformative probe_failed | structured error_detail | fixed |

---

## 7. Filenames and container layer are separate ledgers

Official accounts, cloud drives, Weibo and URL marks in filenames **are not container-layer conclusions**:

- Promo marks in the filename ≠ ads inside the container, and vice versa;
- The two result sets live in the "FilenameMarks" sheet and the A/B/C sheets separately, each counted deduped by file;
- Reports must not use filename-mark counts as the count of container-layer findings.

---

## 8. Boundary statement required in every report (template)

When delivering an audit report, the "Notes" sheet and the end of the body should include the following wording, trimmed to actual scope:

> This audit covers the video container layer: container tags, track tags, chapters, attachments and embedded covers (cover conclusions are based on actual extracted images), with filename promo marks and disc images counted separately.
>
> The following are outside this audit's coverage:
> 1. Ads, watermarks and QR codes inside the picture (need frame sampling OCR/QR detection);
> 2. Text inside PGS bitmap subtitles (needs OCR); only counts are reported this time;
> 3. Large files marked headtail were sampled only for the first 120 seconds and last 900 seconds; the middle is not covered;
> 4. External subtitles, .nfo and other non-video-container files are not included;
> 5. Files ffprobe cannot recognize are marked "needs manual confirmation" (with error_detail), not directly judged damaged;
> 6. mov_text subtitles were audited after transcoding; the transcoded output is for reading only and not used for lossless cleanup.
>
> For any file cleaned, audio/video streams were stream-copied without re-encoding; all seven disposition flags and track-level tags were written back; backups are deleted only after the user confirms playback is fine.