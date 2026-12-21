# Full-Library Enumeration and Playback Health Check

> Detailed methods for Stage 1: establishing the authoritative full-library manifest, per-file container probing, playback-integrity verification, identifying dead files, and using frame sampling / perceptual hashing to help judge concatenated segments. Everything is read-only on the media disk; results go to the workdir.

## Contents
1. [Full-library enumeration (authoritative manifest)](#1-full-library-enumeration-authoritative-manifest)
2. [Incremental version comparison](#2-incremental-version-comparison)
3. [Container probing](#3-container-probing)
4. [Playback-integrity verification](#4-playback-integrity-verification)
5. [False-positive filtering and dead-file judgement](#5-false-positive-filtering-and-dead-file-judgement)
6. [Frame sampling / perceptual hash aids](#6-frame-sampling--perceptual-hash-aids)

## 1. Full-library enumeration (authoritative manifest)

- `os.walk` over the media root, adding the `\\?\` prefix uniformly for very long paths (Windows 260-char limit).
- Video extension whitelist (containers and disc images): `mp4 m4v mkv ts m2ts mts flv avi rmvb rm mov wmv mpg mpeg vob webm 3gp f4v iso bin`, where `iso/bin` get `is_disc=1`.
- **Unfinished downloads** are identified separately and excluded from the main manifest: extensions/double extensions matching `.!ut .!qb .part .tmp .crdownload .xltd .downloading .bc! .bts .td .dltmp .partial .filepart .aria2 .jc .!bc .bt.td .td.cfg .qbt .qkdownloading` etc.; for double extensions (e.g. `xxx.mp4.part`) strip the temp suffix before `looks_video`.
- Output `all_videos_vX.csv`, **utf-8-sig** (with BOM so Excel opens it without mojibake), fields `abspath,relpath,name,size_bytes,mtime,ext,is_disc`; sorted by relpath; also output the extension distribution and total size (TiB).
- Reference script: `enumerate_v5.py`.

## 2. Incremental version comparison

When the library changes, enumerate incrementally as v2/v3/… instead of recomputing everything:
- Take the previous manifest minus the "confirmed deleted set" as the **baseline** (e.g. `v4 − deleted 58`).
- Produce three diff classes and print each: added (+), missing (−), size changed (~).
- All later scans/cleanup use the **latest manifest as authoritative**; after files are moved old paths become invalid — the actual path (`ap`) in the probed container scan results (`ad_content_scan_v5.jsonl`) is the currently valid path.

## 3. Container probing

- Per file: `ffprobe -v error -print_format json -show_format -show_streams -show_chapters`.
- Parse failure, 0 streams, missing/abnormal duration, unparseable JSON are marked probe failures and counted separately (target: 0 failures).
- Record each stream's `codec_type/codec_name/width/height/channels/sample_rate/language/tags` as the common source of truth for later quality comparison, subtitle/cover scanning and cleanup verification.
- Reference script: `probe_all_v5.py`.

## 4. Playback-integrity verification

Two-level judgement; **never declare dead from a single metric**:

1. **Strict mode**: `ffmpeg -v error -xerror -i in -f null -` (`-xerror` stops on first error, non-zero return).
2. **Tolerant mode**: drop `-xerror`, use `-progress pipe:1` to read `out_time` / `out_time_ms` and compute the **actual decoded coverage** (coverage = decoded duration / total duration), and sample frames around error positions to see whether the picture is fine.
3. After moving/reorganizing, verify files sorted by size **smallest first** (small before large exposes problems quickly), with a generous timeout per file (e.g. 1800s).
4. For remuxed outputs use `-map 0:v? -map 0:a? -map 0:s? -c copy -f null -` — demux only, no re-encode. Reference script: `verify_play.py`.

## 5. False-positive filtering and dead-file judgement

- **Must filter** `non monotonically increasing dts`: harmless warning; strip it from stderr lines before judging errors.
- **Old-format false positives**: RealMedia (`.rm/.rm1`) and old FLV (`.flv1`) under `-xerror` often report things like `Invalid stream index` due to container tail index / missing PTS; as long as tolerant coverage is 100% and sampled frames look fine, judge playable.
- **True dead file**: only files that fail at the ffprobe level (cannot even open the container) and cannot reach coverage even in tolerant mode.
- Final classification (`final_playback_classification.json`): cant (truly dead) / trunc (tail truncated) / iso (disc image) / warn (has warnings but playable) / harmless (false positive).
- **Deep diagnosis before routing**: for still-suspicious files run full decode and full-file demux separately.
  - In this library 18 files reported `TAIL_TRUNCATED` (tail truncated) but **all passed full-file demux (DEMUX_OK)** — judged playable, not dead.
  - A few damaged files (e.g. 2 猪猪侠 episodes missing the beginning) have a manually repaired version (filename with 【已修复-缺…】): keep the repaired file and send the damaged original to the Recycle Bin (confirm the repair exists and is non-empty before deleting, see safety-verification).
  - In this library 58 truly dead files (57 Pleasant Goat series + 1 猪猪侠, failing at ffprobe level) → Recycle Bin and produce a "sources to re-download" list.
- Verification results in `verify_play_result.json` (total/bad); xlsx ledgers for unplayable, independent re-test and to-re-download separately.

## 6. Frame sampling / perceptual hash aids

Some "suspected duplicate / concatenated" questions cannot be answered by ffprobe alone; they need visual evidence:

- **Frame sampling**: `ffmpeg -ss <t> -i in -frames:v 1 -vf scale=960:-2 out.jpg`; compare two versions at the same timestamp (e.g. third-party 4K60 vs main-library version) to judge AI interpolation / picture identity.
- **dhash perceptual hash** (PIL): grayscale → resize to 9×8 (`(size,size-1)`) → compare adjacent pixels into a hash; smaller Hamming distance means more similar.
  ```python
  def dhash(p,size=9):
      img=Image.open(p).convert("L").resize((size,size-1),Image.LANCZOS);px=list(img.getdata());h=0
      for r in range(size-1):
          for c in range(size-1):
              h=(h<<1)|(1 if px[r*size+c]>px[r*size+c+1] else 0)
      return h
  def ham(a,b):return bin(a^b).count("1")
  ```
- **Multi-frame voting**: sample several timestamps per episode (e.g. 3 frames each), compute distances to every main-library episode frame by frame, and decide ownership by "votes".
- Case in this library: episodes 32/33/61 of the Northeast-dialect version each contain two segments; the second segment's dhash distances are 17–58 (not a duplicate), with complete opening/ending and unique footage carrying a "顶峰" watermark and dialect subtitles — therefore **not deleted, kept**.
- Reference scripts: `match_frames.py`, `extract_match_frames.py`, `grab_4k60.py`.