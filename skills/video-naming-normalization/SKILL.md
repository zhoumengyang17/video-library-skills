---
name: video-naming-normalization
license: MIT
description: >-
  Naming normalization for local video/subtitle files and folders. Use when
  messy filenames or folder names in a film/TV library (mkv/mp4/avi/rmvb etc.)
  need to be unified into a standard format: stripping release technical
  segments (resolution/bit depth/source/codec/audio/release group), keeping
  sequel numbers, years and Chinese colons, normalizing to
  Chinese.Title.English.Name.Year, keeping subtitle language variants, batch
  renaming with conflict detection, dry-run first then apply, folder renaming
  and rollback. Typical triggers: '文件命名混乱', '重新规范命名', '批量改名', '文件夹改名',
  '文件名带一堆技术参数'.
compatibility: >-
  Python 3.10+ (standard library only).
---

# Video Naming Normalization

## Overview

Normalize video/subtitle files and folders containing videos to `Chinese.Title.English.Name.Year`, **renaming only, never touching content**: no deletion, no moving, no re-encoding. The core is a token-level ordered scan to find the technical boundary, not a global regex replace.

## Workflow

### 1. Preview (dry-run)
`scripts/normalize_video_names.py <dir>` enumerates videos and subtitles and lists each rename and skip reason; writes nothing by default. First confirm the boundary, kept tokens and variants are all correct.

### 2. Apply file renames
Add `-Apply` once confirmed. Renaming is a same-drive metadata operation — instantaneous, zero copy; close players/scrapers before running.

### 3. Folder renaming (optional)
Add `-IncludeFolders`; only folders directly containing videos are renamed, deepest first, based on current paths.

### 4. Verify and roll back
Re-enumerate to confirm new names are in place and old names gone; re-running the script should report SAME everywhere (idempotent). Save the rename mapping with `--json` so it can be reversed when needed (dry-run first).

## Scripts

| Script | Purpose |
|---|---|
| `scripts/normalize_video_names.py` | Token-level boundary algorithm, file/folder renaming, conflict state machine, dry-run/Apply, long paths |

Parameterized with no hard-coded drive letters; Windows automatically gets the `\\?\` long-path prefix.

## Reference documents (read as needed)

- Target format, technical token classes, boundary algorithm, the three pitfalls (sequel numbers / language variants / DD5.1): see [references/naming-rules.md](references/naming-rules.md).
- Execution order, conflict state machine, folder renaming, long paths, rollback and safety boundaries: see [references/execution-and-safety.md](references/execution-and-safety.md).

## Key pitfalls (quick notes)

- Stripping technical segments must be a **token-level ordered scan**; global regex wrongly removes sequel numbers (Toy.Story.2, 101).
- Bare sequel numbers are kept; subtitle language variants (chs/cht/eng) are kept to distinguish languages, while language marks in video names are stripped.
- Merge `DD5.1` into `DD5`+`1` back first before scanning, otherwise a bare digit 1 remains.
- Only rename folders directly containing videos, deepest first; the final path follows the last enumeration on disk.
- Dry-run by default; non-OK statuses are never renamed or overwritten; idempotent on re-run; rename only — never delete, move or re-encode.