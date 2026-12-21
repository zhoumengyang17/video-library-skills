# Naming Rules and the Token-Level Boundary Algorithm

## Contents
1. [Target format](#1-target-format)
2. [Why no global regex](#2-why-no-global-regex)
3. [Technical token classes](#3-technical-token-classes)
4. [Boundary algorithm](#4-boundary-algorithm)
5. [Three pitfalls that must be handled](#5-three-pitfalls-that-must-be-handled)

## 1. Target format

```
Chinese.Title.English.Name.Year.<ext>
```

- Fields are separated by the ASCII period `.`; release technical segments (resolution, bit depth, source, codec, audio, release group etc.) are stripped; title, English name and year are kept.
- The **Chinese colon** inside a Chinese title (e.g. `蝙蝠侠：黑暗骑士`) is title punctuation and is kept; only the period is the field separator — the two do not conflict.
- Subtitles append a language variant after the year (see below); otherwise the same stem as the video.
- Images and nfo are not renamed by default; only videos, subtitle files and folders containing videos are processed.

## 2. Why no global regex

Technical words (e.g. `1080p`, `x265`, `10bit`) can legitimately appear in a title; global replace would delete them wrongly. The right way: split by `.` into tokens, **scan in order for the first technical boundary**, drop everything from the boundary on, keep all tokens before it.

## 3. Technical token classes

| Class | Match (lowercase, case-insensitive) |
|---|---|
| Resolution | 480p/720p/1080p/2160p/4k/uhd/8k |
| Bit depth | 8bit/10bit/12bit |
| Source | bluray/blurayremux/bdremux/bdrip/dvdrip/hdtv/hdrip/web-dl/webdl/webrip/itunes/amzn/hmax/remux |
| Codec | x264/x265/h264/h265/hevc/avc |
| Audio | dts/dts-hd/truehd/atmos/eac3/ac3/aac/flac/lpcm/5.1/7.1/dd5 |
| Multi-track | n.audio/naudio/multi |
| Release group | rarbg/abm/cmct/yify/repack/proper etc. |
| Language (subtitles) | chs/cht/eng/english/gb/big5/zh-cn/zh-tw |
| Year | 19xx / 20xx |

- Strong technical segments (excluding release groups) are hard boundaries for subtitles; release groups are recognized separately.
- Language tokens are **variants to keep for subtitles** and **technical segments to strip for videos**.

## 4. Boundary algorithm

1. Split by `.`; first merge audio-track tokens (pitfall 3).
2. Scan left to right for the first token matching a technical word as the boundary:
   - videos use all technical words (incl. release groups); subtitles use strong technical segments only.
3. Before the boundary: keep title and year; for subtitles extract the language variant and skip release groups.
4. For subtitles, if no language variant was found before the boundary, keep looking after it (variants often appear as `...x265.Chs`).
5. If a release group immediately follows the language variant (e.g. `Chs.YIFY`), keep it as part of the variant suffix to avoid multilingual name collisions.
6. Rejoin the kept head with `.`, append the variant for subtitles, then the extension.

## 5. Three pitfalls that must be handled

### Pitfall 1: bare sequel numbers must be kept
The bare numbers in `Toy.Story.2`, `Cars.3`, `101.Dalmatians` are title/sequel numbers, not technical segments. Bare digits before the boundary are always kept; a bare digit is consumed only as the companion of `DD5.1`.

### Pitfall 2: subtitle language variants kept to distinguish languages
`chs/cht/eng` are language variants for subtitles and must be kept; multiple subtitles for one video are distinguished by variant. If several subtitles map to the same new name after cleaning, DUP_TARGET triggers and skips — never overwrite each other. Language marks in video files are stripped as technical segments.

### Pitfall 3: merge the digit split out of DD5.1 first
`DD5.1` split by dots becomes `DD5` + `1`. During preprocessing, if the current token matches `DD5` and the next is `1` (or `1(1)`), merge them into one `DD5.1` audio token before the boundary scan; otherwise the bare `1` survives as a false sequel number.