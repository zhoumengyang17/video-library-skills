# mkvmerge -J Field Map and Probing Pitfalls

## Contents
1. [Command and output structure](#1-command-and-output-structure)
2. [Spec field quick reference](#2-spec-field-quick-reference)
3. [HDR/color fields](#3-hdrcolor-fields)
4. [Common pitfalls](#4-common-pitfalls)
5. [Mapping to ffprobe](#5-mapping-to-ffprobe)

## 1. Command and output structure

```
mkvmerge -J <file.mkv>     # outputs JSON, reads container header only; no decoding, no full-file scan
```

Top-level structure:
- `tracks`: array of tracks, each with `type` (video/audio/subtitles), `codec`, `properties`.
- `container.properties.duration`: duration, **in nanoseconds (ns)**; /1e9 gives seconds.
- `chapters`: chapter array, `num_entries` is the chapter count.
- `attachments`: attachment array, `file_name` is the attachment name (fonts/covers).
- File size is not in the JSON — get it separately with `os.path.getsize`.

## 2. Spec field quick reference

| Spec | Field (in video track properties) | Notes |
|---|---|---|
| Resolution | `pixel_dimensions`, fallback `display_dimensions` | string like `"3840x2160"`, split it yourself |
| Bitrate | `tag_bps` | bps, /1e6 for Mbps; may be missing |
| Frame count | `tag_number_of_frames` | string, cast to int |
| Video stream bytes | `tag_number_of_bytes` | used to compute bitrate when tag missing |
| Frame rate | `default_duration` | fps = 1e9 / default_duration |
| Codec | track-level `codec` | e.g. HEVC/H.265, AVC/H.264 |

Audio track properties: `language`, `audio_channels`, `track_name`.
Subtitle track properties: `language`, `track_name`; `codec` distinguishes SubStationAlpha (ASS), HDMV PGS (bitmap), SRT.

## 3. HDR/color fields

Video track properties color fields:
- `color_primaries`: **9 = BT.2020 wide gamut**.
- `color_transfer_characteristics`: **16 = PQ (SMPTE 2084)**, i.e. the HDR transfer function.
- `color_matrix_coefficients`, `color_range`: matrix coefficients and range.
- Dolby Vision RPU may be in a `dovi` field (names differ across versions; flag if present).

Decision: `color_primaries==9` and `color_transfer_characteristics==16` means HDR (BT.2020 + PQ); both missing means SDR/no tag. Container tags may be missing (after remuxing) — verify via frame SEI if needed, but the spec report goes by container fields and states so.

## 4. Common pitfalls

- **Field values are strings not numbers**: `pixel_dimensions` is `"3840x2160"`, not width/height.
- **Duration is at container level, in ns**, not on the video track; don't confuse with track-level DURATION.
- **Bitrate may lack a tag**: `tag_bps` may be missing after remux — fall back to `tag_number_of_bytes×8/duration`, and if still missing write "no BPS tag"; don't estimate by subtracting audio from overall file bitrate (lossless audio often lacks bit_rate and inflates the estimate).
- Tolerate empty track names: `track_name` may be None — show blank, not `「」` or an error.
- Probing a large file only reads the header so it's fast; but mkvmerge is usually not on PATH — use the full path or probe common dirs first.
- Prefix long paths with `\\?\`; set a timeout on `subprocess`; keep error messages in failed rows.

## 5. Mapping to ffprobe

| Spec | mkvmerge | ffprobe |
|---|---|---|
| Duration | container.properties.duration(ns) | format.duration(seconds) |
| Resolution | pixel_dimensions(string) | stream.width/height |
| Bitrate | tag_bps | tags.BPS / bit_rate |
| Frame count | tag_number_of_frames | tags.NUMBER_OF_FRAMES |
| HDR | color_* fields | stream-level often empty; needs -show_frames to read SEI |

Where ffprobe is unavailable, `mkvmerge -J` covers every field a spec report needs; both read container level only and do not verify picture content (playback/decode verification belongs to other skills).