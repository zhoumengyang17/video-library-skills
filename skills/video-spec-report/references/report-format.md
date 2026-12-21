# txt Spec Report Structure and Conventions

## Contents
1. [Report structure](#1-report-structure)
2. [Per-dimension table conventions](#2-per-dimension-table-conventions)
3. [Details and characteristic summary](#3-details-and-characteristic-summary)
4. [Boundaries of qualitative conclusions](#4-boundaries-of-qualitative-conclusions)
5. [Multiple files and naming](#5-multiple-files-and-naming)

## 1. Report structure

A spec report, top to bottom:
1. Header: title, target path, video count.
2. One section per video:
   - Per-dimension table (two aligned columns: dimension / spec).
   - Audio track details, subtitle details, embedded fonts.
   - Objective characteristic summary.
3. Footer: probing tool, generation date.

Use fixed-width separators (`=`/`-`) and indentation to keep plain-text alignment readable; write everything as UTF-8 so Chinese and colons display properly.

## 2. Per-dimension table conventions

Fixed dimension order; mark missing data rather than omitting:
- File size (GB, 3 decimals), duration (h:mm:ss.mmm).
- Video codec, resolution, bitrate (Mbps), frame count (thousands separator).
- HDR/color, audio track count, subtitle track count (split ASS/PGS), attachment count, chapter count.

Conventions:
- Size in binary units (/1024³).
- Bitrate from video track `tag_bps`; if missing fall back to video stream bytes/duration and state the source.
- Subtitle count gives separate text (ASS/SRT) and bitmap (PGS) counts.
- When any field is None show a placeholder (e.g. `—`, `und`) — never error, never fabricate.

## 3. Details and characteristic summary

- Audio track details: language, codec, channel count, track name (may be empty).
- Subtitle details: language, type (ASS text/PGS bitmap/SRT), track name.
- Embedded fonts: list font filenames from attachments; omit the line if none.
- Characteristic summary: **objective summary** based on actual data — codec/resolution/bitrate/HDR, audio language distribution, subtitle type distribution, chapter count and duration; no subjective judgments beyond the data.

## 4. Boundaries of qualitative conclusions

- Automatic summaries state container-level provable facts only; subjective comparisons like "better picture" or "best audio" do not belong in a spec report.
- Version pros/cons belong in a separate comparison report across multiple files; don't conclude them in a single-file spec.
- Missing container fields (e.g. no HDR tag after remux) are truthfully written as "no tag" — don't infer the picture must be SDR.
- A spec report does not prove the file plays properly or contains no ads; playback verification and ad auditing belong to dedicated skills. The report footer may state the tools used and these boundaries.

## 5. Multiple files and naming

- When the target is a directory, enumerate videos recursively, sort by path, number sections 1, 2, 3….
- Output txt name should reflect target and date, e.g. `<series>_规格报告_YYYYMMDD.txt`; confirm the output location with the user (usually the working directory or beside the target).
- Optionally save probe results with `--json` to regenerate reports or compare later without re-probing.
- A report is a snapshot at probe time; re-probe after files change — no incremental splicing.