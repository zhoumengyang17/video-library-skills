# Redundancy Identification, Deletion and Folder Reorganization

> Stage 5: identify duplicate / low-quality / third-party-interpolated versions, delete redundancies to free space; protect unique and upgraded content, move it into the main library and re-verify. Core is "per-title quality comparison + six-class bucketing + isolating manual-confirmation items + double-checked deletion + post-move verification".

## Contents
1. [Bucketing method and the six classes](#1-bucketing-method-and-the-six-classes)
2. [Per-title quality comparison](#2-per-title-quality-comparison)
3. [Third-party AI interpolation (4K60) judgement](#3-third-party-ai-interpolation-4k60-judgement)
4. [Double-checked deletion](#4-double-checked-deletion)
5. [Folder reorganization: moving unique/upgraded content](#5-folder-reorganization-moving-uniqueupgraded-content)
6. [Post-move playback verification](#6-post-move-playback-verification)
7. [Are concatenated segments duplicates?](#7-are-concatenated-segments-duplicates)
8. [Stage results in this library (example)](#8-stage-results-in-this-library-example)

## 1. Bucketing method and the six classes

- Redundancy analysis usually targets one "big collection / to-be-organized directory"; use an `os.path` prefix (PREFIX) to scope those files and keep them separate from the main-library manifest, avoiding accidental deletion from the main library.
- First coarsely split by subfolder name (e.g. `1940…`, `🎬…`, `X.小小猫…`, `东北…`, `X.新猫…`), then refine by "title keyword grouping + ffprobe quality", ending in six buckets:

| Class | Meaning | Handling |
|---|---|---|
| DELETE_DUP | Duplicate of main-library content, or a lower-quality copy in the same group | delete (after double check) |
| UPGRADE_MOVIE | Higher-quality version than the main library (e.g. 480p/720p→1080p) | move into main library replacing the old version; delete the old |
| KEEP_UNIQUE | Unique content not in the main library (unique films, dialect versions, new titles, 小小猫) | move into main library, keep |
| KEEP_SUBS | Subtitles / tiny companion files inside movie folders | keep (move together with the film) |
| ASK_4K60 | Third-party AI-interpolated 4K60 versions | isolate, delete only after manual confirmation |
| ASK_NEWCAT | New directories / new 猫 content that cannot be auto-classified | isolate, manual confirmation |

- ASK_* classes are **never auto-deleted by default**; list them separately for user confirmation. Reference script `build_final_plan.py`, outputs `delete_plan.json`.

## 2. Per-title quality comparison

- Use a "title keyword table" to group different versions/languages/sources of the same work (cover both Chinese and English keywords, e.g. `sherlock/福尔摩斯`, `wizard/绿野仙踪`).
- For each video, `ffprobe -select_streams v:0 -show_entries stream=height` gives the **video height** as the quality metric.
- Maintain a "quality baseline already in the main library" table (e.g. the film is 720 in the main library, threshold 720):
  - A version higher than baseline exists in the group → the highest goes to UPGRADE_MOVIE, the rest (incl. the old version) to DELETE_DUP;
  - A title flagged as unique new content (live-action/sequel etc.) → the highest quality goes to KEEP_UNIQUE, the rest deleted;
  - Nothing above baseline → all DELETE_DUP.
- Sort within a group by file size/quality to ensure "keep the highest quality, delete duplicates".

## 3. Third-party AI interpolation (4K60) judgement

- Old animation is natively 24/25fps; a third party interpolating it to `3840×2160@60` is a re-processed derivative that changes the original — large, non-official restoration; judged redundant once the corresponding content is confirmed in the main library.
- Do not rely on resolution/frame rate alone — **sample frames to compare**: at the same timestamp extract one frame from the 4K60 candidate and from the main-library version (`-ss t -frames:v 1 -vf scale=960:-2`) and visually confirm it is the same content and that 60fps is interpolated.
- Reference scripts `grab_4k60.py`, `detect_hp4_a5.py`, `probe_cat_quality.py`.

## 4. Double-checked deletion

Deletion is irreversible (no Recycle Bin at 0 free space); before executing, run **two hard checks** on every target — fail either and abort everything:

1. the path must be inside the designated "to-organize / big collection" directory prefix (PREFIX);
2. `rel` must **not** be in the main-library manifest (v5).

- Before deleting, summarize the target count and GB to be freed; during deletion flush progress per line and accumulate freed space; output ok/fail/freed_gb/fails.
- Reference scripts `delete_dup.py` (742 files / 142.8GB), `delete_4k60_newcat.py` (4K60 + new 猫, 247 + 12 files).
- Never delete anything by hand; deletion logic trusts only the plan file + the checks above.

## 5. Folder reorganization: moving unique/upgraded content

`reorganize.py` moves KEEP_UNIQUE/UPGRADE/KEEP_SUBS to their standard positions in the main library:

- **Dry-run by default** (prints the move plan without `EXEC`): move count, missing sources, target name conflicts, distribution of move targets, deletion list.
- Moves use **`os.rename` (same-drive rename, instant, no data copy)**; `makedirs` the target directory if missing.
- **Immediately verify size equality after each move**; mismatch is recorded as BAD.
- **Critical ordering**: first move all 8 upgraded movies to their new locations and confirm in place (`new_ok`), and with no move anomalies, only then delete the corresponding old versions; any move failure means "do not delete old files yet", guaranteeing never losing both old and new.
- Move external subtitles with their films into the corresponding subdirectory; archive dialect versions by region (Northeast/Sichuan).
- Only `EXEC` actually runs; results go to `reorganize_result.json` (moved/skipped/deleted/bad).

## 6. Post-move playback verification

- Every video moved into the main library must be re-verified for playback (same as Stage 1): `ffmpeg -v error -xerror -i moved -f null -` (filter dts warnings), run sorted by file size.
- In this library 191 files (+1 later) were verified after moving: 小小猫 54, 12 movies, Sichuan dialect 50 etc. all playable; those erroring under `-xerror` but with 100% tolerant coverage are container-index false positives and count as playable. Reference script `verify_play.py`.

## 7. Are concatenated segments duplicates?

- Some files "contain two segments in one episode"; you need to judge whether the second segment is unique content or a duplicate of another episode: sample multiple frames from each side (e.g. 3 frames per episode), match with dhash Hamming distance + multi-frame voting (method in [`enumeration-and-playback.md`](enumeration-and-playback.md) section 6).
- In this library, episodes 32/33/61 of the Northeast-dialect version had second segments with distances 17–58 (no duplicate), complete opening/ending, and unique footage with a "顶峰" watermark and dialect subtitles — judged **unique, keep**.
- After reorganization re-check episode numbers so "unique segments" are not deleted as duplicates.

## 8. Stage results in this library (example)

Video-redundancy permanent deletion in three batches, ~1001 files / 307.7 GB:

- **Duplicate DELETE_DUP**: 742 files / 142.8 GB (`delete_dup.py`; 1 more than the planned 741 was a same-name fragment).
- **4K60 interpolations + new 猫 confirmation batch**: 247 files / 150.2 GB (`delete_4k60_newcat.py` = ASK_4K60 77 files/137.47 GB + ASK_NEWCAT 170 files/12.73 GB, deleted after user confirmation).
- **Old versions after upgrade**: 12 files / 14.69 GB (`delete_old.py`) = old DVDRip versions of 8 upgraded Tom & Jerry films + 1 old `Tom and Jerry The Movie.avi` + 3 `.qkdownloading` unfinished temp files; precondition: the new version (1080p) already moved into place.
- Plus 58 truly dead files sent to the Recycle Bin (recoverable, see safety-verification).
- Moves into place: 191 files (8 upgraded movies 480p/720p→1080p, 4 unique movies, 小小猫, Northeast/Sichuan dialect versions etc.) + 1 later (`reorganize.py`, deleted=0; deletion was done by dedicated scripts after confirmation).
- All done under the premises "content confirmed in main library / unique content kept / new version in place", playback re-verified after moving; together with non-video junk, drive F free space recovered from 0.23 GB to about 312.8 GB.