---
name: video-library-hygiene
license: MIT
description: >-
  Methodology for health checks, embedded-payload review, ad cleanup, redundancy
  cleanup and ledger delivery for large local video libraries. Use when the user
  needs: (1) enumeration, ffprobe, playback verification, unplayable files; (2)
  finding/removing ads, referral URLs, QQ/WeChat IDs, QR codes, promo text in
  container metadata, text/PGS subtitles, covers/attachments, burned-in
  watermarks, intro/outro narration; (3) ad removal without re-encoding (-c copy
  / mkvmerge); (4) inspecting non-video files for ads; (5) finding duplicates,
  AI 4K60 interpolation, old low-quality versions; redundant deletion, folder
  reorganization; (6) version comparison (REMUX/WEB-DL/x265), HDR tier,
  provenance, lossless mux of video + Cantonese/Mandarin audio + Chinese
  subtitles, missing-episode filling; (7) filename normalization, empty-folder
  cleanup; (8) studio classification and searchable HTML catalog; (9)
  inspection/cleanup ledger (xlsx). Keywords: video library, ad, duplicate,
  4K60, remux, HDR10+, Dolby Vision, mkvmerge.
compatibility: >-
  Windows PowerShell 7+ and Python 3.10+; ffmpeg/ffprobe and MKVToolNix
  (mkvmerge, mkvextract, mkvpropedit) on PATH; optional openpyxl (xlsx
  ledger), Pillow, numpy, opencv, easyocr, faster-whisper for
  OCR/audio/burned-QR scans.
---

# Video Library Hygiene

A closed-loop workflow for large local video libraries: **probe → enumerate → three-stage review → clean → non-video inspection → redundancy cleanup → multi-version comparison & merge → naming normalization → searchable catalog / ledger delivery**.
Core principle: **feature stays lossless, no re-encoding, verify before replace, everything traceable**.

## Three iron rules

1. **Read-only first**: the review stage is read-only on the media disk and writes results to the working directory; cleanup only after confirmation. Never declare a file dead from a single signal.
2. **Stream copy, no re-encoding**: cleanup always uses `-c copy` (ffmpeg) or mkvmerge; video/audio streams stay as-is, never transcode.
3. **Verify before replace**: a remuxed output must pass the full verification chain (below) before in-place replacement; on failure keep the original.

## Environment setup

- Tools: `ffmpeg` / `ffprobe` (Gyan full build), `mkvmerge` / `mkvextract` (MKVToolNix).
- First check actual tool paths, free space on each drive, and whether a backup exists; these decide whether cleanup uses a same-drive or cross-drive pipeline.
- **Very long paths**: on Windows always add the `\\?\` prefix (Python literal `"\\\\?\\"`).
- Hard drives are sequential: heavy sequential-read tasks such as subtitle scans, cover exports and full-file demux **must never run concurrently**; if one is running, only report briefly and do not start another.
- **Windows / PowerShell practical notes** (a PowerShell implementation also lives under `scripts/ps/`):
  - **`mkvmerge` is often not on PATH**: use the full path `C:\Program Files\MKVToolNix\mkvmerge.exe`; first confirm ffprobe is on PATH with `ffprobe -version`.
  - **Do not use `Start-Process` for arguments containing spaces / Chinese / `&`** (its escaping is buggy and drops tracks); use the call operator `& $exe @argList` (argument array).
  - **`.ps1` files containing Chinese must be saved as UTF-8 BOM**: PowerShell 5.1 parses BOM-less scripts as GBK and fails. Write files with `[System.IO.File]::WriteAllText($p,$text,(New-Object System.Text.UTF8Encoding($true)))`.
  - **Same-drive move = instant metadata rename** (`Move-Item`/`os.rename`); cross-drive move = copy + verify + delete source; run large files in the background.
  - Seeking in large files (locating the end of a tens-of-GB mkv) is slow and may time out; run it in the background.

## Workflow (ten stages)

### Stage 1 · Enumeration and playback health check
- Walk the whole library by extension and output a manifest csv (relpath/size); make an incremental version when the library changes.
- Per file: `ffprobe -show_format -show_streams -show_chapters`; flag parse failures / 0 streams / abnormal duration.
- Playback verification: `ffmpeg -v error -xerror -i in -f null -` (strict, stop on first error); for files that error, use **tolerant mode** (drop `-xerror`) + `-progress pipe:1` to read out_time and measure coverage, and verify with sampled frames.
- **False positives that must be filtered**:
  - `non monotonically increasing dts`: harmless warning.
  - Old RealMedia (.rm/.rm1) / old FLV (.flv1) often raise false errors under `-xerror` due to container index / missing PTS; if tolerant coverage is 100% and sampled frames look fine, treat as playable — never declare dead from `-xerror` alone.
- Only files that fail at the ffprobe level and cannot reach coverage even in tolerant mode are truly dead; record them and produce a re-download list.
- Details (temp-file detection, incremental version comparison, coverage calculation, frame sampling / dhash checks) in [`references/enumeration-and-playback.md`](references/enumeration-and-playback.md).

### Stage 2 · Three-stage embedded-payload review (read-only)
- **Stage 2a container scan**: check all format/stream tag fields, chapter titles, attachment streams, extra data streams; exclude encoder/credits/release-group signatures when hit.
- **Stage 2b subtitle scan**: use `mkvmerge -J` to locate text subtitle tracks (SubRip/SRT, SubStationAlpha/SSA, WebVTT), extract everything with `mkvextract` (ffmpeg for non-mkv); scan completely, no head/tail trimming.
  - Strip ASS `{}` style tags and HTML `<font>` tags to restore "per-character color-split ads".
  - Distinguish on-screen (Dialogue) from comments only (Comment / `;` / ScriptInfo / VTT NOTE).
- **Stage 2c cover export**: export only real image covers (video/png, video/mjpeg; skip ttf/otf fonts), dedupe by byte md5.
- Classify every hit with the four-category rubric (below).

### Stage 2+ · Visual / audio deep layer (cover content, bitmap subtitles, burned-in frames, narration)
Four blind spots beyond tags, text subtitles and cover attachments need vision/OCR/ASR; methods and pitfalls in [`references/visual-audio-deep-scan.md`](references/visual-audio-deep-scan.md):
- **Cover content judgement**: md5 only dedupes, it does not judge content; visually Read every unique cover and classify as official poster / ad image / QR code / unknown.
- **Bitmap subtitle (PGS/DVD) OCR**: ffmpeg cannot convert PGS/.sup to images directly; first `mkvextract` to `.sup`, then render with `color=black` background + `overlay` into PNG, dedupe frames by md5, then EasyOCR (ch_sim+en, GPU).
- **Burned-in QR codes / text**: sample one frame every 3s from the first and last 90s, scale to 1280×720, detect QR codes with cv2 QRCodeDetector (+Aruco); run EasyOCR on sampled frames for burned-in text. Reading image2pipe from Popen must use `communicate(timeout)`, otherwise a 4K seek hang blocks forever.
- **Audio narration ads**: convert first/last 90s to 16k mono, recognize with faster-whisper (GPU/float16/Chinese/vad), regex-match strong referral terms (URLs / official accounts / join group / scan / cloud drive / requests / Douyin ID …) and give context; end credits / fansub thanks are not reported.
- These four are compute-heavy; by default only check unique images and intro/outro; they **must never run concurrently** with each other or with other heavy sequential-read tasks.

### Stage 3 · Ad cleanup
- Targets: text subtitles (ASS/SRT/VTT line level), chapters (whole junk chapter groups), covers/attachments (located by md5), metadata / video-stream title, **ad tails in filenames**, external subtitles.
- Use an editing engine to delete ad lines/comments, strip style tags and renumber; for mkv use mkvmerge to drop whole ad tracks or rewrite kept tracks; for mp4 only a whole ad track can be dropped (otherwise BAD_TRACKS → pause).
- Remux to a temp file → run the full verification chain → replace in place only if everything passes (.bak staging / os.replace / cross-drive staging); on failure keep the original.
- Batch scripts resume from checkpoints, flush line by line; dry-run first, then a small pilot, then full run.
- Editing rules per target, filename rename conflict detection, the three safety gates for external subtitles and special cases in [`references/cleaning-cookbook.md`](references/cleaning-cookbook.md); for 0 free space / no backup use the **cross-drive pipeline** (see verification chain and safety-verification).

### Stage 4 · Non-video payload inspection
- `os.walk` minus the video set = non-video files; scan text-like (nfo/subtitles/torrent/cue/...), images (md5 dedupe), docx, archives and QR codes separately.
- Visually judge every unique image; for external ad subtitles prefer "remove ad cues, keep the feature"; keep those only in style names / not shown on screen; confirm bitmap subtitles separately; delete only undisputed ad images / documents / backup leftovers (subbak/chbak/covbak/adctmp).
- Encoding detection, context forensics, image dedupe & visual judgement and junk-deletion classification in [`references/nonvideo-inspection.md`](references/nonvideo-inspection.md).

### Stage 5 · Redundant deletion and folder reorganization
- Compare per-title ffprobe (video height), group by title keyword, bucket into six classes: DELETE_DUP / UPGRADE_MOVIE / KEEP_UNIQUE / KEEP_SUBS / ASK_4K60 / ASK_NEWCAT.
- Deletion is double-checked: must be inside the designated cleanup directory prefix and its rel must not be in the keep list; ASK_* goes to manual confirmation.
- Third-party AI frame interpolation (e.g. 3840×2160@60, changing an old animation's native frame rate) needs frame comparison and confirmation that the content is already in the keep library before deletion.
- Unique/upgraded content (higher quality, unique episodes, dialect versions) is moved to the keep library with `os.rename`, dry-run by default, execute only with `EXEC`; verify sizes after moving, delete the old version only when the new one is fully in place, and re-run playback verification on moved files.
- Full bucketing rules, six-class handling and concatenated-segment dhash judgement in [`references/dedup-reorganize.md`](references/dedup-reorganize.md).
- Note the difference: **"multiple versions of the same film that complement each other" are not deleted** (one has the better video, the other has all audio/subtitles) — run the lossless merge of Stage 8 instead of a plain DELETE_DUP.

### Stage 6 · Long-task orchestration (watchdog)
- Long tasks: `run_in_background` + line-by-line flush + TaskOutput polling; resume skips finished lines automatically.
- When needed, a cron watchdog: on each trigger check the process first, report progress, briefly report if running, resume if interrupted, never concurrently; when done `list_cron_jobs` + `delete_cron_job` to remove itself; on exceptions list them one by one, pause and wait for instructions, do not delete the watchdog.
- Watchdog logic, pause/resume and stats conventions in [`references/ledger-and-orchestration.md`](references/ledger-and-orchestration.md).

### Stage 7 · Ledger delivery
- Generate xlsx with openpyxl (dark header, semantic colors, column widths, frozen panes, number formats, no zebra striping by default); after saving, `load_workbook` to read back and assert.
- Produce per-stage ledgers: full-library source data, playback check, unplayable / to-re-download, embedded-payload review, ad cleanup, non-video inspection; filenames carry date/version.
- Visual conventions and ledger list in [`references/ledger-and-orchestration.md`](references/ledger-and-orchestration.md).
- If the user wants a daily catalog that is "searchable and opens files on click", also produce a **single-file HTML catalog page** (see Stage 10).

### Stage 8 · Multi-version comparison and lossless merge
- Applies when one film has REMUX / WEB-DL / re-encode versions — **not a simple dedupe**: compare dimension by dimension, pick the best video as base, mux the other version's unique audio tracks/subtitles in losslessly, then move in missing episodes.
- Dimensions: source, resolution/aspect (full frame vs cropped black bars), encoding tier, bitrate, frame rate/frame count/duration, HDR tier, audio tracks, subtitles, attachments.
- **HDR must read frame SEI**: stream-level `side_data_list` is often empty for MKV; use `ffprobe -show_frames -read_intervals '120%+#5'` to read Mastering/CLL/`SMPTE2094-40(HDR10+)`; extracting HDR frames directly gives all black — first zscale+tonemap to SDR.
- Same-source judgement: identical duration + identical mastering color coordinates + matching sampled frames at intro/outro/easter eggs; a few dozen frames' difference with the same duration is usually duplicate-frame policy; audio tracks can be extracted with `-c copy` and compared by SHA256 (same bitrate may still be different files).
- Merge with mkvmerge stream copy (keep the whole base, add donor with `--no-video` for audio/subtitles only), output to a drive with enough space; after merging, in addition to the common verification chain, check "the video track is still the base, merged track count and language tags are correct".
- Full commands, trade-off advice and real cases (8 Harry Potter films, Spider-Man WEB-DL vs REMUX) in [`references/version-comparison-and-mux.md`](references/version-comparison-and-mux.md); scripts `scripts/ps/compare_versions.ps1`, `merge_tracks.ps1`.

### Stage 9 · Naming normalization and empty-directory cleanup
- Rename only, never touch content; normalize to `Chinese.Title.English.Name.Year` (subtitles keep language variants).
- Split tokens by `.` and scan in order for the technical boundary (resolution/bit depth/source/codec/audio/multi-track/release group); **never global-regex replace**.
- Three empirically verified pitfalls: ① bare sequel numbers (Toy.Story.2, Cars.3) must be kept — a bare number is consumed only as the companion of DD5.1; ② `chs/cht/eng` are language variants to keep for subtitles but technical segments to strip for videos, and after cleaning watch out for duplicate multilingual subtitle names; ③ `DD5.1` is split into `DD5`+`1`, so the digit 1 must be merged back into the audio token beforehand.
- Empty shell folders (only nfo/subtitles/images left, no video) are listed for confirmation then deleted; images are not renamed by default.
- Dry-run full preview first (with skip reasons) → pilot → `-Apply`; files before folders; idempotent on re-run (0 rows in preview).
- Rule vocabulary, conflict detection and cases in [`references/naming-normalization.md`](references/naming-normalization.md); scripts `scripts/ps/normalize_names.ps1`, `delete_empty_folders.ps1` (validated against 12 typical naming cases).

### Stage 10 · Searchable catalog (HTML + custom protocol)
- Scan the whole library and group by "**folders directly containing videos**" into JSON (loose files become individual entries) with fields name/path/sizeGB/files/category/studio/year; embed into a single-file offline HTML (search/category/studio/sort/click-to-open).
- Classification: decide category first (movie / TV & variety / anime / documentary); **only movies get studio keyword matching** — otherwise errors like "a documentary episode named 'Fast & Furious' misclassified as Universal" appear.
- Click-through: browsers block `file://`, so register the `media://` protocol (HKCU, no admin) handled by a local PowerShell handler that runs `explorer /select` for files and opens folders directly; the page also offers "copy path" as fallback.
- The artifact is a snapshot at scan time; after adding/removing in the library, re-run the scan and re-inject JSON to refresh.
- Grouping rules, studio vocabulary, protocol registration and front-end notes in [`references/searchable-catalog.md`](references/searchable-catalog.md); scripts `scripts/ps/scan_catalog.ps1`, `media_open.ps1`, `register_protocol.ps1`, `catalog_template.html`.

## Four-category classification rubric

| Category | Features | Handling |
|---|---|---|
| ① Ad / referral | third-party URLs, streaming sites, QQ groups/WeChat, QR codes, requests, cloud-drive promoters | record for cleanup |
| ② Tool signature | encoder/muxer default signatures (x264/x265, aegisub, redcheek, default.net, etc.) | whitelist, keep |
| ③ Labor credit | fansub/release group names, official sites, station logos (e.g. 诸神/SGS/枫雪/圣城) | grey area, keep |
| ④ Disclaimer | "for study only", "delete within 24h", copyright notices | not ads, keep |

Judgement principle: **conservative by default — prefer keeping to deleting wrongly**; the visible area is stricter than the comment area; labor credits / official / platform signatures are kept by default.
Full regex vocabulary and boundaries in [`references/classification-rules.md`](references/classification-rules.md).

## Full verification chain (must all pass before replacement)

1. Track count: video/audio/subtitle track counts match the original (decrease accordingly when whole ad tracks are removed).
2. Attachments/chapters kept: fonts, official covers and chapter count match the original.
3. Duration: `abs(dur_new - dur_orig) <= 2s`.
4. Ad re-scan: scan again after cleanup; ad hits = 0.
5. Full-file demux: `ffmpeg -v error -i new -map 0:v? -map 0:a? -map 0:s? -c copy -f null -`, errors = 0 after filtering dts warnings.

**Cross-drive pipeline** (media disk at 0 free space, no backup): remux to staging on another drive → verify → delete original to free space → move back across drives and verify size; the staging copy can recover orphans, run recover at startup. Detailed mechanism and status codes in [`references/safety-verification.md`](references/safety-verification.md).

## Reference scripts (scripts/)

All are reference implementations with mostly environment-specific paths; check tool paths (ffmpeg/ffprobe/mkvmerge/mkvextract) and root-directory constants before running; they add `\\?\` for very long paths, write results to the working directory and resume from checkpoints. By stage:

- **Enumerate/probe/play**: `enumerate_v5.py` (full manifest + temp-file detection + incremental diff), `probe_all_v5.py` (all ffprobe fields), `verify_play.py` (playback integrity).
- **Three-stage container review**: `scan_ad_content_v5.py` (container tags/chapters/attachments), `scan_subtitles_mkv_v5.py` (text-subtitle four-category scan), `scan_covers_v5.py` (cover export + md5 dedupe).
- **Visual/audio deep layer**: `scan_pgs_ocr.py`, `scan_burned_qr.py`, `scan_audio_ads.py` (need GPU/EasyOCR/faster-whisper).
- **Non-video inspection**: `enumerate_nonvideo.py`, `scan_nonvideo_text.py`, `dedup_nonvideo_images.py`, `inspect_docs.py` (unpack docx/pdf and scan text), `inspect_images.py` (open/size/broken image), `check_subbak.py` (backup-leftover check), `external_clean.py` (fixed-form external ad pdf/txt/html/torrent, basename whitelist + md5 + backup check), `delete_safe.py` (permanent delete of undisputed ads/backup leftovers; assert original exists before deleting `.bak`).
- **Deletion handling (Recycle Bin / permanent)**: `del_cant.py` (dead files to Recycle Bin, FOF_ALLOWUNDO, recoverable), `delete_broken_to_recycle.py` (delete the broken original once the repair is in place and non-empty); permanent redundant deletion in the next line: `delete_dup.py` / `delete_4k60_newcat.py`.
- **Cleanup engine and execution**: `clean_ads_v5.py` (subtitle/cover/metadata editing and stream-copy remux, reused by several scripts), `clean_external_subs.py` (external subtitles), `chapter_clean_all.py` (chapters), `rename_clean.py` (filenames, dry/--apply).
- **Batch orchestration**: `batch_clean_v5.py` (v5 same-drive, use when space exists: `.adctmp` → verify → `os.replace`), `batch_clean_xdrive.py` (v5 cross-drive pipeline, for 0 free space / no backup); both depend on `clean_ads_v5.py`. An earlier `batch_clean.py` (same-drive, depends on `clean_ads.py`) is kept for reference.
- **Redundancy/reorganization**: `build_final_plan.py` (six-class bucketing), `delete_dup.py`, `delete_4k60_newcat.py` (double-checked deletion), `delete_old.py` (delete old version / undownloaded temp files once the new version is in place), `reorganize.py` (dry/EXEC move into place).
- **Frame sampling / visual aids**: `grab_4k60.py` (4K60 frame comparison), `match_frames.py` / `extract_match_frames.py` (multi-frame dhash voting for concatenated segments), `detect_hp4_a5.py` / `probe_cat_quality.py` (quality/version probing), `classify_images.py` (visual classification of unique images).
- **Ledger generation**: `build_report_v5.py` (aggregate per-stage jsonl into a styled xlsx ledger, openpyxl, read-back assertion after saving).

### PowerShell reference scripts (scripts/ps/, stages 8/9/10)

Native Windows PowerShell 5.1 implementations; they contain Chinese and **must be saved as UTF-8 BOM**; check paths before running, dry-run by default.

- **Multi-version compare & merge**: `compare_versions.ps1` (two-version per-dimension summary + frame-level HDR metadata), `merge_tracks.ps1` (mkvmerge with the base as input 0, `--no-video` to mux in donor-selected audio/subtitles, with track-count check).
- **Naming/empty dirs**: `normalize_names.ps1` (token-level technical-segment stripping; handles the three pitfalls: sequel numbers / subtitle language variants / DD5.1; dry/`-Apply`/`-IncludeFolders`), `delete_empty_folders.ps1` (list/delete top-level folders with no video).
- **Searchable catalog**: `scan_catalog.ps1` (group by folders directly containing videos, with category/studio/year fields, outputs catalog.json), `catalog_template.html` (single-file offline catalog page; replace `__DATA__` with the JSON), `media_open.ps1` (media:// protocol handler; `/select` for files, open folders directly), `register_protocol.ps1` (HKCU, no-admin protocol registration).

## Common pitfalls

- `-xerror` gives false positives on rm/rm1/flv1; always use tolerant mode + frame verification.
- ASS/HTML split-character ads are missed without stripping tags; `;` comment ads live in ScriptInfo, not Dialogue.
- An embedded mp4 subtitle that is not a "whole ad track" cannot be dropped as a track; pause for manual confirmation.
- Stream-copy `-t` truncation of concatenated episodes may cut the output short when audio lacks mid-stream PTS; do not truncate naively.
- PGS/DVD bitmap subtitles cannot be converted to images by ffmpeg directly (need mkvextract .sup + black-background overlay); text-subtitle scans inherently cannot see them.
- Reading image2pipe with a bare `stdout.read()` blocks forever on large-file seeks; must use `communicate(timeout)`.
- Installing easyocr downgrades CUDA torch to CPU; restore with the cu128 index `--force-reinstall --no-deps`.
- Deletion without Recycle Bin (0 free space) is irreversible; double-check before deleting.
- Two deletion modes: Recycle Bin when space exists / doubt exists (SHFileOperationW + FOF_ALLOWUNDO, recoverable); only `os.remove` permanently when at 0 free space and redundancy is confirmed; confirm the original exists before deleting a backup, and the repair non-empty before deleting a broken file.
- **HDR metadata cannot be read at stream level only**: MKV HEVC Mastering/CLL/HDR10+ is often in frame SEI; when `-show_streams` is empty must use `-show_frames -read_intervals`; HDR frames extracted directly are black — zscale+tonemap to SDR first.
- **A few dozen frames' difference with the same duration**: mostly different duplicate-frame policies on static segments (logo/black/short credits), not a content difference.
- **Same-spec audio tracks with different hashes**: only means they are not the same bitstream file (start padding/containerization differ), not a quality verdict.
- **Stripping technical segments from names must be token-level ordered scanning**: global regex wrongly removes sequel numbers (Toy.Story.2) and 101 Dalmatians etc.; subtitle language variants (chs/cht/eng) must be kept, otherwise multilingual subtitles overwrite each other after cleaning.
- **`file://` local links in browser HTML are blocked by default**: register a custom protocol like `media://` to open local files on click.
- Classification anti-misjudgement: **do not apply Hollywood studio keywords to non-movie categories** ("Animal World: Fast & Furious" was once misclassified as Universal).
- Broken directory junctions (target deleted) raise path-not-found in `Get-ChildItem`; identify and report them separately, do not treat them as normal folders.