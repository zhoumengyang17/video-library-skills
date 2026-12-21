# Ad Cleanup Cookbook (targets, semantics and safe replacement)

> Detailed methods for Stage 3: per target (text subtitles / chapters / covers & attachments / metadata / filenames / external subtitles) it gives editing methods, line-level semantics, remux commands, and safe patterns such as dry-run → pilot → full run, verify-before-replace and .bak staging.
> Judgement regex vocabulary in [`classification-rules.md`](classification-rules.md); verification chain and cross-drive pipeline in [`safety-verification.md`](safety-verification.md).

## Contents
1. [General principles and execution rhythm](#1-general-principles-and-execution-rhythm)
2. [Text subtitle cleanup (ASS/SSA/SRT/VTT)](#2-text-subtitle-cleanup-assssasrtvtt)
3. [mkv remux: drop whole ad tracks + rewrite kept tracks](#3-mkv-remux)
4. [mp4 embedded subtitles: only whole ad tracks can be dropped](#4-mp4-embedded-subtitles)
5. [Chapter cleanup](#5-chapter-cleanup)
6. [Cover / attachment / font cleanup](#6-cover--attachment--font-cleanup)
7. [Metadata / video-stream title cleanup](#7-metadata--video-stream-title-cleanup)
8. [Filename ad renaming](#8-filename-ad-renaming)
9. [External subtitle cleanup (non-video files)](#9-external-subtitle-cleanup-non-video-files)
10. [Three safe replacement modes](#10-three-safe-replacement-modes)
11. [Special cases](#11-special-cases)

## 1. General principles and execution rhythm

- Stream copy throughout (`-c copy` / mkvmerge), **never re-encode**; delete only confirmed ads, keep the feature and legitimate credits.
- Three-step rhythm: **dry-run preview → small pilot → full batch**; batch scripts resume from checkpoints and flush line by line.
- Every remuxed output must pass the full verification chain (track count / attachments / chapters / duration ±2s / ad re-scan = 0 / full-file demux = 0) before replacement.
- Batch result states: OK (actually cleaned) / NOTHING (credits only, no ads) / BAD_TRACKS / VERIFY_* / REMUX_FAIL etc. (see safety-verification).

## 2. Text subtitle cleanup (ASS/SSA/SRT/VTT)

Cleanup engine `clean_ads_v5.py`, strictly aligned with manual triage:

- **Strip tags before matching** (`strip()`): ASS `{...}`, HTML/ASS `<...>`, HTML entities (`&nbsp; &amp; &lt; &gt; &#58;`), `\N/\n` newlines, `\h` space; otherwise per-character colored split ads are missed.
- **ASS/SSA**: parse the `Format:` line for column names; by `Start` time, **merge multiple `Dialogue/Comment` lines at the same timestamp before judging** (one subtitle may be split across lines).
  - Visible area (`Dialogue:`) goes through `kill_visible`: delete ATOK strong referral words, CONTACT details, PROMO imperatives, and "pure disclaimer templates" (DISCLAIM hit and **not** containing a KEEPSIGN labor credit).
  - Comment area (`Comment:`, lines starting with `;`, `//`, `[ScriptInfo]` header fields like Title/Translator) goes through `kill_comment`: delete ATOK, **non-tool** URLs, CONTACT, disclaimers; keep tool comments and staff credits without URLs.
- **SRT**: split blocks by blank lines, locate the timecode line containing `-->` (tolerate missing sequence numbers); delete ad cues as whole blocks and **renumber** kept cues.
- **VTT**: `NOTE` blocks are judged as comments, cue blocks as visible.
- **Conservative first**: fansub credits (枫雪/圣城/诸神/Kaizoku/ani-comic etc., even with the group's official site), official credits, release-group tags and dialogue lines (avoid killing dialogue that contains words like "群/微信/二维码") are all kept.

## 3. mkv remux

- `mkvmerge -J` locates text subtitle tracks; `mkvextract tracks in <tid>:raw` extracts them, then edit with the engine above.
- **Tracks that are entirely ads**: exclude them directly with mkvmerge, `--subtitle-tracks !<tid1>,<tid2>`.
- **Tracks with only scattered ad lines**: keep the track, rewrite the cleaned text, and restore the track's properties `--language`, `--track-name`, `--default-track`, `--forced-track`.
- See `remux_mkv()`: `mkvmerge -o out --subtitle-tracks !<drop> in [--language/--track-name/...  newsub]`.

## 4. mp4 embedded subtitles

- Extract mp4 subtitles with ffmpeg (`-map 0:idx -c:s srt -f srt`) and judge by the SRT rules.
- **Only a "whole ad track" (every cue in the track judged as ad) can be dropped entirely**: `-map 0:v? -map 0:a? -map 0:s? -map -0:<idx> -c copy -map_metadata 0 -map_chapters 0 out`.
- If a track mixes ads and feature (`keep` non-empty), mp4 cannot be safely rewritten — return **BAD_TRACKS and pause for manual confirmation**, never force-delete.

## 5. Chapter cleanup

- Chapter ads usually appear as "promo chapters with timestamp 0" / a whole group of junk chapters.
- Remove the whole group: `mkvmerge -o tmp --no-chapters src`.
- Verify: stream signatures (codec/resolution/channels/sample rate equal one by one), `|dur diff| < 0.5s`, chapter count = 0, full-file demux rc = 0.
- Reference script `chapter_clean_all.py` (22 Digimon mkv files).

## 6. Cover / attachment / font cleanup

- Covers/attachments are removed by **byte md5** (an ad cover and the official poster may share a filename, so filename alone is not enough).
- Fonts (ttf/otf) are kept by default; official poster covers are kept; delete only confirmed ad/QR images.
- Verify attachment count: after removing 1 ad cover the attachment count should drop by 1, font count unchanged.

## 7. Metadata / video-stream title cleanup

- Source-site watermarks in container/stream tags (e.g. video-stream title "4K时光 4kSG.Com") require clearing the corresponding title.
- Remux keeps the remaining metadata and chapters: `-map_metadata 0 -map_chapters 0`; after cleanup re-scan to confirm the title is empty (VERIFY_TITLE).
- Sample frames to confirm the title watermark is not also burned into the picture (the 4K Titanic in this library: 7 sampled frames confirmed nothing burned in, title metadata only).

## 8. Filename ad renaming

- Targets filename tails (e.g. `.微博@落拓江湖一狂人.mp4`, ` 在线观看-哈哩哈哩.mp4`).
- **Dry-run by default**; `--apply` performs `os.rename`; full conflict detection before renaming, status per entry: `NO_TAIL` (tail doesn't match) / `SAME` (same after rename) / `DUP_TARGET` (multiple old names map to one new name) / `TARGET_EXISTS` (target exists and is not in this source set) / `OLD_MISSING` (source missing) / `PENDING` (can rename).
- Rename only PENDING entries without conflicts; report the rest untouched. Reference script `rename_clean.py`.
- Scale in this library: 1892 filenames with ad tails, all RENAMED — 1832 `.微博@落拓江湖一狂人.mp4` (concentrated in 22 seasons of Pleasant Goat) + 60 "在线观看-哈哩哈哩" tails; results in `rename_clean_result.jsonl` record `old/new/grp/status`. Same-drive `os.rename` is instant.

## 9. External subtitle cleanup (non-video files)

`clean_external_subs.py` reuses the `clean_ads_v5` engine for .srt/.ass/.ssa scattered outside videos:

- **Encoding detection**: check BOM first (UTF-16 `FF FE/FE FF`), then try `utf-8-sig/utf-8/gbk/big5/latin-1` in order; write back in the original encoding (`utf-8-sig` keeps the BOM).
- SRT block parsing, drop ad cues, renumber; ASS additionally removes the `[Aegisub Project Garbage]` section (common with yyets).
- **Special keeps**:
  - Ad words only in ASS style names (Style definitions), not displayed → `SKIP_STYLE_NAME`, keep as-is (renaming styles breaks the subtitle).
  - Bitmap subtitles (.smi/.sup) → `SKIP_GRAPHIC`; convert and OCR separately.
- **Three safety gates** (any failure → no replacement, mark REVIEW):
  1. re-scan after cleanup shows no residual strong referral words;
  2. deletion ratio ≤ 10% (avoid mass-deleting the feature);
  3. temp file re-parses (contains `Dialogue:` or `-->`).
- On pass, `os.replace` in place; status CLEANED (records total cues/deleted cues/keep ratio/encoding).

## 10. Three safe replacement modes

1. **Same-drive temp file**: output to `.adctmp`/`__clean_tmp__` in the same directory, verify all → `os.replace` in place; on failure delete the temp file and keep the original.
2. **.bak staging (rollback-able)**: after verification, `original → name.chbak`, `temp → final name`; delete .bak after confirming. The benefit: even an interruption at the moment of replacement cannot lose the feature.
3. **Cross-drive pipeline (0 free space / no backup)**: remux to staging on another drive → verify → delete original to free space → move back and verify; the staging copy allows recovering orphans. See [`safety-verification.md`](safety-verification.md).

## 11. Special cases

- **Titanic 4K White Star extended edition**: source-site watermark in the video-stream title + ad cover; sampled frames confirmed nothing burned in, so clear title/cover.
- **雪孩子 CNGBA**: ad cover removed by md5.
- **赛尔号大电影 2**: `redcheek.net` verified as a RealVideo/Helix encoder tool signature — **keep** (the user explicitly asked to keep 赛尔号).
- **Tom & Jerry f4v**: `format.creator=www.qiyi.com` is an iQIYI source platform credit, not third-party referral — keep; but the filename also carries 【www.at008.com】, a distribution-site ad — renaming is **not authorized**, record only.
- **Damaged/broken images**: non-image formats stored with an image extension (e.g. 龙之谷 images) are listed separately and not auto-deleted.