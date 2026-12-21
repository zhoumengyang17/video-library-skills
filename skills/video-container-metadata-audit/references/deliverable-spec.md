# Deliverable Specification: Multi-Sheet Excel Workbook and Lark Delivery

The audit finally delivers a multi-sheet Excel + online spreadsheet (Lark) + local copy. This document specifies sheet structure, field semantics, styling and verification flow.

## 1. Sheet structure (9 base + 2 optional, fixed order)

| Order | Sheet name | Content | Row semantics |
|---|---|---|---|
| 1 | Notes | audit scope, summary stats, judgement rules, uncovered scope | fixed explanatory text |
| 2 | A_Referral | promo content inside the container layer: QQ/official accounts/QR codes/referral domains etc. | one per "file × location × hit" |
| 3 | B_UnrelatedURL | unrelated URLs inside the container layer: platforms/tools/services etc. | same as above |
| 4 | B_UnrelatedCredit | recording group/fansub group/release group/individual credits/garbled | same as above |
| 5 | C_OfficialInfo | content-related official links (not ads) | same as above |
| 6 | FilenameMarks | promo/source marks in filenames (not container layer) | one per "file × mark type" |
| 7 | DiscImage | .iso images (not video, not damaged, need mounting) | one per image |
| 8 | AbnormalFiles | unrecognizable/0-byte/renamed ISO/proprietary container | one per file |
| 9 | FullSourceData | complete metadata, one row per video and image | **row count must equal `count` in video_paths.json (incl. images)** |
| 10 | SubtitleAudit (optional) | text subtitle track candidates and converged conclusion; PGS counts | one per "file × track" |
| 11 | CleanupLog (optional) | per-item reconciliation of container-layer/subtitle-layer lossless cleanup | one per file |

The same file may appear in multiple sheets (e.g. cover QR code, QQ group title and filename mark at once); counts are deduped by file.
All of the above is generated automatically by `scripts/build_report_xlsx.py`: the 9 base sheets are always produced; the "SubtitleAudit" sheet is added automatically when `sub_audit_log.jsonl` exists, and "CleanupLog" when any cleanup log (`sub_clean_log.jsonl`/`cleanup_log.jsonl`) exists — **no manual assembly**. When extensions were not run, state the non-coverage in the Notes sheet.

## 2. Common columns of classification sheets (A/B/C/filename)

```
File path, File name, Extension, Size (MB), Level, Field/Position, Hit content, Class, Judgement note
```

- `Level`: container tag / video stream title / audio track title / chapter title / attachment filename / embedded cover / filename
- `Field/Position`: the specific tag key (e.g. `creator`, `video流[0].title`, `chapters[12].title`)
- `Hit content`: the raw value copied verbatim, no rewriting
- `Judgement note`: why this class (e.g. "FLV container creator written with iQIYI platform URL")

## 3. AbnormalFiles sheet columns

```
File path, File name, Extension, Size (bytes), Size (MB), Abnormality type, Basis
```

Abnormality type is a fixed enum: `0字节空文件` (0-byte empty) / `ISO镜像改名` (renamed ISO) / `专有封装无法识别` (proprietary container) / `无法识别/损坏` (unrecognizable/damaged).
Only >20GB files triggering "unrecognizable/damaged" get "needs manual confirmation" in the basis, and never have their extension changed directly.
Note: un-renamed .iso files do not enter this sheet (they go to "DiscImage"); only files with a changed extension that ffprobe cannot recognize (e.g. .iso.mp4) enter the abnormal sheet as "renamed ISO".

## 4. FullSourceData sheet (21 columns)

| Col | Field | Notes |
|---|---|---|
| 1 | No. | 1..N |
| 2 | File path | relative to root or full path |
| 3 | File name | basename |
| 4 | Extension | lowercase, no dot |
| 5 | Size (MB) | bytes/1024/1024, 2 decimals |
| 6 | Container format | format_name |
| 7 | Duration (s) | duration, float |
| 8 | Bitrate (bps) | bit_rate |
| 9 | Container title | format tags.title |
| 10 | copyright | format tags.copyright |
| 11 | comment | format tags.comment |
| 12 | description | format tags.description |
| 13 | encoder | format tags.encoder |
| 14 | Other container tags | key=value pairs joined by newlines |
| 15 | Video streams | count |
| 16 | Audio streams | count |
| 17 | Subtitle streams | count |
| 18 | Attachments | codec_type=attachment count |
| 19 | Embedded cover | cover filename if present (attached_pic stream's extra_tags.filename), else empty |
| 20 | Chapters | len(chapters) |
| 21 | Chapter titles | all chapter titles joined (truncate if too long or keep full, depending on sheet capacity) |

## 5. Styling (openpyxl)

- Header: bold, light-gray fill (e.g. `#D9E1F2`), freeze first row, `auto_filter.ref` covers all columns;
- Column widths: path 50–60, filename 35, others 12–22;
- Class colors: A red (`#FCE4E4`), B orange-yellow (`#FFF2CC`), C blue (`#E2EFDA`), abnormal gray (`#E7E6E6`);
- FullSourceData is large: avoid flashy formatting beyond grid styles to keep opening fast;
- "Notes" sheet writes: scan root, scan time, total file count, file count per class (deduped), judgement rules, uncovered-scope statement.

## 6. Delivery flow

1. After generating the local xlsx, **read back with openpyxl first** (build_report_xlsx has a built-in assertion; double-check manually before delivery):
   - FullSourceData data rows == `count` in `video_paths.json` (incl. disc images), +1 with header;
   - Classification sheet rows match findings stats;
   - Sample a few class A rows and confirm path, field, raw value are complete.
2. Read the `sheet` skill's SKILL.md (on Windows, also read that skill's Windows-compatibility reference, `ref-windows-compat.md`):
   - First `cd` to the directory of the xlsx (lark-cli only accepts CWD-relative paths);
   - Import: `lark-cli sheets +workbook-import --file "./元数据审计总表.xlsx"` (JSON-like parameters use `@./params.json`; never inline JSON on the command line);
   - Read back: `lark-cli sheets +workbook-info --token <returned token>` to verify row counts of each sheet.
3. Deliverables:
   - Online spreadsheet link (primary);
   - Local xlsx (offline copy, delivered via present_files);
   - Image evidence (ad covers confirmed by extraction) delivered separately.
4. Reply body:
   - Start with totals and class stats (with an ECharts horizontal bar chart; horizontal bars for long category names);
   - Class A file-by-file list (this is the "promo" users care about most);
   - Class B summarized by pattern into a table;
   - Abnormal files explained one by one with fix suggestions (rename back to .iso, delete empty files etc.);
   - End with boundaries (subtitle text not checked, picture not checked).

## 7. Verification red lines (all must pass before delivery)

- [ ] Enumeration count = success count + failure count; failures match the abnormal/disc-image sheets;
- [ ] FullSourceData data rows = `count` in video_paths.json (incl. images, openpyxl read-back assertion);
- [ ] Lark `+workbook-info` read-back rows = local xlsx rows;
- [ ] Class A image evidence is real extracted images (viewed with Read), not judged from filenames only;
- [ ] Class-count dedupe logic is consistent: body numbers, Notes sheet, and each sheet's row counts agree;
- [ ] Local xlsx opens normally, filter/freeze work, no mojibake (write files via Python UTF-8, never PowerShell).

## 8. Optional extension sheet semantics

### 8.1 SubtitleAudit sheet (from sub_text_audit.py + strong-signature convergence)

```
File path, File name, Size (GB), Text subtitle tracks, PGS bitmap tracks,
Wide-net class A candidates, Fansub-credit class B, Converged real ad tracks (mid/codec/lang),
Ad sample text, False-positive exclusion notes, Suggested action (delete events / drop track / keep)
```

- Wide-net class A count is a "candidate" column; real ad tracks are the conclusion after strong-signature convergence — never mix the two columns;
- PGS tracks get count and "not OCR'd" status only, no content conclusions;
- False-positive exclusion notes cite at least 1–2 examples (fictional media names / dialogue lines / fansub credits).

### 8.2 CleanupLog sheet (aggregated from clean_container_tags.py / sub_clean.py logs)

```
File path, File name, Action (container attachment / container title / subtitle events / drop track),
Attachments removed or events removed, Dropped track IDs, Track count (before→after), Duration (before→after),
Reconciliation result (duration/stream fingerprint/packets/events/residual), Backup path, Completion time
```

- The reconciliation column comes from verify_lossless.py; files with any `<<<` failing item are marked red and listed — never mixed into "done";
- Backup paths are kept under the backup root; the report body reminds "delete backups only after the user confirms per file".