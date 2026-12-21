# Long-Task Orchestration, Watchdog and Ledger Delivery

> Stages 6/7: processing a large library takes a long time (sequential reads on hard drives, slow remux/full-file demux), so tasks need backgrounding, checkpoint resume and watchdog supervision; final results must be distilled into auditable xlsx ledgers. This file records orchestration patterns and ledger conventions.

## Contents
1. [Background tasks and checkpoint resume](#1-background-tasks-and-checkpoint-resume)
2. [Hard-drive concurrency constraints](#2-hard-drive-concurrency-constraints)
3. [Watchdog cron job](#3-watchdog-cron-job)
4. [Progress statistics and pause/resume](#4-progress-statistics-and-pauseresume)
5. [xlsx ledger conventions](#5-xlsx-ledger-conventions)
6. [Delivered ledgers in this library](#6-delivered-ledgers-in-this-library)

## 1. Background tasks and checkpoint resume

- Long tasks start with `run_in_background` (foreground commands longer than ~15s are also moved to background automatically); poll with TaskOutput.
- Scripts must **flush line by line** (`f.write(); f.flush()` or `print(..., flush=True)`), otherwise polling sees no progress.
- **Checkpoint resume**: at startup read the existing result file, put processed keys (rel) into a `done` set and skip them; the same script can be restarted after interruption and resumes where it stopped.
- Write one line (jsonl, append) as soon as each file completes, so a crash loses at most the current file.
- Temp files/state on disk separately (e.g. `stage_map.json` for the cross-drive pipeline, completion flag `*_DONE.flag`).
- Heavy-IO tasks run single-process; **never start multiple scripts of the same kind concurrently**; check running processes for a script of the same name before starting.

## 2. Hard-drive concurrency constraints

- Hard drives (HDD) read sequentially fast but random concurrency causes seek contention and severe slowdown. Subtitle scans, cover exports, bitmap subtitle rendering, frame sampling, full-file demux all read the media disk sequentially — **if any one is running, only report briefly and never start another**.
- Network IO (model download) does not read the media disk and may run alongside disk tasks.
- When remux/read-back also happens on the same drive, serialize even more strictly to avoid jitter and space issues from read-write interleaving.

## 3. Watchdog cron job

- When a task runs for a long time and must progress unattended across multiple triggers, use a cron "watchdog" (create/list/delete via the environment's cron skill).
- Fixed logic on every watchdog trigger (identify the process by script name, **not relying on a human being present**):
  1. check whether the target script is running (process name + command line matching the script name);
  2. use python to count current lines / target count of the result jsonl (**no grep/jq** — write a `.py` and run it);
  3. running → print one progress line (done N/target, OK count, anomaly count, last file) and do nothing else;
  4. not running (interrupted) → restart the script with `run_in_background` (it has orphan recovery + checkpoint resume);
  5. all done and the DONE flag exists → reconcile results (dedupe by rel, count OK/NOTHING/anomalies);
     - any anomalous status: do not retry, do not edit files by hand; list them one by one, **pause and wait for instructions, do not delete the watchdog**;
     - all OK/NOTHING: report final counts, then list cron jobs and **delete the watchdog itself** (self-delete to avoid idle runs).
- The watchdog **only collects and reports — never cleans/renames/deletes**; all actions wait for user authorization.

Two commands the watchdog can copy on each trigger (PowerShell, one external command per call):

```powershell
# ① check whether the target script is running (process name + command line)
Get-CimInstance Win32_Process -Filter "name='python.exe'" | Select-Object ProcessId,CommandLine
```

```python
# ② result jsonl progress (run a .py, no grep/jq): last status per rel, count OK/NOTHING/anomalies, done lines
import json,collections
st={}
for line in open('result.jsonl',encoding='utf-8'):
    try:
        d=json.loads(line); st[d['rel']]=d.get('status')   # later writes win for the same rel
    except Exception: pass
print(collections.Counter(st.values()), 'done=',len(st))
```

- When chaining stages (e.g. subtitles then covers), first check whether the previous stage met its target (lines = target count); if not met and the script is running, only report briefly and never start the next stage (hard-drive serialization).
- If background start fails (e.g. confirmation service unavailable), start in the foreground instead (auto-moves to background after ~15s, equivalent).

## 4. Progress statistics and pause/resume

- Always write small `.py` stats scripts run with python (read jsonl, last status per rel, dedupe count), matching the environment rule "one external command per Bash call, python for stats".
- When the user asks to pause: stop the background script; results are already flushed line by line, restart the script directly to resume (checkpoint resume).
- Cross-stage ordering: enter Stage 2 review only after Stage 1 completes; clean only after review completes; never start a stage before the previous one meets its target.

## 5. xlsx ledger conventions

Generate auditable ledgers with openpyxl, following the Excel visual conventions (the `sheet` skill outside this skill):

- Chinese headers use a theme dark fill with bold white centered text; for detail columns estimate width counting Chinese/full-width as 2 characters, clamp width to 8–50, wrap overflow.
- **No zebra striping / large fills by default**; color only semantic spots such as headers, groups and anomalies; color is never the sole carrier of information (keep text).
- Text left-aligned, numbers right-aligned, dates/short categories centered; write IDs/group numbers/codes as text (`@` format) to keep leading zeros.
- Freeze the header row / key columns for long detail sheets; add filters as needed.
- **After saving, always `load_workbook` and assert read-back**: sheet count, detail row count, key column values match the source data — a file existing does not mean it is correct; fix mismatches before delivery.
- Filenames carry date/version (e.g. `_20261012`); keep multiple versions separately; the "full-library source manifest" is the factual base for other ledgers.

## 6. Delivered ledgers in this library

12 xlsx ledgers (per stage, multiple versions):
- Full-library source manifest (15018 rows authoritative base table);
- Video library playback-check lists (with/without date versions), unplayable list, independent re-test findings;
- "Class A unrecoverable / to re-download" list / "sources to re-download" list (58 dead files);
- Video library embedded-content review lists (versions 20261009, 20261011);
- Video library ad-cleanup result ledgers (versions 20261009, 20261012, incl. OK/NOTHING/anomalies);
- Video library non-video payload inspection ledger (26 ad/referral items + 119 undisputed deletions).
- For generation see `build_report_v5.py` under `scripts/` (reads per-stage jsonl into a styled multi-sheet workbook with read-back assertions); the final delivery should also include a methods report (docx) and this skill.