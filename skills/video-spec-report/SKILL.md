---
name: video-spec-report
license: MIT
description: >-
  Read video technical specs and produce a structured txt spec report. Use when
  the user needs to understand or deliver objective specs of one or a group of
  videos (mkv/mp4/m2ts etc.), including probing codec, resolution, bitrate,
  frame count, HDR/color, audio tracks, subtitles, chapters and attachments with
  mkvmerge -J, and rendering a plain-text report with a per-dimension table +
  audio/subtitle details + characteristics summary saved as .txt. Typical
  triggers: '生成规格报告', '这个视频什么参数/规格', '读一下视频数据写成 txt', '出一份技术规格说明'.
compatibility: >-
  Python 3.10+ (standard library only); MKVToolNix (mkvmerge) required,
  ffprobe optional.
---

# Video Spec Report

## Overview

Use `mkvmerge -J` to **read** a video's container-layer specs, then **write a structured txt report**: per-dimension table + audio/subtitle details + embedded fonts + objective characteristics summary. Read metadata only — no file changes; the report states provable facts and makes no subjective quality judgement.

## Workflow

### 1. Determine the target
The target can be a single file or a directory (directories are enumerated recursively for videos). Confirm the mkvmerge path (the script auto-detects PATH and common install directories; `--mkvmerge` overrides).

### 2. Probe and generate
`scripts/video_spec_report.py <target> --out report.txt` probes each video and renders the report; add `--json` to also save probe results for later re-rendering or comparison without re-probing.

### 3. Check the semantics
Confirm the per-dimension table values match the probe JSON; missing fields show placeholders instead of being invented; bitrate provenance is clear.

### 4. Deliver
Place the txt report at the agreed location (workdir or next to the target) with a filename reflecting the target and date.

## Scripts

| Script | Purpose |
|---|---|
| `scripts/video_spec_report.py` | mkvmerge probing, per-dimension table rendering, audio/subtitle details, automatic characteristics summary, writes txt/JSON |

Parameterized with no hard-coded drive letters; Windows automatically gets `\\?\` long paths; mkvmerge is auto-detected.

## Reference documents (read as needed)

- mkvmerge -J field map, HDR color fields, bitrate fallback, correspondence with ffprobe: see [references/mkvmerge-fields.md](references/mkvmerge-fields.md).
- txt report structure, dimension semantics, characteristics-summary boundaries, multi-file naming: see [references/report-format.md](references/report-format.md).

## Key pitfalls (quick notes)

- Resolution is the string `pixel_dimensions` ("3840x2160"); duration lives at container level in ns.
- HDR: `color_primaries==9` (BT.2020) + `color_transfer_characteristics==16` (PQ).
- When `tag_bps` is missing, fall back to video-stream bytes / duration — do not estimate from overall bitrate minus audio.
- Empty track names / missing fields display placeholders; characteristics summary states facts only, no subjective version preference.
- The report does not prove playability or ad-freeness; playback verification and ad audits belong to their own skills.