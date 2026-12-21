# Non-Video Payload Inspection

> Stage 4: beyond video containers, a library holds many external subtitles, images, documents, archives, ad PDFs/txt/html/torrent and backup leftovers — these may also carry referral ads or QR codes. This file records enumeration, classification scanning, visual judgement and handling of non-video files.
> Editing/cleanup semantics for external subtitles are in [`cleaning-cookbook.md`](cleaning-cookbook.md) section 9.

## Contents
1. [Two inspection rounds in this library](#1-two-inspection-rounds-in-this-library)
2. [Enumeration: everything minus the video set](#2-enumeration-everything-minus-the-video-set)
3. [Text-like scanning](#3-text-like-scanning)
4. [Image dedupe and visual judgement](#4-image-dedupe-and-visual-judgement)
5. [Documents / archives / others](#5-documents--archives--others)
6. [Handling: external subtitle cleanup](#6-handling-external-subtitle-cleanup)
7. [Undisputed junk deletion (delete_safe)](#7-undisputed-junk-deletion-delete_safe)
8. [External ad-file deletion (external_clean, early round)](#8-external-ad-file-deletion-external_clean-early-round)
9. [Results summary for this library](#9-results-summary-for-this-library)

## 1. Two inspection rounds in this library

Non-video problems in a big library are scattered across places and forms; this library actually did two rounds:

- **Early round (`findings.json` combined findings)**: targeted checks by known ad signatures, producing a combined findings ledger `findings.json` covering chapter ads, filename tails, external ad files (pdf/txt/html/torrent), subtitle branding, cover ads, container tool signatures etc.; the backup drive still existed then, and external ads were deleted via `external_clean.py`.
- **Late round (full)**: `os.walk` everything minus the video set → 2160 non-video files, each scanned as text/image, covering external subtitles, QR images, promo docx and backup leftovers, handled via `clean_external_subs.py` / `delete_safe.py`.

The two rounds complement each other: the early round finds fast by signature, the late full round guarantees nothing is missed. Both follow "dry-run/record first → safety checks → delete after authorization".

## 2. Enumeration: everything minus the video set

- `os.walk` everything on the media disk (with `\\?\`); turn the latest official video manifest (`all_videos_v5.csv` abspath, normalized by `os.path.normpath`) into a set; **everything − video set = non-video set**.
- Each record has `ap/rel/ext/size`, output `nonvideo_files.json`; count and total size (MB) by extension.
- Scale here: 2160 non-video files / 351.46 GiB. Reference script `enumerate_nonvideo.py`.

## 3. Text-like scanning

- Text extension set: `nfo srt ass ssa smi subbak torrent cue txt md html htm url xml m3u ini`.
- **Encoding detection**: BOM (UTF-16) → try `utf-8-sig/utf-8/gbk/big5/latin-1` in order, avoiding misses from Chinese mojibake.
- Reuse the cleanup engine's regex sets: ATOK (strong referral words), CONTACT, PROMO, TOOLTOK (tool whitelist), DISCLAIM, plus a generic URL regex fallback.
- Each hit records **type (atok/contact/promo/url) + ~42 characters of context around the hit** for manual review; dedupe per text; also count tool-signature files and disclaimer files.
- Output `nonvideo_text_scan.json`; errors (cannot open / encoding anomaly) counted separately.
- Reference script `scan_nonvideo_text.py` (imports the regexes from `clean_ads_v5` directly).

## 4. Image dedupe and visual judgement

- Image extensions: `jpg jpeg png jfif`; read each file's bytes and compute **md5 to dedupe**; copy unique images to workdir `nonvideo_covers\<md5><ext>` (read-only on the media disk; copies are for viewing).
- Open with PIL for width/height and record dimensions (e.g. flag long edge >1500px); unopenable ones are marked broken.
- **md5 only dedupes, it does not judge content**: every unique image must be visually Read and classified: official poster/still, ad/referral image, QR image, unknown/damaged.
- Images here: 368 unique images (non-video side), of which 8 QR ad images:
  - "Quark group number" images in 7 The Lord of the Rings folders (md5 `7feb1c04…`);
  - Titanic's "link3.cc share promoter" image (md5 `84a77982…`).
- Non-image formats stored with an image extension that PIL cannot open (e.g. a 385KB 龙之谷 "image" that is not an image) are listed separately and not auto-deleted.
- Reference scripts `dedup_nonvideo_images.py`, `classify_images.py`.

## 5. Documents / archives / others

- `.docx/.doc/.txt/.pdf` etc.: unpack/read the text and apply the same referral regexes (docx is a zip, read `word/document.xml`).
  - Here: 1 promo document `00教你一周时间升到云盘达人3级，免费解锁5T容量.docx`.
- Repeated fixed-name ad PDFs (e.g. "更多资源请打开，长期刷新.pdf"), Hao4K-like txt/html, referral `.torrent` etc. are judged by filename and content and deleted in a separate batch (see section 8).
- Archives and url shortcuts are judged by filename and inner text; backup leftovers in section 7.
- Reference scripts `inspect_docs.py`, `inspect_images.py`, `check_subbak.py`.

## 6. Handling: external subtitle cleanup

- **Prefer "drop ad cues, keep the feature" over deleting whole files**: go through `clean_external_subs.py` (encoding detection, block parsing, three safety gates, SKIP for style names/graphic subtitles — see cookbook section 9).
- Here 17 external ad subtitles: 13 CLEANED (ads dropped, keep ratio 99.5–99.9%), 3 SKIP_STYLE_NAME (ads only in style names, not displayed), 1 SKIP_GRAPHIC (bitmap subtitle).
- Results in `external_sub_clean_result.json`: fields `rel/status/ext/enc/total/removed/keep_pct`.

## 7. Undisputed junk deletion (delete_safe)

For files confirmed as ads/junk unrelated to the feature, delete permanently with `delete_safe.py` after writing `delete_manifest.json`:

- **Pure ads**: QR ad images (located by md5 set), promo docx.
- **Tool backup/temp leftovers**: `.subbak/.chbak/.covbak` (backups produced by cleanup tools), `.adctmp` (leftover from an interrupted cleanup).
- **Key safety gate**: before deleting `.subbak/.chbak/.covbak` backups, **must `assert` the corresponding original file exists** (path without the suffix) — abort everything immediately if the original is missing, avoiding deleting the last copy when "the feature is actually gone and only the backup remains".
- Output `delete_result.json`: ok/fail/freed_gb/fails. Here 119 files / 4.84 GB (9 pure ads + 110 backup leftovers).
- Permanent deletion (`os.remove`, no Recycle Bin) is irreversible; check path and type before deleting, delete only confirmed classes.

## 8. External ad-file deletion (external_clean, early round)

For fixed-form external ads (here 56 files: 52 "more resources" PDFs + 1 Hao4K.txt + 1 4K UHD release html + 2 torrents), use `external_clean.py`:

- **Dry-run by default** (check only); `--apply` performs `os.remove`.
- Before deletion, verify per entry: **exact basename whitelist match** (avoid deleting legitimate files of the same name), full path, recorded size and byte md5, and check whether a backup-drive copy exists (when backup drive G still existed this allowed rollback).
- Explicitly keep `legal_pdf` (e.g. 2 legitimate Avatar PDFs); the script never touches them.
- Results in `external_clean_result.jsonl`, status NAME_MISMATCH / MISSING / WOULD_DELETE / DELETED / DEL_FAIL. Here all 56 were DELETED (executed while the backup drive still existed).
- If the backup drive is gone, deleting this batch of pure ad files is irreversible — all the more reason to dry-run and check basename and md5 first.

## 9. Results summary for this library

- 26 ad/referral items = 17 external ad subtitles (13 cleaned + 4 kept) + 8 QR images + 1 promo docx; the 8 images + 1 docx were deleted in the undisputed batch, external subtitles handled per section 6.
- 56 external ad files (pdf/txt/html/torrent) deleted in the early round.
- 119 undisputed junk files (9 ads + 110 backup leftovers) deleted / 4.84 GB.
- All handling recorded in an xlsx ledger ("Video library non-video payload inspection ledger"); deletion is irreversible and requires authorization.