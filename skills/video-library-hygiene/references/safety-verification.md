# Safety Verification Chain and Cross-Drive Pipeline

> Safety mechanisms for cleanup: any remuxed output must pass full verification before replacing the original. This file records verification items, the cross-drive pipeline, status codes and recovery logic.

## Contents
1. [Why verify before replacing](#why-verify-before-replacing)
2. [Full verification checklist](#full-verification-checklist)
3. [Same-drive batch cleanup flow](#same-drive-batch-cleanup-flow)
4. [Cross-drive pipeline (0 free space / no backup)](#cross-drive-pipeline-0-free-space--no-backup)
5. [Orphan recovery (recover)](#orphan-recovery-recover)
6. [Status code table](#status-code-table)
7. [Deletion safety checks and two deletion methods](#deletion-safety-checks-and-two-deletion-methods)

## Why verify before replacing

- Remuxing (even stream copy) can produce broken files with lost tracks, changed duration or failed demux due to parameters, multiple tracks, timestamps, damaged frames etc.
- Overwriting the original directly would treat a broken file as the final product, and at 0 free space / no backup it is irreversible.
- Therefore: write to a temp file first, and only `os.replace` / move back when all checks pass; on any failure keep the original, delete the bad temp file and log it.

## Full verification checklist

Compare the remuxed output (new) against the original (orig) item by item:

1. **Track counts**
   - mkv: `mkvmerge -J` counts video/audio/subtitles; when whole ad tracks are removed the subtitle count decreases accordingly.
   - mp4: `ffprobe -show_streams` counts.
2. **Attachments/chapters**: mkv attachments count (-1 when an ad cover is removed), chapters count match the original.
3. **Duration**: `ffprobe format=duration`, `abs(dur_new - dur_orig) <= 2s`.
4. **Ad re-scan**: run the subtitle/cover scan on new again; ad hits must be 0.
5. **Full-file demux**:
   ```
   ffmpeg -v error -nostdin -i new -map 0:v? -map 0:a? -map 0:s? -c copy -f null -
   ```
   After filtering `non monotonically increasing dts`, errors must be 0.
6. Timeouts (a large REMUX full-file demux is slow, which is normal) are recorded separately as VERIFY_TIMEOUT, not judged dead.

## Same-drive batch cleanup flow

1. Remux to a temp file in the same directory (e.g. `.adctmp`).
2. Run the full verification checklist.
3. All pass → `os.replace` in place; fail → keep original, delete temp, record FAIL.
4. Batch scripts: checkpoint resume (skip already OK/NOTHING), line-by-line flush, pilot first then full run.

## Cross-drive pipeline (0 free space / no backup)

Applies when: the media drive (F) has 0 free space and the original backup drive is gone, so no temp file can be written on the same drive.

Flow (per object):
1. Remux to staging on another drive (e.g. `D:\VS_clean_staging\<md5(rel)><ext>`).
2. Record stage_map (stage filename → rel/ap/ext/status=BUILT).
3. Run the full verification checklist (duration, track counts, ad re-scan, full-file demux).
4. All pass → status=VERIFIED.
5. Delete the original on the media drive to free space → copy the staging data back to the original path across drives → verify size equality.
6. Move-back succeeded → delete staging, clear stage_map, record OK.

Key safety points:
- Only VERIFIED objects may have their original deleted.
- If moving back fails after the original is deleted, move again from the staging copy; still failing → CRITICAL_MOVEBACK (severe, manual intervention, keep staging).
- Staging filenames use md5(rel) to avoid long-path / special-character issues.

## Orphan recovery (recover)

Run recover first on every pipeline start:
- stage_map entries with status=VERIFIED, staging still present and original gone: redo the move-back, verify size and record OK.
- Other unfinished entries (BUILT etc.): delete staging, clear stage_map, reprocess.
- Objects already OK/NOTHING in the result log: skip, do not reprocess.

## Status code table

| Status | Meaning | Next |
|---|---|---|
| OK | Actually cleaned and verified | done |
| NOTHING | Scanned, no ads (labor credits kept) | done |
| BAD_TRACKS | mp4 not a whole ad track / multiple tracks cannot be dropped whole | pause, manual confirmation |
| VERIFY_TRACKS | Track/attachment/chapter counts mismatch | keep original, investigate |
| VERIFY_DUR | Duration deviation > 2s | keep original, investigate |
| VERIFY_AD | Ad re-scan still hits after cleanup | keep original, investigate |
| VERIFY_DEMUX | Full-file demux has bad packets | keep original, investigate |
| VERIFY_TITLE | Video-stream title still non-empty | keep original, investigate |
| VERIFY_COVER_STILL | Ad cover still present | keep original, investigate |
| VERIFY_TIMEOUT | Verification timeout | investigate separately, not judged dead |
| REMUX_FAIL | Remux failed / output empty | keep original |
| COVER_NOT_FOUND | Target cover not found by md5 | manual check |
| CRITICAL_MOVEBACK | Move-back failed after deleting original | severe, keep staging |
| EXC | Uncaught exception | see err info |

## Deletion safety checks and two deletion methods

### Common pre-deletion checks

- Double-check deletion of duplicate/redundant files:
  1. the path must be inside the designated to-clean directory prefix (PREFIX);
  2. rel must not be in the main-library manifest (v5).
- Before batch deletion, `assert` the target count equals the expectation (e.g. dead files must be exactly 58); abort on mismatch to prevent mis-deletion from a changed list.
- Confirm the original exists before deleting a "backup"; confirm the repair/new version is in place and non-empty before deleting a "damaged original"; re-check each target is really gone after deletion.
- Never delete anything by hand; apart from authorized cleanup scripts (verify-then-replace), never manually move/delete files on the media disk.
- High-risk/irreversible operations (e.g. deleting an entire backup drive) require explicit authorization, otherwise do not execute.

### Two deletion methods (chosen by recoverability)

1. **Recycle Bin (recoverable)**: prefer when space exists or when there is still doubt about a target. On Windows use ctypes to call `SHFileOperationW`, `wFunc=FO_DELETE(3)`, flags `FOF_ALLOWUNDO(0x40) | FOF_NOCONFIRMATION(0x10) | FOF_SILENT(0x04)`, path terminated with double `\0`; return code 0 = success.
   - Dead-file deletion (`del_cant.py`): all 58 truly dead files sent to the Recycle Bin (result=TRASHED); assert count=58 and files exist before deleting, verify remaining count=0 after, and check the expected total of the main library.
   - Repaired damaged files (`delete_broken_to_recycle.py`): before deleting a damaged original, must confirm "damaged file exists + repair exists and >1MB", otherwise skip; batch paths joined with double `\0` into one SHFILEOPSTRUCT for a single deletion.
2. **Permanent deletion (irreversible)**: `os.remove` (0 free space / confirmed redundancy), **no Recycle Bin, unrecoverable**; must satisfy the double checks and write a manifest (path/size/md5).
   - The cross-drive pipeline deletes the original only after the staging copy is VERIFIED; redundant deletion and undisputed junk deletion both use this mode.
- Principle: use the Recycle Bin whenever possible (keep a regret pill); delete permanently only when space is insufficient AND all checks passed / redundancy confirmed.