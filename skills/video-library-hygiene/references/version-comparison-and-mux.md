# Multi-Version Comparison and Lossless Merge (complementary versions of one film)

> A film library often holds several versions of one film (UHD Blu-ray REMUX, iTunes/AMZN WEB-DL, x265 re-encode, cropped-black-bars edition, etc.). Stage 5 handles "duplicate → delete"; this file handles the more common other case: **each version has advantages (one has the better video, the other has all audio/subtitles)** — compare dimension by dimension, judge same-source, pick the best video as base, mux the missing audio/subtitles in losslessly with mkvmerge, and fill in missing episodes.
> Stream copy throughout, no re-encoding.

## Contents
1. [Comparison dimensions summary](#1-comparison-dimensions-summary)
2. [ffprobe comparison commands](#2-ffprobe-comparison-commands)
3. [HDR tier judgement (must read frame SEI)](#3-hdr-tier-judgement-must-read-frame-sei)
4. [Same-source judgement](#4-same-source-judgement)
5. [Version trade-off advice](#5-version-trade-off-advice)
6. [Lossless merge with mkvmerge](#6-lossless-merge-with-mkvmerge)
7. [Moving in missing films](#7-moving-in-missing-films)
8. [Real cases](#8-real-cases)

## 1. Comparison dimensions summary

| Dimension | What to look at | Typical differences |
|---|---|---|
| Source/version | filename, format tags, `_STATISTICS_WRITING_APP` | BluRay REMUX / iT WEB-DL / AMZN WEB-DL / re-encode |
| Resolution/frame | width×height, DAR | full frame 3840×2160 vs **cropped black bars** 3832×1600 / 3840×1598 |
| Codec/level | codec, profile, level, pix_fmt | HEVC Main10; Level 5.0 (streaming) vs 5.2 (disc) |
| Bitrate | video-stream BPS, format bit_rate | streaming 24 Mbps vs disc 50–80 Mbps |
| Frame rate/count/duration | r_frame_rate, NUMBER_OF_FRAMES, DURATION | same frame rate but a few dozen frames apart (see below) |
| HDR | color space, mastering metadata, MaxCLL/MaxFALL, HDR10+/DoVi | HDR10 static vs HDR10+ dynamic vs Dolby Vision |
| Audio | per-track codec/channels/bitrate/language/title | disc TrueHD vs streaming E-AC3; Mandarin/Cantonese present or not |
| Subtitles | count, type (srt/ass/PGS), language | internal PGS Chinese vs external srt; language count |
| Attachments/chapters | attachments, chapters | covers, fonts, chapters |

- Output script `scripts/ps/compare_versions.ps1`: runs ffprobe JSON on both files and prints a per-track summary by the table above.

## 2. ffprobe comparison commands

```powershell
# full JSON (machine-readable)
ffprobe -v error -show_format -show_streams -of json in.mkv > probe.json
# human-readable stream list (with disposition flags default/original/dub/hearing impaired)
ffprobe -hide_banner in.mkv 2>&1
```

- Key video-stream values: `width,height,pix_fmt,color_transfer(smpte2084=HDR),profile,level,r_frame_rate`; in MKV the bitrate is in tags `BPS`, frame count in `NUMBER_OF_FRAMES`, duration in `DURATION` (top-level `bit_rate` may be absent).
- Multi-track summaries: parse the JSON in PowerShell, loop over `$j.streams`, group by `codec_type` and print.

## 3. HDR tier judgement (must read frame SEI)

- **Pitfall**: stream-level `side_data_list` from `-show_streams` is often empty for HEVC in MKV; Mastering/CLL/HDR10+ metadata lives in **frame SEI**, so use `-show_frames` to read a few frames during the feature:

```powershell
ffprobe -v error -select_streams v:0 -show_frames -read_intervals '120%+#5' -of json in.mkv
```

- Meaning of the three side_data_type values:
  - `Mastering display metadata`: mastering primaries coordinates + white point + `max_luminance` (peak nit, `10000000/10000`=1000nit) + `min_luminance` (black level, `50/10000`=0.005nit, `1/10000`=0.0001nit).
  - `Content light level metadata`: `max_content`=MaxCLL, `max_average`=MaxFALL.
  - `HDR Dynamic Metadata SMPTE2094-40 (HDR10+)`: **presence of this entry means HDR10+ dynamic metadata**; absent means HDR10 static only.
  - Dolby Vision: stream-level `DOVI`/Profile mark (Profile 8.1 single-layer RPU etc.); keep the RPU with mkvmerge when merging.
- **Identical mastering primaries coordinates** in both versions mean the same master was transcoded; different MaxCLL/FALL come from re-mapping by each release line.

## 4. Same-source judgement

Decide whether two versions are "different releases of the same film" (not different cuts/extended editions) by this combination of evidence:

1. **Same duration** (to the second; container DURATION within <1s).
2. **Frame count**: with the same frame rate the counts should match; a difference of dozens to hundreds of frames with **the same duration** is usually different duplicate-frame policies on static logo/black/credits segments (iTunes often pads with duplicate frames), not a content difference.
3. **Identical mastering color coordinates** (red/green/blue/white point exactly equal).
4. **Frame sampling**: one frame at the start, ~20s, the end-credit scene and the last 3s to confirm identical picture (see the HDR sampling command below).
5. (Optional) **audio byte comparison**: `ffmpeg -map 0:a:0 -c copy` to extract the raw bitstream and SHA256; same codec and bitrate may still be different files (start padding/containerization), so a differing hash only means "not the same bitstream file" — perceptually they may be equivalent, not a basis for "better".

**HDR frames cannot be extracted directly** (all black); tonemap to SDR first:

```powershell
$vf = "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0," +
      "zscale=t=bt709:m=bt709:r=tv,format=yuv420p,scale=960:-1"
ffmpeg -y -v error -ss 120 -i in.mkv -frames:v 1 -vf $vf out.png
```

## 5. Version trade-off advice

- **Video**: generally prefer the disc REMUX (3×+ bitrate, full frame, higher level); the streaming version's cropped bars have no viewing impact (players add black bars automatically) but its bitrate is lower and dark-scene detail weaker.
- **HDR format**: HDR10+ only helps on HDR10+-capable devices; on ordinary HDR10 devices the REMUX is more stable. Dolby Vision requires display support.
- **Audio**: TrueHD next-gen lossless > DTS-HD MA > E-AC3/AC3 lossy; streaming usually only has E-AC3 Atmos. Mandarin/Cantonese/Taiwanese dubs are scarce and worth muxing in (see below).
- **Subtitles**: dozens of dub subtitles from a disc are of little value to Chinese users; Simplified Chinese / Traditional Chinese / styled Chinese are the priorities.
- The usual conclusion: **use the REMUX video as base, mux in Mandarin/Cantonese audio and Chinese PGS subtitles unique to the re-encode/streaming version**.

## 6. Lossless merge with mkvmerge

Use the "base" (best video version) as input 0, take the other version as a track source with `--no-video` to take only audio/subtitles:

```powershell
$mkv = "C:\Program Files\MKVToolNix\mkvmerge.exe"   # note: usually not on PATH
$argList = @(
  '-o', $out,
  '--title', '',
  $base,                              # base: keep all its video/original audio/original subtitles/chapters/covers
  '--no-video',                       # no video from the second and later inputs
  $donor,                             # track source
  '--track-order', "0:0,0:1,..."      # explicit track order when needed
)
& $mkv @argList                       # must use the call operator, not Start-Process (see pitfalls)
```

Notes:
- `mkvmerge` stream-copies by default, **no re-encoding**; set language/title/default flags on muxed-in tracks with `--language`, `--track-name`, `--default-track`, `--forced-track`.
- The base's video/original audio/chapters/attachments are all kept by default; only append tracks unique to the donor.
- Output to **another drive with enough space** (disc-level single files are 60–80 GB; the media drive may not fit).
- Run per film sequentially (hard drive), redirect logs per film `*> mux_log.txt`, never concurrently.

**Post-merge verification (in addition to the common verification chain)**:
1. The video track is still the base's (resolution/bitrate/frame count match the base).
2. Merged track count = base track count + expected new audio/subtitle tracks; language tags correct.
3. Duration matches the base (diff ≤2s).
4. Full-file demux: `ffmpeg -v error -i out -map 0:v? -map 0:a? -map 0:s? -c copy -f null -` with 0 errors after filtering dts.
5. Sample 1–2 frames to confirm the picture is fine, and sample the audio track to confirm it plays.

## 7. Moving in missing films

- When two collections complement each other, missing single films (e.g. one collection has only 6, the other 2 are in an old collection) must be moved into the target collection.
- **Same-drive move** = directory rename, instant, zero copy (`Move-Item` / `os.rename`); **cross-drive move** = copy + verify + delete source — tens of GB per film takes a while, run in the background and verify sizes.
- Rename moved-in files per the target collection's numbering/naming convention (e.g. `04.Title.2160p.…mkv`) to keep the series tidy.
- After a cross-drive move verify: size equals the source, ffprobe parses, source deleted.

## 8. Real cases

**Case A: 8 Harry Potter films** (beAst re-encode collection vs UHD REMUX collection)
- Re-encode: 8 films x265 Main10, cropped bars 3840×1598/1600, HDR10 + Dolby Vision, with Shanghai-dub Mandarin DTS-HD MA / Taiwanese AC3 / Hong Kong Cantonese AC3, ~15 PGS Chinese subtitle tracks each; REMUX: full 2160p, HDR10 only, bitrate 49–72 Mbps, no Mandarin/Cantonese, external Chinese subtitles, and at that time missing film 4, with film 8's folder holding only subtitles.
- Check: mastering color coordinates / duration / frame counts match on both sides → same source.
- Action: use the 6 REMUX films as base, mux in the re-encode's 3 Mandarin/Cantonese audio tracks + Chinese PGS subtitles losslessly with mkvmerge; move films 4 and 8 (missing) from the re-encode across drives into the target collection numbered 04/08. Final: 8 films, 479.56 GB, zero re-encoding.

**Case B: two versions of the same 2026 film**
- A: iTunes WEB-DL, 3832×1600 cropped bars, Level 5.0, video 24.2 Mbps, **HDR10+ dynamic** (MaxCLL 705/FALL 336), E-AC3 Atmos 768k, 6 subtitle tracks; B: 3840×2160 full frame, Level 5.2, video 78.0 Mbps, HDR10 only (MaxCLL 452/FALL 312), same-spec E-AC3 Atmos, 39 subtitle tracks.
- Frame sampling confirmed identical picture at start and end-credit scene; audio hashes differ (each encapsulated its own E-AC3) but specs are equivalent.
- Conclusion: ordinary devices keep B (higher bitrate, full frame); HDR10+ devices may keep A. Audio and Chinese subtitles have low complementary value; no merge needed.

## Pitfalls (Windows/PowerShell)

- **mkvmerge is usually not on PATH**: use the full path `C:\Program Files\MKVToolNix\mkvmerge.exe`; even if ffprobe is on PATH, confirm with `ffprobe -version`.
- **Do not pass arguments with spaces/Chinese/& via Start-Process**: its escaping is buggy and drops tracks; use the call operator `& $exe @argList` (argument array).
- **PowerShell 5.1 parses BOM-less .ps1 as GBK** — scripts containing Chinese will fail to parse; after writing, re-save as **UTF-8 BOM** with `[System.IO.File]::WriteAllText($p,$text,(New-Object System.Text.UTF8Encoding($true)))`.
- Seeking in large files (e.g. locating the end of a 73GB mkv) is slow and a single command may time out; run in the background.
- Reading very large MKVs occasionally logs `invalid as first byte of an EBML number` — usually a harmless ffmpeg sequential-read parsing warning, fine as long as the output is complete and demux verification passes.