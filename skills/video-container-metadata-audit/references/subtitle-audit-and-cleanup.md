# Extension Stage: Subtitle-Track Text Audit + Lossless Cleanup

The main flow (SKILL.md, six steps) only looks at the container layer. This document turns the two extension stages into a reusable flow:

- **Subtitle-track internal text audit**: extract ASS/SRT text and scan line by line to find referral cards written inside subtitles;
- **Lossless cleanup**: container-layer credits/covers are removed in place with `mkvpropedit`; ads inside subtitles are deleted at event level via `mkvmerge` stream-copy remux; audio/video are never re-encoded, and backups are made before replacement.

**Still not covered**: text inside PGS bitmap subtitles (`hdmv_pgs_subtitle`, needs OCR), watermarks/QR codes inside the picture (need frame sampling OCR). Both boundaries must be stated in the report before starting.

## 1. Tool dependencies

| Tool | Use | Missing hint |
|---|---|---|
| ffmpeg / ffprobe | intro/outro subtitle segment extraction, stream fingerprints, packet-count reconciliation | `winget install Gyan.FFmpeg`, add bin to PATH |
| mkvmerge / mkvextract | track table JSON, stream-copy remux, extracting subtitle tracks/attachments | install MKVToolNix, default `C:\Program Files\MKVToolNix` |
| mkvpropedit | in-place removal of cover attachments and container title (no remux) | same as above, ships with MKVToolNix |

The new scripts auto-detect via `scripts/_toolbox.py` on PATH and common install directories; if not found they print install hints and exit.

## 2. Operation sequence (audit → converge → clean → reconcile)

```text
Step 1  enumerate_videos.py        # main flow already produced video_paths.json
        filter_system_dirs.py      # optional: drop $Recycle.Bin / System Volume Information
Step 2  probe_all.py               # main flow produced probe_results.jsonl
        sub_survey.py              # ① subtitle track survey: text vs PGS → sub_survey.json
Step 3  sub_text_audit.py          # ② wide-net text-track scan → sub_audit_log.jsonl
        (manual convergence / sub_clean.py manifest filters with strong signatures)
Step 4  clean_container_tags.py    # ③a container layer: mkvpropedit removes ad cover attachments + container title
        sub_clean.py manifest      # ③b generate clean_manifest.json (strong-signature convergence)
        sub_clean.py batch         # ③c event-level remux + backup/replace
Step 5  verify_lossless.py          # ④ per-file (or sampled) original vs output reconciliation
Step 6  add "SubtitleAudit" and "CleanupLog" sheets to the delivered Excel (see deliverable-spec.md)
```

## 3. Subtitle survey (sub_survey.py)

From `probe_results.jsonl`, classify every subtitle track into three kinds:

| kind | ffprobe codec_name | Handling |
|---|---|---|
| `text` | subrip / ass / ssa / mov_text / webvtt | text extractable for scanning |
| `pgs` | hdmv_pgs_subtitle | bitmap; skipped by this flow, state in report |
| `other` | the rest | manual spot-check |

Output `sub_survey.json`: `{file path: [{idx, lang, codec, kind, title}]}`.
Look at the distribution before deciding effort: if PGS dominates and the user only asks about "subtitle ads", explain that the text-track workload is manageable.

## 4. Wide-net text audit (sub_text_audit.py)

### 4.1 Extraction strategy (path chosen by codec, hard-drive friendly)

- **Small MKV (default <25GB)**: mkvextract the whole text track, log `coverage=full`;
- **Large MKV**: ffmpeg extracts only the first 120s + last 900s, log `coverage=headtail`, middle not covered. Referral end cards sit at the end, Telegram/channel ads often at the start; `-ss` before `-i` for input seek, no full decode;
- **Non-MKV via ffmpeg**: ass/ssa/subrip/webvtt stream-copied in the same format; **mov_text cannot stream copy — transcode to srt and mark `transcoded=True`**; the transcoded output is for audit reading only, not for lossless cleanup;
- Any command rc≠0, or missing/empty output, raises immediately — no silent "0-byte file + ok log" misses; dur≤0 errors out directly;
- Results written line by line to `sub_audit_log.jsonl`, resumable after interruption (already-ok files skipped).

### 4.2 Wide-net ≠ conclusion

The script uses a wide word list ("频道/资源/关注/网址/二维码/…") + URL regex to pull candidates, split into:

- `A`: referral candidates (**must be converged with strong signatures again, see section 5**);
- `B`: fansub/ripper credit candidates (mostly should be kept, see 5.3).

Never use wide-net A as a deletion list directly — deleting feature dialogue by mistake is irreversible.

### 4.3 Extraction and parsing notes

- ASS: parse only `Dialogue:` lines, split on commas into 10 fields, field 10 is the text; strip `{\...}` effect tags first; a subtitle with `\N` line breaks may be merged into one Dialogue — match the whole text when scanning.
- SRT: split blocks by blank lines: index + timeline + text; must renumber after cleaning.
- Text encoding is mostly UTF-8 (possibly with BOM); read uniformly as `utf-8-sig`, write cleaned files as `utf-8` without BOM.

## 5. Strong-signature convergence (real ads vs false positives)

### 5.1 Strong signatures (hit → real ad)

> The single copy is `_toolbox.SUBTITLE_AD_PATTERNS` and `is_subtitle_ad()`; sub_clean
> reuses them directly — never write both places.

```text
195383233                      # QQ number of the 老K end card
更多影视信息 / 更多影視資訊
封装：老K / 影片封装：老K  (regex: 封装[：:\s]*老\s*[kｋ], full-width ｋ too)
lapum / canal telegram         # Portuguese release-group Telegram referral (t.me/xxx is the same class)
```

Two real cases:

1. **Chinese ASS 老K end card (several films)**: two Dialogue lines at the end — `影片封装：老K` and `更多影视信息 关注QQ 195383233 个性签名 总链接`;
2. **Foreign-language SRT whole-track referral**: a Deadpool 2 Portuguese SRT track containing only `CANAL TELEGRAM: @LAPUMiAHD`, no feature subtitles, and set as forced default — this class is **dropped as a whole track**, not event-deleted.

### 5.2 False positives that must be kept (rather not delete than delete wrongly)

| False-positive text | Why it's not an ad |
|---|---|
| `号角日报 TheDailyBugle.net` (Spider-Man) | fictional news site inside the film — dialogue/media name |
| `你能换个频道吗 / Can you change the station?` (Dark Phoenix) | "频道" triggers the wide list, but it's dialogue |
| `知识和资源`, generic `资源` | no contact info, no referral context — not an ad |
| "老" in `老兄 / 老师 / 老朋友` | the single character "老" never hits on its own |
| Ordinary URLs in dialogue other than `t.me` | judge in context manually; wide net pulls first, then excludes |

### 5.3 Class B fansub credits: kept by default

`翻译 / 翻译：Aaron Wu / 校对 / 时间轴 / 后期 / 片源 / 特效` etc. are fansub production credits — source credits (consistent with main-flow class B); unless the user explicitly asks to strip credits, do not delete. `sub_clean` handles only the 5.1 strong signatures and never touches these words.

## 6. Two lossless cleanup routes (chosen by target, never mixed)

### 6.1 Container layer: clean_container_tags.py (mkvpropedit in-place)

Applies to: suspicious cover image attachments, release-group/referral credits in the container `title`.

- Only edits container metadata — **no remux, never touches audio/video streams**, fast;
- Running without a list = DRY RUN, only generates `cleanup_plan.json`; after manual confirmation (covers extracted and confirmed first), execute with the list;
- List schema:

```json
[
  {"path": r"...", "mode": "image_attachments", "del_title": true},
  {"path": r"...", "mode": "name_keywords", "keywords": ["老K", "QQ"], "del_title": true}
]
```

- Font attachments (ttf/otf/ttc) are not in the deletion scope;
- Each step reconciles with ffprobe fingerprints (main video count / audio count / subtitle count / duration) and writes `cleanup_log.jsonl`, resumable.

### 6.2 Subtitle event level: sub_clean.py (mkvmerge stream-copy remux)

Applies to: ad Dialogue lines / SRT blocks inside subtitle tracks.

Details:

1. `mkvmerge -J` gets the track table; iterate all text subtitle tracks (PGS skipped as-is);
2. Extract the track text → ASS deletes hit lines, SRT deletes blocks and renumbers;
3. **Tracks whose event count is 0 after cleaning are dropped entirely** (pure referral tracks); other tracks become external inputs after cleaning;
4. Remux command notes:
   - **Never pass -y/--yes**: in mkvmerge, -y is the short form of --sync, and this version has no --yes either. Pre-delete any same-name output before running (so no overwrite prompt appears); the unified runner uses stdin=DEVNULL, see pitfalls;
   - `--subtitle-tracks` whitelist keeps unmodified subtitles (incl. PGS);
   - For each external cleaned subtitle write back `--language / --track-name`, and write back all **seven disposition flags** item by item (--default-track-flag / --forced-display-flag / --hearing-impaired-flag / --visual-impaired-flag / --text-descriptions-flag / --original-flag / --commentary-flag; parameter names per --help); track-level tags via `--tags` by TrackUID;
   - `--track-order` follows original track positions — deleted tracks omitted, replaced tracks inserted back in place, avoiding subtitle order scrambling;
   - No encoding parameters in the command → video/audio/PGS all stream-copied.
5. Only after checks pass run `finalize`: same-volume `shutil.move` the original to the backup root (keeping relative directory structure; same-volume move is a rename, instant, no extra space), rename the output back to the original name; refuse to overwrite an existing backup, preventing a second cleanup from overwriting a clean file.

## 7. Integrity reconciliation (verify_lossless.py)

Reconciliation is mandatory after cleanup; evidence strength from weak to strong:

| Item | Basis | Pass criterion |
|---|---|---|
| Duration | ffprobe format.duration | diff ≤ 0.1s |
| Stream fingerprints | fingerprint including disposition, aligned in two passes (same position first, then global) — not hard zip alignment | video/audio identical item by item |
| Packet count (strong evidence) | `ffprobe -count_packets`, summed by codec_type/codec_name | audio/video packet counts exactly equal |
| Subtitle events | extract the output text track and count | output = original events − deleted ads |
| Residual ads | run strong signatures on the output text track again | 0 hits |

Event reconciliation depends on mkvextract (MKV only); non-MKV inputs automatically skip event reconciliation and say so explicitly; the other items (duration/fingerprints/packets) run as usual, and a skip is not a failure.

**Size misconception**: PowerShell `/1GB` is 2^30 (GiB), list sizes usually use `/1e9` (decimal GB); deleting a few text subtitle lines shrinks the output by only a few KB, and remux headers introduce small byte differences too. **Small size changes ≠ lost streams — packet-count alignment is the hard evidence**.

## 8. Backup and rollback

- Backup root defaults to `<source drive>:\_字幕广告备份\` (overridable with `--backup-dir`);
- Structure: backup root + original relative path; do not delete backups until the user confirms playback per file;
- Rollback = move the backup file back over the output;
- `cleanup_log.jsonl` (container layer) and `sub_clean_log.jsonl` (subtitle layer) record per-file deleted items, track counts, duration and backup path for the delivery sheets.

## 9. Delivery add-on semantics

- "SubtitleAudit" sheet: file, size, text tracks, PGS tracks, candidate A count, B credit count, converged real ad tracks, action (delete events / drop track / keep);
- "CleanupLog" sheet: file, script, deleted events, dropped tracks, track count before/after, duration, reconciliation result, backup path;
- The report body must state: PGS bitmap subtitles and picture watermarks are not covered; backup location and the advice to delete backups after confirmation.