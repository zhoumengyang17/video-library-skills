# Naming Normalization and Empty-Directory Cleanup (release tag cleanup)

> "Intake tidiness" for a whole folder: ① delete empty shell folders with no video (leftovers with only nfo/subtitles/images); ② strip release technical segments (1080P, 10bit, x265, DTS, release group name etc.) from file/folder names and normalize to `Chinese.Title.English.Name.Year`. Rename only, never touch content. Full dry-run preview first, then apply.

## Contents
1. [Empty-directory detection and deletion](#1-empty-directory-detection-and-deletion)
2. [Naming normalization target](#2-naming-normalization-target)
3. [Technical token vocabulary to strip](#3-technical-token-vocabulary-to-strip)
4. [Boundary algorithm (token-level, never global regex)](#4-boundary-algorithm-token-level-never-global-regex)
5. [Three pitfalls everyone hits (observed here)](#5-three-pitfalls-everyone-hits-observed-here)
6. [Execution order and safety](#6-execution-order-and-safety)
7. [Real cases and idempotence](#7-real-cases-and-idempotence)

## 1. Empty-directory detection and deletion

- Recursively collect video extensions (`mkv mp4 avi rmvb flv ts m2ts mov wmv iso webm` etc.) and count by "**top-level folder**" (direct children of the target root): top-level folders containing no video are listed as empty shells.
- Typical empty shells: only `*.nfo`, external subtitles, `extrafanart`/`thumb` images, `ad.png` ad images.
- Show the list to the user first (name, file count and types inside), **delete after confirmation**; re-check no video before deleting.
- Loose files in the root are not a folder problem; count separately.

## 2. Naming normalization target

Unify to:

```
Chinese.Title.English.Name.Year.ext          # movie main file
Chinese.Title.English.Name.Year.lang.ext     # multilingual subtitle variant
Chinese.Title.English.Name.Year              # folder
```

- Video files keep: Chinese title (including Chinese colons), English title, year (4 digits); **strip** resolution, bit depth, source, codec, audio, release group, language marks (technical segments for video), Repack/collection/short etc.
- Subtitle files keep: language variants (`Chs`/`Cht`/`Eng`, `简`/`繁`/`英`) and meaningful sources (e.g. YIFY, BT4K); strip technical segments (language marks are **not** technical segments for subtitles — see pitfall 2).
- Images (jpg/png) are **not** renamed by default; the cover just needs to match the film name, and renaming breaks scraping.

## 3. Technical token vocabulary to strip

After splitting tokens by `.`, a match in the following classes counts as a technical segment (from the first technical token on, everything after is dropped, except for the language-variant rule):

| Class | Match (case-insensitive) |
|---|---|
| Resolution | `480p 720p 1080p 2160p 4k uhd 8k 2160p4k` |
| Bit depth | `8bit 10bit 10-bit 12bit` |
| Source | `bluray blurayremux bdremux bdrip dvdrip hdtv hdrip web-dl webdl webrip web itunes amzn hmax nf web-dl` |
| Codec | `x264 x265 h264 h265 hevc avc 10bit.x265`, `v1 v2` |
| Audio | `dts dts-hd dts-hd.ma truehd true-hd atmos ac3 eac3 e-ac3 dd5 dd5.1 ddp5 ddp5.1 aac flac lpcm dd2.0 5.1 7.1` |
| Bare channel digit companion | bare `1`, `1(1)` right after an audio-track token (e.g. `DD5.1`, `DD 5 1`), consumed only when immediately following an audio token |
| Language marks | `chs cht eng english gb big5 zh-cn zh-tw` (stripped for video, kept for subtitles) |
| Multi-track | `n.audio naudio`, `multi 多音轨` |
| Release group | `mnhd-frds rarbg abm cmct yify btdx8 x264-abm fl 豆瓣中字 115`, mixed double fields like `chs-eng eng-bt4k` |
| Other | `repack proper short extras 合集 完整版 3d half-sbs` |

## 4. Boundary algorithm (token-level, never global regex)

```
For each filename:
  1. Split off the extension (.srt/.ass/.mkv …), keep the stem.
  2. Split tokens by '.'; first merge "audio token + immediately following digit 1/1(1)" into one token (fixes pitfall 3).
  3. Scan left to right for the first "technical token":
       - resolution/bit depth/source/codec/audio/multi-track/release group/other → boundary here
       - 4-digit year → record the year, keep the year itself; anything after it is technical
  4. Subtitle language variants (chs/cht/eng): not a boundary, keep; see the stop rule in pitfall 2.
  5. head = tokens before the boundary + year; standard name = head + (subtitle variant suffix) + extension.
  6. Conflict detection after computing the standard name (see below).
```

- Global regex replace (e.g. blindly deleting `\.1080p`, `\.10bit`) deletes "digits in non-technical positions" (sequel numbers, 101 Dalmatians etc.); a token-level ordered scan is mandatory.

## 5. Three pitfalls everyone hits (observed here)

### Pitfall 1: bare sequel numbers are not technical tokens

The trailing `2`/`3` in `Toy.Story.2`, `Jungle.Book.2`, `Brother.Bear.2`, `Cars.3` are sequel numbers and must be kept.
**Rule**: a bare digit is consumed as a channel companion only when "immediately following an audio token like DD5/DDP5" (see pitfall 3); everywhere else it is kept. Also `101` in `101.Dalmatians` is part of the title and matches no technical token anyway.

### Pitfall 2: subtitle language variants vs video technical segments — same token, different handling

A film often has several subtitles: `...2001.1080p.x265.Chs.srt`, `...2001.1080p.x265.Cht.srt`, `...2001.1080p.x265.Eng.srt`.
- For **video** files, `Chs/Eng` are release technical segments — drop them;
- For **subtitle** files, `Chs/Cht/Eng` are **variant keywords** — must be kept, otherwise all three subtitles collide after normalization and overwrite each other.

**Stop rule**: when scanning subtitle files, the technical chain stops at a language token and keeps it; but when the language token is immediately followed by a strong technical segment (mixed double fields like `CHS-ENG`, `ENG-BT4K`, or a source like YIFY), keep consuming the strong technical part and move the language variant to the variant suffix. If names still collide after cleaning, manually add a source suffix (e.g. `...2001.Cht.YIFY.srt`).

### Pitfall 3: DD5.1 is split into two tokens and the digit 1 is mistaken for a sequel

`DD5.1` split by `.` becomes `DD5` + `1`; if the bare-digit rule misfires, the `1` is left behind. During preprocessing, recognize audio tokens (regex `^ddp?5$`) and merge the following `1` or `1(1)` back into the audio token (`DD5.1`), so it neither enters head nor leaves a stray digit.

### Conflict detection (generic, same as the rename scripts)

- Multiple old names map to one new name (e.g. multilingual subtitles) → DUP_TARGET: auto-skip, or add a suffix per the variant rule; **never overwrite**.
- New name already exists and is not in this rename set → TARGET_EXISTS: skip and report.
- Original file no longer exists (changed mid-run) → OLD_MISSING: skip.
- Reference script `scripts/rename_clean.py` already has the full state machine (NO_TAIL/SAME/DUP_TARGET/TARGET_EXISTS/OLD_MISSING).

## 6. Execution order and safety

1. **Files before folders**: clean all video/subtitle/nfo filenames first (images skipped), then folder names; folder names use the same head algorithm as the main file (`Chinese.Title.English.Name.Year`), without language variants.
2. **Dry-run throughout**: output "preview rename count, actual rename count, skipped count, reason per skip", write a jsonl ledger.
3. Small pilot first (e.g. 5 folders), manually verify, then full run with `-Apply`.
4. Renaming is same-drive metadata work: instant, poorly rollback-able (can be reversed from the ledger); close players/scrapers before running.
5. Re-running should be idempotent: already-standard names produce no rename (0 rows in preview).
6. If byte-identical duplicate folders are found (1 case here: two Cinderella folders, each 2058 MB with the same film and subtitles), report only and list for confirmation — do not delete on your own (deletion belongs to the Stage 5 double-checked flow).

## 7. Real cases and idempotence

- Disney directory with 72 top-level folders: 19 had no video (Cinderella 3, Inside Out, Lion King 1/2/3, Toy Story 1/2, Mulan, Bolt etc. with only nfo/subtitles left) → listed then deleted; 53 with video kept.
- 214 preview renames → 203 files actually renamed after fixing the three bugs above; 53 folders renamed in sync to `Chinese.Title.English.Name.Year`; images skipped.
- Reference implementation (PowerShell): `scripts/ps/normalize_names.ps1` (files, dry/-Apply), `normalize_folders.ps1` (folders), `delete_empty_folders.ps1` (empty-dir list/delete).
- `.ps1` files containing Chinese must be saved as **UTF-8 BOM** (PowerShell 5.1 parses BOM-less scripts as GBK and errors).