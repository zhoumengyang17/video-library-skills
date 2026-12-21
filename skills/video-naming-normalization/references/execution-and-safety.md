# Execution Flow, Conflict Handling and Safety Boundaries

## Contents
1. [Execution order](#1-execution-order)
2. [Conflict state machine](#2-conflict-state-machine)
3. [Folder renaming](#3-folder-renaming)
4. [Long paths and staged renaming](#4-long-paths-and-staged-renaming)
5. [Rollback and safety boundaries](#5-rollback-and-safety-boundaries)

## 1. Execution order

1. **Dry-run full preview first**: default mode lists every rename and skip reason without writing.
2. After confirming, add `-Apply` to rename files; add `-IncludeFolders` to also rename folders.
3. Close players/scrapers (Kodi/Plex/Jellyfin) first to avoid locks or cached old names.
4. Renaming is a same-drive metadata operation (`os.rename`): instant, zero copy, never touches file content.
5. After Apply, re-enumerate to verify: new names in place, old names gone; re-running returns SAME everywhere (idempotent).

## 2. Conflict state machine

| State | Meaning | Handling |
|---|---|---|
| `SAME` | new name equals current name | skip (idempotent) |
| `OK` | safe to rename | execute on Apply |
| `RENAMED` | renamed successfully | verify |
| `DUP_TARGET` | several sources map to the same new name | skip, distinguish manually |
| `TARGET_EXISTS` | target name already exists and is not in this batch | skip, never overwrite |
| `OLD_MISSING` | source file no longer exists | skip |
| `EMPTY` | computed result is empty | skip and report |

Non-OK states are never renamed, guaranteeing no overwrite and no loss.

## 3. Folder renaming

- Rename only **folders directly containing video files**; empty shells or folders with only nfo/subtitles/images do not follow this rule (whether to delete them is confirmed separately and is outside this naming skill).
- Folders use the same head rule as videos, without a language variant.
- **Deepest first**: rename inner subfolders before outer ones; after a parent folder is renamed, children's full paths change, so recompute from the current real path each time — never cache old full paths.
- If the target folder already exists, skip — never merge.

## 4. Long paths and staged renaming

- On Windows, prefix very long paths with `\\?\` (Python literal `"\\\\?\\"`), and do not go through `abspath`, to avoid trailing spaces/dots being normalized and whole directories silently missed.
- In staged batch renaming (files then folders), **the final path follows the last enumeration on disk**; intermediate paths become invalid after a parent folder is renamed — do not use intermediate paths for later checks.
- If a script exits 0 with no output, write results to a file and read it — do not judge failure from "no output".

## 5. Rollback and safety boundaries

- Save the complete "old name → new name" mapping before renaming (with `--json`); a rollback script reverses it, also dry-run by default.
- Safety boundaries:
  - Rename only — **never delete, never move, never re-encode, never modify file content**.
  - Never overwrite an existing target; never touch images/nfo and other out-of-scope files.
  - Keep all versions of a film; version suffixes (e.g. 终极版, 副本) stay as part of the title.
- The rollback mapping covers only renamed objects; newly added files (e.g. a merged version made later) are not in the mapping — do not delete them by mistake during rollback.