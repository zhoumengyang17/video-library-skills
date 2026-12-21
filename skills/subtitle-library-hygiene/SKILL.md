---
name: subtitle-library-hygiene
license: MIT
description: >-
  Retrieval, health checking and standardized naming for external subtitles in a
  local film/TV library. Use when organizing subtitles (.srt/.ass/.ssa/.vtt/.sub
  etc.) on a disk or in a folder, including: enumerating subtitles and videos,
  detecting encoding and Simplified/Traditional Chinese/English/bilingual
  language, checking timing/cue count/corruption, determining which video a
  subtitle belongs to, renaming subtitles to match the video name, and handling
  orphan subtitles or name conflicts. Typical triggers: '整理字幕', '字幕命名混乱',
  '这个字幕能正常用吗', '字幕和视频不匹配/不同步'.
compatibility: >-
  Python 3.10+ (standard library only); mkvmerge optional for duration
  matching.
---

# Subtitle Library Retrieval and Organization

## Overview

Two things for external subtitles in a local film/TV library: **retrieve and health-check first** (loads correctly? language, timing, ownership), **then normalize names** (match the video name + language variant). Only rename subtitle files — never delete files, never modify videos, never rewrite subtitle content. Works for both flat directories and nested folders.

## Workflow

### 1. Scan and ownership
Run `scripts/subtitle_scan.py <dir>` to enumerate videos and subtitles and output each subtitle's encoding, language, cue count, timing, matched video and health verdict (add `--json` to save, `--mkvmerge` to supply video durations). Look at the whole picture first; do not rename yet.

### 2. Health check
Focus on: encoding strictly decodable, cue count > 0, no `start>=end` bad cue, timing aligned with the video. Decorative end-credit subtitles slightly past the video end, or a little overlap in bilingual/effect subtitles, are normal — not corruption.

### 3. Standardized naming (dry-run first)
`scripts/subtitle_rename.py <dir>` previews and shows each entry's status and target name; add `-Apply` once everything looks right. New name = video stem + language variant (zh-Hans/zh-Hant/en/zh-Hans-en/zh-Hant-en). Any non-OK status (orphan, duplicate, target exists, etc.) is skipped and reported.

### 4. Verify
Re-scan after applying to confirm new names are in place, old names are gone, and subtitles are still healthy; sync the ledger if one is in use.

## Scripts

| Script | Purpose |
|---|---|
| `scripts/subtitle_scan.py` | Enumerate, encoding/language/timing health check, video ownership, duration matching |
| `scripts/subtitle_rename.py` | Compute standard names, conflict state machine, dry-run/`-Apply` |

Both scripts are parameterized with no hard-coded drive letters; Windows long paths automatically get the `\\?\` prefix. The rename script reuses the scan script's detection functions, so detection logic changes in one place only.

## Reference documents (read as needed)

- Subtitle formats, strict encoding detection, SRT/ASS timing pitfalls, Simplified/Traditional judgement: see [references/subtitle-formats.md](references/subtitle-formats.md).
- Naming targets, variant vocabulary, cleanup items, conflict state machine, safety boundaries: see [references/naming-conventions.md](references/naming-conventions.md).

## Key pitfalls (quick notes)

- Encoding must be judged **strictly**; replacement-style decoding treats mojibake as success. Check BOM first, then UTF-8 → GBK → Big5.
- SRT timestamps may use **dots** and only 1–2 millisecond digits; use `[,.]` + `\d{1,3}` in regex and right-pad milliseconds with zeros.
- ASS time is centiseconds (1/100); strip `{\...}` effect tags before judging language.
- Ownership matches **within the same directory only**; language variants are the key to telling subtitles apart — never drop them, never allow duplicate names.
- Dry-run by default; already-standard names return `SAME` for idempotence; only rename subtitles, never delete or move.