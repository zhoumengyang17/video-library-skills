# Subtitle Formats, Encoding and Health Checks

## Contents
1. [Common subtitle formats](#1-common-subtitle-formats)
2. [Encoding detection (must be strict)](#2-encoding-detection-must-be-strict)
3. [SRT timelines and pitfalls](#3-srt-timelines-and-pitfalls)
4. [ASS/SSA structure](#4-assssa-structure)
5. [Language identification (Simplified/Traditional/English/bilingual)](#5-language-identification-simplifiedtraditionalenglishbilingual)
6. [Matching the video duration](#6-matching-the-video-duration)

## 1. Common subtitle formats

| Format | Features | Notes |
|---|---|---|
| `.srt` | index + timeline + text, blocks separated by blank lines | plain text, most common, no styling |
| `.ass`/`.ssa` | `[Script Info]`, `[V4+ Styles]`, `[Events]` | rich format, positioning/colors/fonts, `Dialogue:` lines |
| `.vtt` | WEBVTT, dots in timelines | web subtitles |
| `.sub`/`.idx` | usually VobSub bitmap (paired with idx) | bitmap subtitles, not plain text |

The scripts parse plain-text formats only (srt/ass/ssa/vtt); bitmap subtitles are registered by file existence.

## 2. Encoding detection (must be strict)

Read raw bytes first, check BOM, then attempt strict decoding:

1. BOM: `EF BB BF`=UTF-8 BOM; `FF FE`=UTF-16LE; `FE FF`=UTF-16BE.
2. No BOM: try `utf-8` → `gbk` → `big5` in order with `errors="strict"`; the first that does not raise `UnicodeDecodeError` is the encoding.
3. Only if all fail mark as undecodable; never "detect" encoding via tolerant/replacement decoding — replacement fallback treats mojibake as success and yields false conclusions.

Chinese environments are mostly UTF-8 (with or without BOM); old subtitles may be GBK, Taiwan/Hong Kong subtitles may be Big5.

## 3. SRT timelines and pitfalls

- Standard: `HH:MM:SS,mmm --> HH:MM:SS,mmm`, comma separator, 3 millisecond digits.
- Non-standard (actually encountered):
  - **Dot** instead of comma: `00:00:45.04 --> 00:00:48.64`.
  - Only 1–2 millisecond digits: `.04` means 0.04s = 40ms — **right-pad with zeros to 3 digits**.
  - Regex milliseconds use `\d{1,3}` and separator `[,.]` to be compatible.
- Health items: every `start < end`; adjacent cue `start < previous end` (overlap count). A little overlap in bilingual/styled subtitles is normal, not corruption.

## 4. ASS/SSA structure

- Event line: `Dialogue: layer,start,end,speaker,...,text` — split on commas into the first 10 fields.
- Time format `H:MM:SS.cc` where `cc` is **centiseconds (2 digits, 1/100 s)**, not milliseconds.
- Strip effect tags `{\...}` (e.g. `\pos`, `\K`, `\1c`) before judging language or sampling.
- Fonts: fonts referenced by ASS may be embedded as mkv attachments or sit in the same directory; the subtitle file itself holds no fonts.
- Cue count = number of `Dialogue:` lines; `[V4+ Styles]` defines styles and does not count.

## 5. Language identification (Simplified/Traditional/English/bilingual)

- Take CJK characters with the Unicode range `[一-鿿]` and also check whether Latin letters occur.
- Simplified/Traditional is decided by a **character heuristic**: maintain sets of characteristic Simplified/Traditional characters, count hits for each; more Simplified hits → Simplified, else Traditional.
- Both CJK and Latin letters → bilingual (Simplified+English / Traditional+English); CJK only → Chinese; Latin only → English.
- Bilingual subtitles usually have two lines in the same cue (English + Chinese) — normal.

## 6. Matching the video duration

- Use `mkvmerge -J` to read the video's `container.properties.duration` (in ns; /1e6 gives ms).
- When the last subtitle cue exceeds the video duration (tolerance 2s) it is usually a decorative end-credit subtitle ("剧终/谢谢观赏"); players stop at the video end so the excess is not shown — **not corruption**, but flag it in the report.
- If many subtitles are shifted overall (first cue doesn't start near 0, last cue differs a lot from the video), the timeline version probably doesn't match — flag for manual review; never shift on your own.